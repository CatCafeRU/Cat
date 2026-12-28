"""Initialize a new SQLite database and support explicit legacy cleanup."""
import json
import sqlite3
from datetime import datetime
from contextlib import closing
from pathlib import Path

import click
from sqlalchemy import inspect

from models import db
from .schema import News, Review

# Keep parents before dependent rows. Never import sessions or accounts.
DEMO_TABLES = (
    "cat", "slide", "contact", "page", "galleryphoto", "news", "review",
    "menuitem", "promotion", "coupon", "promotion_menu_items",
)
LEGACY_TABLES = (
    "django_admin_log", "django_session", "auth_group_permissions",
    "auth_user_groups", "auth_user_user_permissions", "auth_permission",
    "auth_group", "auth_user", "django_content_type", "django_migrations",
)


def initialize_database():
    if db.engine.dialect.name != "sqlite":
        db.create_all()
        return
    with db.engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        new_site = not inspect(conn).has_table("cafe_menuitem")
        db.metadata.create_all(conn)
        if not new_site:
            return
        demo = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8"))
        for name in DEMO_TABLES:
            table = db.metadata.tables["cafe_" + name]
            for row in demo[name]:
                # SQLite stores the fixture dates in ISO format.
                columns = [table.c[key].name for key in row]
                placeholders = ", ".join("?" for _ in columns)
                conn.exec_driver_sql(
                    f"INSERT INTO {table.name} ({', '.join(columns)}) VALUES ({placeholders})",
                    tuple(row.values()),
                )


@click.command("cleanup-django")
@click.confirmation_option(prompt="Удалить старые таблицы Django, включая учётные записи и сессии Django?")
def cleanup_django():
    """Back up SQLite before removing obsolete Django tables and related auth tables."""
    if db.engine.dialect.name != "sqlite":
        raise click.ClickException("Команда поддерживает только SQLite.")
    with db.engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        tables = set(inspect(conn).get_table_names())
        legacy = tables.intersection(LEGACY_TABLES)
        if not legacy:
            click.echo("Старых таблиц Django нет.")
            return
        for table in tables - legacy:
            for fk in inspect(conn).get_foreign_keys(table):
                if fk["referred_table"] in legacy:
                    raise click.ClickException(f"Таблица {table} использует данные Django. Удаление отменено.")
        filename = conn.exec_driver_sql("PRAGMA database_list").first()[2]
        if not filename:
            raise click.ClickException("Для резервной копии нужна файловая база.")
        backup = Path(filename + ".before-django.sqlite3")
        try:
            backup.touch(mode=0o600, exist_ok=False)
        except FileExistsError as exc:
            raise click.ClickException(f"Копия уже существует: {backup}. Перенесите её перед повтором.") from exc
        with closing(sqlite3.connect(filename)) as source, closing(sqlite3.connect(backup)) as target:
            source.backup(target)
        click.echo(f"Резервная копия: {backup}")
        for table in LEGACY_TABLES:
            if table in legacy:
                conn.exec_driver_sql(f"DROP TABLE {table}")
        if conn.exec_driver_sql("PRAGMA foreign_key_check").first():
            raise click.ClickException("Нарушена целостность данных. Удаление отменено.")
        click.echo("Удалено таблиц: " + str(len(legacy)))


@click.command("seed-sprint3")
def seed_sprint():
    """Add examples to an existing demo site, preserving user content."""
    demo = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8"))
    old_titles = ("Мы открылись", "Знакомьтесь: наши котики", "Новинки в меню")
    legacy_en = ("We are open", "Meet our cats", "New on the menu")
    legacy_times = (307733, 312448, 316785)
    news_count = review_count = 0
    for old_title, row in zip(old_titles, demo["news"], strict=True):
        original_id = row.pop("id")
        row["published_at"] = datetime.fromisoformat(row["published_at"])
        if News.query.filter_by(title=row["title"]).first():
            continue
        old = News.query.filter_by(
            id=original_id, title=old_title, published=True, image="",
            title_en=legacy_en[original_id - 1],
            published_at=datetime(2026, 11, 18, 18, 8, 9, legacy_times[original_id - 1]),
            summary="Пример новости для демонстрации сайта.",
            body="Это демонстрационная новость. Замените её настоящей историей в админке.",
            summary_en="A sample news story for the site.",
            body_en="This is a demo news story. Replace it in the admin panel.",
        ).first()
        if old:
            for field, value in row.items():
                setattr(old, field, value)
        else:
            db.session.add(News(**row))
        news_count += 1
    for row in demo["review"]:
        if not Review.query.filter_by(email=row["email"]).first():
            row["created_at"] = datetime.fromisoformat(row["created_at"])
            db.session.add(Review(**row))
            review_count += 1
    db.session.commit()
    click.echo(f"Добавлено или обновлено новостей — {news_count}. Добавлено отзывов — {review_count}.")
