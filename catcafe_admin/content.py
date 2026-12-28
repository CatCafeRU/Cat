import re
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from PIL import Image
from sqlalchemy.exc import IntegrityError

from models import Cat, Contact, Coupon, MenuItem, Page, Promotion, Slide, db
from .choices import menu_choices, resolve_choice, sync_category
from .auth import admin_bp, email_valid, require
from .schema import GalleryPhoto, News, Review, promotion_items, utc_now


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    kind: str = "text"
    required: bool = True
    limit: int = 0


@dataclass(frozen=True)
class Section:
    model: type
    title: str
    fields: tuple[Field, ...]
    create: bool = False
    delete: bool = False

    @property
    def image_field(self):
        return next((field.name for field in self.fields if field.kind == "file"), None)


RESOURCES = {
    "menu": Section(MenuItem, "name", (
        Field("category", "Категория", "choice", limit=100),
        Field("icon", "Иконка (эмодзи)", "choice", required=False, limit=10),
        Field("name", "Название", limit=150),
        Field("description", "Описание", "textarea", False, 12000),
        Field("price", "Цена, ₽", "decimal"),
        Field("calories", "Калорийность, ккал", "decimal", False),
        Field("protein", "Белки, г", "decimal", False),
        Field("fat", "Жиры, г", "decimal", False),
        Field("carbs", "Углеводы, г", "decimal", False),
        Field("image", "Фотография блюда", "file", False),
    ), create=True, delete=True),
    "promotions": Section(Promotion, "title", (
        Field("title", "Название", limit=200),
        Field("description", "Описание", "textarea", limit=12000),
        Field("starts_at", "Начало", "date", False),
        Field("ends_at", "Окончание", "date", False),
        Field("active", "Акция активна", "checkbox"),
        Field("show_banner", "Показывать на главной", "checkbox"),
    ), create=True, delete=True),
    "coupons": Section(Coupon, "code", (
        Field("code", "Код", limit=80),
        Field("promotion_id", "Акция", "promotion"),
        Field("discount_type", "Тип скидки", "discount"),
        Field("discount_value", "Размер скидки", "decimal"),
        Field("min_order", "Минимальный заказ, ₽", "decimal", False),
        Field("conditions", "Условия выдачи", "textarea", False, 12000),
        Field("active", "Купон активен", "checkbox"),
    ), create=True, delete=True),
    "news": Section(News, "title", (
        Field("title", "Заголовок", limit=200),
        Field("summary", "Краткое содержание", "textarea", limit=3000),
        Field("body", "Текст", "textarea", limit=30000),
        Field("published_at", "Дата публикации", "date"),
        Field("image", "Фотография", "file", False),
        Field("published", "Опубликовать", "checkbox"),
    ), create=True, delete=True),
    "reviews": Section(Review, "name", (
        Field("name", "Имя", limit=100),
        Field("email", "Email", "email", limit=254),
        Field("text", "Отзыв", "textarea", limit=3000),
        Field("approved", "Опубликовать на сайте", "checkbox"),
    ), create=True, delete=True),
    "cats": Section(Cat, "name", (
        Field("name", "Имя кота", limit=100),
        Field("bio", "Биография", "textarea", limit=3000),
        Field("photo", "Фотография кота", "file"),
        Field("sort_order", "Порядок", "integer"),
        Field("active", "Показывать в разделе «Коты»", "checkbox"),
    ), create=True, delete=True),
    "gallery": Section(GalleryPhoto, "title", (
        Field("title", "Подпись", limit=150),
        Field("image", "Фотография", "file"),
        Field("sort_order", "Порядок", "integer"),
        Field("active", "Показывать в галерее", "checkbox"),
    ), create=True, delete=True),
    "slides": Section(Slide, "caption", (
        Field("caption", "Подпись", limit=200),
        Field("image", "Изображение", "file"),
        Field("sort_order", "Порядок", "integer"),
        Field("active", "Показывать в карусели", "checkbox"),
    ), create=True, delete=True),
    "about": Section(Page, "title", (
        Field("title", "Заголовок", limit=200),
        Field("body", "Текст (разделяй абзацы пустой строкой)", "textarea", limit=30000),
    )),
    "contacts": Section(Contact, "address", (
        Field("address", "Адрес", limit=250),
        Field("phone", "Телефон", limit=50),
        Field("email", "Email", "email", limit=254),
        Field("hours", "Часы работы", limit=150),
        Field("map_url", "URL карты", "url", False, 200),
        Field("social_url", "URL соцсети", "url", False, 200),
    )),
}


