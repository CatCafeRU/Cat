import os
from pathlib import Path

from flask import Flask, current_app, send_from_directory
from jinja2 import ChoiceLoader, FileSystemLoader, PrefixLoader
from sqlalchemy import event

import app as original
from catcafe_admin.content import admin_bp
from catcafe_admin.public import public_bp
from models import db


def create_app(config=None):
    root = Path(__file__).resolve().parent
    app = Flask(__name__, root_path=str(root))
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.getenv("SQLITE_PATH", original.app.config["SQLALCHEMY_DATABASE_URI"]),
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
        raise RuntimeError("Установи переменную окружения CATCAFE_SECRET_KEY.")

    db.init_app(app)
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            event.listen(db.engine, "connect", enable_sqlite_foreign_keys)
        db.create_all()

    for rule in original.app.url_map.iter_rules():
        if rule.endpoint != "static":
            app.url_map.add(rule.empty())
            app.view_functions[rule.endpoint] = original.app.view_functions[rule.endpoint]
    app.view_functions["media"] = serve_media
    app.context_processor(original.inject_globals)
    app.register_error_handler(404, original.not_found)
    app.add_template_filter(original.price_filter, "price")

    app.jinja_loader = ChoiceLoader([
        FileSystemLoader(root / "templates" / "extended"),
        PrefixLoader({"legacy": FileSystemLoader(root / "templates")}),
        app.jinja_loader,
    ])
    app.register_blueprint(admin_bp)
    app.register_blueprint(public_bp)
    app.jinja_env.globals["public_updates_enabled"] = True
    return app


def enable_sqlite_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")


def serve_media(filename):
    return send_from_directory(current_app.config["MEDIA_ROOT"], filename)


if __name__ == "__main__":
    create_app().run(port=8000)
