import os
import re
from datetime import timedelta
from hashlib import sha256
from secrets import compare_digest, token_urlsafe

import click
from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from models import db
from .schema import Admin, AdminSession, utc_now

admin_bp = Blueprint("backoffice", __name__, url_prefix="/admin")
DUMMY_HASH = generate_password_hash(token_urlsafe())
SECTIONS = {
    "menu": "Меню",
    "promotions": "Акции и позиции меню",
    "coupons": "Купоны",
    "news": "Новости",
    "reviews": "Отзывы",
    "cats": "Коты",
    "gallery": "Фотогалерея",
    "slides": "Карусель",
    "about": "О нас",
    "contacts": "Контакты",
}


def email_valid(value):
    return len(value) <= 254 and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value) is not None


def account_values(login, email, password):
    login = login.strip().lower()
    email = email.strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,79}", login):
        raise ValueError("Логин должен содержать 3–80 букв a–z, цифр, точек, дефисов или подчёркиваний.")
    if not email_valid(email):
        raise ValueError("Укажи корректный email.")
    if not 12 <= len(password) <= 256:
        raise ValueError("Пароль должен содержать от 12 до 256 символов.")
    return {"login": login, "email": email, "password_hash": generate_password_hash(password)}


def bootstrap_admin():
    """Only initialize an unconfigured installation, never reset existing credentials."""
    password = os.getenv("CATCAFE_ADMIN_PASSWORD")
    if not password or db.session.scalar(db.select(Admin.id).filter_by(role="superadmin")) is not None:
        return
    values = account_values(os.getenv("CATCAFE_ADMIN_LOGIN", "admin"), os.getenv("CATCAFE_ADMIN_EMAIL", ""), password)
    db.session.add(Admin(role="superadmin", **values))
    db.session.commit()


@admin_bp.cli.command("init-admin")
@click.option("--login", prompt=True)
@click.option("--email", prompt=True)
@click.password_option()
def init_admin(login, email, password):
    """Create the initial superadmin with a password entered at the prompt."""
    if db.session.scalar(db.select(Admin.id).filter_by(role="superadmin")) is not None:
        raise click.ClickException("Главный администратор уже создан.")
    try:
        db.session.add(Admin(role="superadmin", **account_values(login, email, password)))
        db.session.commit()
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    except IntegrityError as exc:
        db.session.rollback()
        raise click.ClickException("Главный администратор или этот логин уже существует.") from exc
    click.echo("Главный администратор создан.")


def session_key(token):
    return sha256(token.encode()).hexdigest()


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = token_urlsafe()
    return session["csrf"]


@admin_bp.before_request
def protect_admin():
    g.admin = None
    g.admin_session = None
    if token := session.get("admin_token"):
        record = db.session.get(AdminSession, session_key(token))
        if record and record.expires_at > utc_now():
            g.admin_session = record
            g.admin = record.admin
        else:
            session.clear()
    if request.endpoint != "backoffice.login" and not g.admin:
        return redirect(url_for("backoffice.login"))
    if request.method == "POST":
        expected = session.get("csrf")
        submitted = request.form.get("csrf", "").encode()
        if not expected or not compare_digest(expected.encode(), submitted):
            abort(400, "Недействительный токен формы. Обнови страницу.")


@admin_bp.errorhandler(413)
def upload_too_large(_error):
    return render_template("admin/too_large.html", error="Файл или форма слишком большие. Выбери изображение до 5 МБ."), 413


@admin_bp.after_request
def prevent_admin_cache(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@admin_bp.context_processor
def admin_template_globals():
    return {"csrf_token": csrf_token, "sections": SECTIONS, "can_edit": can_edit}


def can_edit(section):
    return g.admin.role == "superadmin" or section in g.admin.permissions


def require(section):
    if not can_edit(section):
        abort(403)


def require_superadmin():
    if g.admin.role != "superadmin":
        abort(403)


@admin_bp.route("/login", methods=("GET", "POST"))
def login():
    if g.admin:
        return redirect(url_for("backoffice.index"))
    if request.method == "POST":
        name = request.form.get("login", "").strip().lower()
        password = request.form.get("password", "")
        user = db.session.scalar(db.select(Admin).filter_by(login=name)) if len(name) <= 80 else None
        valid = len(password) <= 256 and check_password_hash(user.password_hash if user else DUMMY_HASH, password)
        if user and valid:
            now = utc_now()
            token = token_urlsafe(32)
            db.session.execute(db.delete(AdminSession).where(AdminSession.expires_at <= now))
            db.session.add(AdminSession(token_hash=session_key(token), admin=user, expires_at=now + timedelta(hours=8)))
            user.last_login = now
            db.session.commit()
            session.clear()
            session["admin_token"] = token
            return redirect(url_for("backoffice.index"))
        return render_template("admin/login.html", error="Неверный логин или пароль."), 401
    return render_template("admin/login.html")


@admin_bp.post("/logout")
def logout():
    db.session.delete(g.admin_session)
    db.session.commit()
    session.clear()
    return redirect(url_for("backoffice.login"))


@admin_bp.get("/")
@admin_bp.get("")
def index():
    return render_template("admin/index.html")


@admin_bp.route("/accounts", methods=("GET", "POST"))
def accounts():
    require_superadmin()
    if request.method == "POST":
        try:
            values = account_values(*(request.form.get(key, "") for key in ("login", "email", "password")))
            db.session.add(Admin(**values, permissions=selected_permissions()))
            db.session.commit()
        except (ValueError, IntegrityError) as exc:
            db.session.rollback()
            message = str(exc) if isinstance(exc, ValueError) else "Этот логин уже используется."
            return render_template("admin/accounts.html", accounts=list_accounts(), error=message), 422
        flash("Администратор создан.")
        return redirect(url_for("backoffice.accounts"))
    return render_template("admin/accounts.html", accounts=list_accounts())


def list_accounts():
    return db.session.scalars(db.select(Admin).order_by(Admin.id)).all()


def selected_permissions():
    values = set(request.form.getlist("permission"))
    if values - SECTIONS.keys():
        raise ValueError("Выбран неизвестный раздел.")
    return sorted(values)


@admin_bp.post("/accounts/<int:account_id>/permissions")
def update_permissions(account_id):
    require_superadmin()
    user = db.get_or_404(Admin, account_id)
    if user.role == "superadmin":
        abort(403)
    try:
        user.permissions = selected_permissions()
    except ValueError as exc:
        abort(422, str(exc))
    db.session.commit()
    flash("Права сохранены.")
    return redirect(url_for("backoffice.accounts"))


@admin_bp.post("/accounts/<int:account_id>/delete")
def delete_account(account_id):
    require_superadmin()
    user = db.get_or_404(Admin, account_id)
    if user.role == "superadmin":
        abort(403)
    db.session.delete(user)
    db.session.commit()
    flash("Администратор удалён.")
    return redirect(url_for("backoffice.accounts"))