# Add optional English fields only where the data model has a translation.
def localized(spec):
    fields = []
    for field in spec.fields:
        fields.append(field)
        name = field.name + "_en"
        if hasattr(spec.model, name):
            kind = "textarea" if field.kind == "textarea" else "text"
            fields.append(Field(name, field.label + " (EN)", kind, False, field.limit))
    return Section(spec.model, spec.title, tuple(fields), spec.create, spec.delete)


def spec_for(section):
    spec = RESOURCES.get(section)
    if not spec:
        abort(404)
    require(section)
    return localized(spec)


def records_for(section, spec):
    query = db.select(spec.model).order_by(spec.model.id)
    if section == "about":
        query = query.filter_by(slug="about")
    if section == "contacts":
        query = query.limit(1)
    if section == "news":
        query = query.order_by(None).order_by(News.published_at.desc(), News.id.desc())
    if section == "reviews":
        query = query.order_by(None).order_by(Review.approved, Review.created_at.desc(), Review.id.desc())
    if section in ("cats", "gallery", "slides"):
        query = query.order_by(None).order_by(spec.model.sort_order, spec.model.id)
    return db.session.scalars(query).all()


def record_for(section, spec, record_id):
    record = db.get_or_404(spec.model, record_id)
    if section == "about" and record.slug != "about":
        abort(404)
    if section == "contacts" and record.id != db.session.scalar(db.select(Contact.id).order_by(Contact.id).limit(1)):
        abort(404)
    return record


def fresh_record(section, spec):
    if section == "menu":
        return MenuItem(category_en="", name_en="", description_en="", icon="🍽️", sort_order=0, active=True)
    if section == "promotions":
        return Promotion(title_en="", description_en="", active=True, show_banner=False)
    if section == "coupons":
        return Coupon(discount_en="", conditions_en="", active=True, discount_type="percent")
    if section == "news":
        return News(published_at=utc_now(), published=True)
    if section == "reviews":
        return Review(approved=False)
    if section in ("cats", "slides"):
        last = db.session.scalar(db.select(db.func.max(spec.model.sort_order)))
        order = 0 if last is None else min(last + 1, 9999999)
        return spec.model(sort_order=order, active=True)
    return spec.model(sort_order=0, active=True)


def prefill_copy(section, record):
    """Use a server-side source ID only. The new record owns its own file."""
    source_id = request.args.get("copy_from", type=int)
    if source_id is None or not 0 < source_id < 2**63 or section not in ("cats", "slides"):
        abort(400)
    if section == "slides":
        require("cats")
        source = db.get_or_404(Cat, source_id)
        record.caption, record.caption_en = source.name, source.name_en
        record.image = source.photo
    else:
        require("slides")
        source = db.get_or_404(Slide, source_id)
        record.name = (source.caption or "")[:100]
        record.name_en = (source.caption_en or "")[:100]
        record.photo = source.image


def copy_image(relative_path):
    root = Path(current_app.config["MEDIA_ROOT"]).resolve()
    source = (root / relative_path).resolve()
    if not source.is_relative_to(root) or not source.is_file():
        raise ValueError("Исходное фото недоступно. Выбери новый файл.")
    with source.open("rb") as stream:
        return save_image(stream)


@admin_bp.get("/<section>")
def content_list(section):
    spec = spec_for(section)
    template = "admin/animals.html" if section in ("cats", "slides") else "admin/content_list.html"
    return render_template(template, section=section, spec=spec, records=records_for(section, spec))


@admin_bp.route("/<section>/new", methods=("GET", "POST"))
@admin_bp.route("/<section>/<int:record_id>", methods=("GET", "POST"))
def edit_content(section, record_id=None):
    spec = spec_for(section)
    if record_id is None and not spec.create:
        abort(404)
    record = record_for(section, spec, record_id) if record_id is not None else fresh_record(section, spec)
    copying = record_id is None and "copy_from" in request.args
    if copying:
        prefill_copy(section, record)
    image_field = spec.image_field
    current_image = getattr(record, image_field, None) if image_field else None
    if request.method == "POST":
        uploaded = None
        try:
            values = read_fields(spec, record)
            if section == "menu":
                sync_category(values)
            if section == "promotions":
                start, end = values["starts_at"], values["ends_at"]
                if start and end and end < start:
                    raise ValueError("Акция должна заканчиваться не раньше её начала.")
            if section == "coupons":
                set_discount_label(values)
            if image_field:
                if image := request.files.get(image_field):
                    uploaded = save_image(image.stream)
                elif copying and current_image:
                    uploaded = copy_image(current_image)
                if uploaded:
                    values[image_field] = uploaded
            for name, value in values.items():
                setattr(record, name, value)
            db.session.add(record)
            db.session.commit()
        except (ValueError, IntegrityError, OSError) as exc:
            db.session.rollback()
            remove_managed_image(uploaded)
            if isinstance(exc, ValueError):
                error = str(exc)
            elif isinstance(exc, IntegrityError):
                error = "Не удалось сохранить запись. Проверь уникальность кода и связанные записи."
            else:
                current_app.logger.exception("Failed to store a media upload")
                error = "Не удалось сохранить изображение."
            return render_editor(section, spec, record, record_id, error), 422
        except Exception:
            db.session.rollback()
            remove_managed_image(uploaded)
            raise
        if uploaded and record_id is not None:
            remove_managed_image(current_image)
        flash("Изменения сохранены.")
        return redirect(url_for("backoffice.content_list", section=section))
    return render_editor(section, spec, record, record_id)


