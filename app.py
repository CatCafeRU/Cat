import os
from pathlib import Path
from secrets import token_hex

from flask import Flask, abort, current_app, render_template, send_from_directory
from sqlalchemy import event

from catcafe_admin.language import select_language, translations
from catcafe_admin.choices import init_choices
from catcafe_admin.content import admin_bp
from catcafe_admin.auth import bootstrap_admin
from catcafe_admin.seed import cleanup_django, initialize_database, seed_sprint
from catcafe_admin.public import current_promotions, public_bp
from models import Cat, Contact, MenuItem, Page, Slide, SocialLink, db


def create_app(config=None):
    root = Path(__file__).resolve().parent
    app = Flask(__name__, root_path=str(root))
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.getenv("SQLITE_PATH", f"sqlite:///{root / 'db.sqlite3'}"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MEDIA_ROOT=root / "media",
        SECRET_KEY=os.getenv("CATCAFE_SECRET_KEY"),
        SESSION_COOKIE_NAME="catcafe_admin",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("CATCAFE_COOKIE_SECURE") == "1",
        MAX_CONTENT_LENGTH=6 * 1024 * 1024,
        MAX_FORM_MEMORY_SIZE=256 * 1024,
    )
    app.config.update(config or {})
    if not app.secret_key:
        app.secret_key = token_hex(32)

    db.init_app(app)
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            event.listen(db.engine, "connect", enable_sqlite_foreign_keys)
        initialize_database()
        migrate_menu()
        init_choices()
        if not app.testing:
            bootstrap_admin()

    app.cli.add_command(cleanup_django)
    app.cli.add_command(seed_sprint)
    app.before_request(select_language)
    app.context_processor(translations)
    app.context_processor(inject_globals)
    app.register_error_handler(404, not_found)
    app.add_template_filter(price_filter, "price")
    app.get("/")(home)
    app.get("/favicon.ico")(favicon)
    for view in (menu, cats, promotions, about, contacts):
        app.get(f"/{view.__name__}", strict_slashes=False)(view)
    app.get("/media/<path:filename>", endpoint="media")(serve_media)
    app.register_blueprint(admin_bp)
    app.register_blueprint(public_bp)
    return app


def migrate_menu():
    """Add optional fields to existing SQLite menus without rewriting rows."""
    if db.engine.dialect.name != "sqlite":
        return
    with db.engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(cafe_menuitem)")}
        for column in MenuItem.nutrition_fields + ("image",):
            if column not in columns:
                sql_type = "VARCHAR(100)" if column == "image" else "NUMERIC(9, 2)"
                conn.exec_driver_sql(f"ALTER TABLE cafe_menuitem ADD COLUMN {column} {sql_type}")


def enable_sqlite_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")


def favicon():
    return send_from_directory(current_app.static_folder, "favicon.ico", mimetype="image/x-icon")


def serve_media(filename):
    return send_from_directory(current_app.config["MEDIA_ROOT"], filename)


def inject_globals():
    return {
        'contact': Contact.query.first(),
        'social_links': (
            SocialLink.query
            .filter_by(active=True)
            .order_by(SocialLink.sort_order, SocialLink.id)
            .all()
        ),
    }


def home():
    slides = (
        Slide.query.filter_by(active=True)
        .order_by(Slide.sort_order, Slide.id).all()
    )
    cats = (
        Cat.query.filter_by(active=True)
        .order_by(Cat.sort_order, Cat.id).limit(3).all()
    )
    banners = [p for p in current_promotions() if p.show_banner]
    about = Page.query.filter_by(slug='about').first()
    return render_template('home.html',
                           slides=slides, cats=cats,
                           banners=banners, about=about)


def menu():
    items = (
        MenuItem.query.filter_by(active=True)
        .order_by(MenuItem.sort_order, MenuItem.id).all()
    )
    grouped = {}
    for it in items:
        grouped.setdefault(it.category, []).append(it)
    return render_template('menu.html', grouped=grouped)


def cats():
    cats = (
        Cat.query.filter_by(active=True)
        .order_by(Cat.sort_order, Cat.id).all()
    )
    return render_template('cats.html', cats=cats)


def promotions():
    promos = current_promotions()
    active_coupons = {}
    for p in promos:
        active_coupons[p.id] = [c for c in p.coupons if c.active]
    return render_template('promotions.html',
                           promotions=promos,
                           active_coupons=active_coupons)


def about():
    page = Page.query.filter_by(slug='about').first()
    if not page:
        abort(404)
    return render_template('about.html', page=page)


def contacts():
    return render_template('contacts.html')


def not_found(_e):
    return render_template('404.html'), 404


# шаблонный фильтр для Decimal → «1 234 ₽»
def price_filter(value):
    if value is None:
        return ''
    try:
        s = f'{value:.2f}'.rstrip('0').rstrip('.')
    except Exception:
        s = str(value)
    return s


if __name__ == "__main__":
    create_app().run(port=5000)
