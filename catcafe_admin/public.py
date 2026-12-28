from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from secrets import compare_digest

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, url_for)
from PIL import Image, ImageOps
from sqlalchemy import select

from models import Coupon, MenuItem, Promotion, db
from .auth import csrf_token, email_valid
from .language import localized, t
from .schema import GalleryPhoto, News, Review, promotion_items, utc_now

public_bp = Blueprint("updates", __name__)


def current_promotions():
    today = date.today()
    promos = Promotion.query.filter_by(active=True).all()
    return [
        p for p in promos
        if (p.starts_at is None or p.starts_at <= today)
        and (p.ends_at is None or p.ends_at >= today)
    ]


def published_news():
    return select(News).where(News.published.is_(True), News.published_at <= utc_now())


@public_bp.get("/news")
@public_bp.get("/news/")
def news_list():
    articles = db.session.scalars(published_news().order_by(News.published_at.desc(), News.id.desc())).all()
    return render_template("extended/news.html", articles=articles, preview_url=preview_url)


@public_bp.get("/news/<int:article_id>")
def news_detail(article_id):
    article = db.session.scalar(published_news().where(News.id == article_id))
    if article is None:
        abort(404)
    return render_template("extended/news.html", article=article, image_url=image_url)


@public_bp.get("/gallery")
@public_bp.get("/gallery/")
def gallery():
    photos = db.session.scalars(
        select(GalleryPhoto).where(GalleryPhoto.active.is_(True)).order_by(GalleryPhoto.sort_order, GalleryPhoto.id)
    ).all()
    return render_template("extended/gallery.html", photos=photos)


def price_with_coupon(price, coupon):
    if price is None or coupon.discount_value is None:
        return None
    if coupon.discount_type == "percent":
        discount = price * coupon.discount_value / 100
    elif coupon.discount_type == "fixed":
        discount = coupon.discount_value
    else:
        return None
    return max(Decimal(0), price - discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@public_bp.app_context_processor
def offer_details():
    if request.endpoint not in ("menu", "promotions"):
        return {}
    promos = {promo.id: promo for promo in current_promotions()}
    links = db.session.execute(
        select(promotion_items.c.promotion_id, MenuItem)
        .join(MenuItem, MenuItem.id == promotion_items.c.menuitem_id)
        .where(promotion_items.c.promotion_id.in_(promos), MenuItem.active.is_(True))
        .order_by(MenuItem.sort_order, MenuItem.id)
    )
    items_by_promotion = {}
    offers = {}
    for promo_id, item in links:
        offers.setdefault(item.id, []).append(promos[promo_id])
        items_by_promotion.setdefault(promo_id, []).append(item)
    coupons = db.session.scalars(
        select(Coupon).where(Coupon.promotion_id.in_(promos), Coupon.active.is_(True)).order_by(Coupon.id)
    )
    coupon_offers = [(promos[coupon.promotion_id], coupon) for coupon in coupons]
    return {
        "price_with_coupon": price_with_coupon,
        "offers": offers,
        "items_by_promotion": items_by_promotion,
        "coupon_offers": coupon_offers,
    }


@public_bp.after_app_request
def uploaded_media_headers(response):
    if request.endpoint == "media" and request.view_args["filename"].startswith("uploads/"):
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@public_bp.route("/reviews", methods=["GET", "POST"], strict_slashes=False)
def reviews():
    error = None
    if request.method == "POST":
        submitted = request.form.get("csrf", "").encode()
        if not compare_digest(csrf_token().encode(), submitted):
            abort(400)
        name, email, text = (request.form.get(key, "").strip() for key in ("name", "email", "text"))
        if not name or len(name) > 100:
            error = t("Укажи имя до 100 символов.", "Enter a name of up to 100 characters.")
        elif not email_valid(email):
            error = t("Проверь адрес электронной почты.", "Check your email address.")
        elif not text or len(text) > 3000:
            error = t("Напиши отзыв до 3000 символов.", "Enter a review of up to 3,000 characters.")
        else:
            db.session.add(Review(name=name, email=email, text=text, approved=False))
            db.session.commit()
            flash(t("Спасибо! Отзыв отправлен на модерацию.", "Thank you! Your review is awaiting approval."), "review")
            return redirect(url_for("updates.reviews"))
    published = Review.query.filter_by(approved=True).order_by(Review.created_at.desc(), Review.id.desc())
    return render_template("extended/reviews.html", reviews=published, error=error,
                           csrf=csrf_token()), 422 if error else 200


def placeholder():
    return url_for("static", filename="paw.svg")


def image_source(article):
    root = Path(current_app.config["MEDIA_ROOT"]).resolve()
    if article.image:
        source = (root / article.image).resolve()
        if source.is_relative_to(root) and source.is_file():
            return source
    return None


def image_url(article):
    return url_for("media", filename=article.image) if image_source(article) else placeholder()


def preview_url(article):
    return url_for("updates.thumbnail", article_id=article.id) if article.image else placeholder()


@lru_cache(maxsize=64)
def thumbnail_bytes(source, modified_ns):
    """Use the file timestamp in the cache key so replacements invalidate the image."""
    with Image.open(source, formats=("JPEG", "PNG", "WEBP")) as img:
        if img.width * img.height > 24_000_000:
            raise ValueError("Image too large")
        img.thumbnail((480, 360))
        output = BytesIO()
        ImageOps.exif_transpose(img).save(output, "WEBP", quality=78)
    return output.getvalue()


@public_bp.get("/news/<int:article_id>/thumbnail")
def thumbnail(article_id):
    article = db.session.scalar(published_news().where(News.id == article_id))
    if article is None:
        abort(404)
    try:
        source = image_source(article)
        if source is None:
            return redirect(placeholder())
        data = thumbnail_bytes(source, source.stat().st_mtime_ns)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return redirect(placeholder())
    response = current_app.response_class(data, mimetype="image/webp")
    response.cache_control.no_cache = True
    response.add_etag()
    return response.make_conditional(request)


@public_bp.get("/api/news")
def news_api():
    articles = db.session.scalars(published_news().order_by(News.published_at.desc(), News.id.desc()))
    return jsonify([{
        "id": item.id, "title": localized(item, "title"), "summary": localized(item, "summary"),
        "published_at": item.published_at.isoformat() + "Z",
        "url": url_for("updates.news_detail", article_id=item.id),
        "image_url": image_url(item),
        "thumbnail_url": preview_url(item),
    } for item in articles])