def render_editor(section, spec, record, record_id, error=None):
    values = {}
    for field in spec.fields:
        value = getattr(record, field.name, None)
        if isinstance(value, datetime):
            value = value.date()
        if request.method == "POST" and field.kind != "file":
            value = field.name in request.form if field.kind == "checkbox" else request.form.get(field.name, "")
        values[field.name] = value if value is not None else ""
    promotions = []
    if section == "coupons":
        promotions = db.session.scalars(db.select(Promotion).order_by(Promotion.title)).all()
    return render_template("admin/content_edit.html", section=section, spec=spec, record_id=record_id,
                           values=values, promotions=promotions, error=error,
                           choices=menu_choices() if section == "menu" else {})


def read_fields(spec, record):
    values = {}
    for field in spec.fields:
        if field.kind == "checkbox":
            values[field.name] = field.name in request.form
            continue
        if field.kind == "file":
            if field.required and not getattr(record, field.name) and not request.files.get(field.name):
                raise ValueError(f"{field.label} — обязательное поле.")
            continue
        value = request.form.get(field.name, "").strip()
        if field.kind == "choice":
            values[field.name] = resolve_choice(field.name, value)
            continue
        if field.name.endswith("_en") and field.name not in request.form:
            continue
        if field.required and not value:
            raise ValueError(f"{field.label} — обязательное поле.")
        if field.limit and len(value) > field.limit:
            raise ValueError(f"{field.label} — максимум {field.limit} символов.")
        try:
            values[field.name] = parse_value(field, value)
        except ValueError as exc:
            if field.kind == "decimal":
                raise ValueError(f"{field.label} — введи от 0 до 9 999 999,99, до двух знаков после запятой.") from exc
            if field.name == "phone":
                raise ValueError("Телефон — введи 7–15 цифр. Можно использовать + в начале, пробелы, скобки и дефисы.") from exc
            raise ValueError(f"{field.label} — недопустимое значение.") from exc
    return values


def parse_value(field, value):
    if field.kind == "decimal":
        if not value:
            return None
        if not re.fullmatch(r"[0-9]{1,7}(?:[.,][0-9]{1,2})?", value):
            raise ValueError
        return Decimal(value.replace(",", "."))
    if field.kind == "integer":
        if not re.fullmatch(r"[0-9]{1,7}", value):
            raise ValueError
        return int(value)
    if field.kind == "date":
        if not value:
            return None
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        day = date.fromisoformat(value)
        return datetime.combine(day, time.min) if field.name == "published_at" else day
    if field.kind == "promotion":
        if not re.fullmatch(r"[0-9]{1,18}", value) or not db.session.get(Promotion, int(value)):
            raise ValueError
        return int(value)
    if field.kind == "discount" and value not in ("percent", "fixed"):
        raise ValueError
    if field.kind == "email" and not email_valid(value):
        raise ValueError
    if field.name == "phone" and (
        not re.fullmatch(r"\+?[0-9 ()-]+", value) or not 7 <= len(re.findall(r"[0-9]", value)) <= 15
    ):
        raise ValueError
    if field.kind == "url" and value:
        parsed = urlsplit(value)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username:
            raise ValueError
    return value


def set_discount_label(values):
    amount = values["discount_value"]
    percent = values["discount_type"] == "percent"
    if not amount or (percent and amount > 100):
        raise ValueError("Скидка должна быть больше нуля. Для процентов максимум — 100.")
    amount_label = format(amount, "f")
    if "." in amount_label:
        amount_label = amount_label.rstrip("0").rstrip(".")
    values["discount"] = f"{amount_label}%" if percent else f"{amount_label} ₽"
    values["discount_en"] = values["discount"]


