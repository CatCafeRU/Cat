from unicodedata import normalize

import emoji
from flask import request

from models import MenuItem, db
from .schema import MenuChoice

ICONS = "🍽️ ☕ 🫖 🍵 🧋 🥤 🧃 🥛 🍹 🧊 🥐 🥯 🥞 🧇 🥪 🥗 🍕 🍲 🍰 🧁 🍩 🍪 🍫 🍦 🐾 🐱".split()


def key_for(kind, label):
    label = normalize("NFC", label)
    return label.casefold() if kind == "category" else label.replace("\ufe0f", "")


def init_choices():
    if db.engine.dialect.name == "sqlite":
        db.session.execute(db.text("BEGIN IMMEDIATE"))
    if db.session.scalar(db.select(MenuChoice.key).limit(1)) is not None:
        db.session.commit()
        return
    choices = {}

    def remember(kind, label, translation=""):
        key = key_for(kind, label)
        if (kind, key) not in choices:
            choice = MenuChoice(kind=kind, key=key, label=label, label_en=translation or "")
            db.session.add(choice)
            choices[kind, key] = choice
        return choices[kind, key]

    for dish in MenuItem.query.order_by(MenuItem.id):
        label = " ".join((dish.category or "").split()) or "Без категории"
        category = remember("category", label, dish.category_en)
        dish.category = category.label
        if dish.icon:
            dish.icon = remember("icon", dish.icon).label
    for icon in ICONS:
        remember("icon", icon)
    db.session.commit()


def menu_choices():
    options = {"category": [], "icon": []}
    for choice in MenuChoice.query.order_by(MenuChoice.key):
        options[choice.kind].append(choice)
    return options


def resolve_choice(kind, value):
    creating = value == "__new__"
    if creating:
        value = request.form.get("new_" + kind, "")
    label = " ".join(value.split())
    if not label and kind == "icon" and not creating:
        return ""
    if not label or len(label) > 100:
        raise ValueError("Укажи название категории или выбери эмодзи.")
    if label == "__new__":
        raise ValueError("Это название зарезервировано. Выбери другое.")
    key = key_for(kind, label)
    choice = db.session.get(MenuChoice, (kind, key))
    if choice:
        return choice.label
    if not creating:
        raise ValueError("Выбери значение из списка или добавь новое.")
    if kind == "category" and len(label) > 50:
        raise ValueError("Название категории должно содержать от 1 до 50 символов.")
    if kind == "icon" and (len(label) > 10 or not emoji.is_emoji(label)):
        raise ValueError("Введи один эмодзи длиной до 10 символов.")
    db.session.add(MenuChoice(kind=kind, key=key, label=label))
    return label


def sync_category(values):
    category = db.session.get(MenuChoice, ("category", key_for("category", values["category"])))
    translation = values.get("category_en") or category.label_en
    if translation and translation != category.label_en:
        category.label_en = translation
        db.session.execute(db.update(MenuItem).where(MenuItem.category == category.label)
                           .values(category_en=translation))
    values["category_en"] = translation
