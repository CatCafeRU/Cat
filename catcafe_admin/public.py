from datetime import date
from flask import Blueprint, abort, render_template, request
from sqlalchemy import select

from models import Coupon, MenuItem, Promotion, db
from .schema import GalleryPhoto, News, promotion_items, utc_now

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
    return render_template("extended/news.html", articles=articles)


@public_bp.get("/news/<int:article_id>")
def news_detail(article_id):
    article = db.session.scalar(published_news().where(News.id == article_id))
    if article is None:
        abort(404)
    return render_template("extended/news.html", article=article)


@public_bp.get("/gallery")
@public_bp.get("/gallery/")
def gallery():
    photos = db.session.scalars(
        select(GalleryPhoto).where(GalleryPhoto.active.is_(True)).order_by(GalleryPhoto.sort_order, GalleryPhoto.id)
    ).all()
    return render_template("extended/gallery.html", photos=photos)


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
    for promo_id, item in links:
        items_by_promotion.setdefault(promo_id, []).append(item)
    coupons = db.session.scalars(
        select(Coupon).where(Coupon.promotion_id.in_(promos), Coupon.active.is_(True)).order_by(Coupon.id)
    )
    coupon_offers = [(promos[coupon.promotion_id], coupon) for coupon in coupons]
    return {"items_by_promotion": items_by_promotion, "coupon_offers": coupon_offers}


@public_bp.after_app_request
def uploaded_media_headers(response):
    if request.endpoint == "media" and request.view_args["filename"].startswith("uploads/"):
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response