def save_image(stream):
    data = stream.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise ValueError("Размер изображения не должен превышать 5 МБ.")
    if data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR" and data.endswith(b"IEND\xaeB\x60\x82"):
        extension = "png"
    elif data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"):
        extension = "jpg"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP" and int.from_bytes(data[4:8], "little") == len(data) - 8:
        extension = "webp"
    else:
        raise ValueError("Загрузи изображение в формате PNG, JPEG или WebP.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as img:
            if img.width * img.height > 24_000_000:
                raise ValueError("Изображение слишком большое. Максимум 24 мегапикселя.")
            img.load()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Изображение повреждено. Выбери другой файл.") from exc
    path = f"uploads/{uuid4().hex}.{extension}"
    destination = Path(current_app.config["MEDIA_ROOT"]) / path
    destination.parent.mkdir(exist_ok=True, parents=True)
    try:
        destination.write_bytes(data)
    except OSError:
        remove_managed_image(path)
        raise
    return path


def remove_managed_image(path):
    if path and re.fullmatch(r"uploads/[a-f0-9]{32}\.(jpg|png|webp)", path):
        # Legacy imports may reference one upload from multiple sections.
        columns = (Cat.photo, Slide.image, GalleryPhoto.image, MenuItem.image,
                   News.image, Page.image, Page.team_image)
        referenced = db.or_(*(db.select(column).where(column == path).exists() for column in columns))
        if db.session.scalar(db.select(referenced)):
            return
        try:
            (Path(current_app.config["MEDIA_ROOT"]) / path).unlink(missing_ok=True)
        except OSError:
            current_app.logger.exception("Failed to remove a media upload")


@admin_bp.route("/<section>/<int:record_id>/delete", methods=("GET", "POST"))
def delete_content(section, record_id):
    spec = spec_for(section)
    if not spec.delete:
        abort(404)
    record = record_for(section, spec, record_id)
    if request.method == "GET":
        return render_template("admin/delete.html", section=section, record=record, spec=spec)
    image = getattr(record, spec.image_field) if spec.image_field else None
    if section == "cats":
        # Gallery entries can outlive the cat they reference.
        db.session.execute(db.update(GalleryPhoto).where(GalleryPhoto.cat_id == record_id).values(cat_id=None))
    if section == "promotions":
        db.session.execute(db.delete(promotion_items).where(promotion_items.c.promotion_id == record_id))
        db.session.execute(db.delete(Coupon).where(Coupon.promotion_id == record_id))
    if section == "menu":
        db.session.execute(db.delete(promotion_items).where(promotion_items.c.menuitem_id == record_id))
    db.session.delete(record)
    db.session.commit()
    remove_managed_image(image)
    flash("Запись удалена.")
    return redirect(url_for("backoffice.content_list", section=section))


@admin_bp.route("/promotions/<int:record_id>/items", methods=("GET", "POST"))
def edit_promotion_items(record_id):
    require("promotions")
    promotion = db.get_or_404(Promotion, record_id)
    items = db.session.scalars(db.select(MenuItem).order_by(MenuItem.category, MenuItem.name)).all()
    linked = {str(item_id) for item_id in db.session.scalars(
        db.select(promotion_items.c.menuitem_id).where(promotion_items.c.promotion_id == record_id)
    )}
    if request.method == "POST":
        selected = set(request.form.getlist("item_id"))
        if selected - {str(item.id) for item in items}:
            abort(422, "Выбрана неизвестная позиция меню.")
        db.session.execute(db.delete(promotion_items).where(promotion_items.c.promotion_id == record_id))
        if selected:
            db.session.execute(db.insert(promotion_items), [
                {"promotion_id": record_id, "menuitem_id": int(item_id)} for item_id in sorted(selected)
            ])
        db.session.commit()
        flash("Позиции акции сохранены.")
        return redirect(url_for("backoffice.content_list", section="promotions"))
    return render_template("admin/promotion_items.html", promotion=promotion, items=items, linked=linked)


@admin_bp.post("/reviews/<int:record_id>/<any(approve,hide):action>")
def moderate_review(record_id, action):
    require("reviews")
    review = db.get_or_404(Review, record_id)
    review.approved = action == "approve"
    db.session.commit()
    flash("Отзыв опубликован." if review.approved else "Отзыв скрыт.")
    return redirect(url_for("backoffice.content_list", section="reviews"))
