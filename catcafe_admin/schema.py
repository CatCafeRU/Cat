from datetime import datetime, timezone
from models import db


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Admin(db.Model):
    __tablename__ = "catcafe_admin"
    id = db.Column(db.Integer, primary_key=True)
    login = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(254), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="admin")
    permissions = db.Column(db.JSON, nullable=False, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    last_login = db.Column(db.DateTime)
    __table_args__ = (
        db.Index("catcafe_one_superadmin", "role", unique=True, sqlite_where=db.text("role = 'superadmin'")),
    )


class AdminSession(db.Model):
    __tablename__ = "catcafe_admin_session"
    token_hash = db.Column(db.String(64), primary_key=True)
    admin_id = db.Column(db.ForeignKey("catcafe_admin.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    admin = db.relationship(Admin)


class News(db.Model):
    __tablename__ = "cafe_news"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    title_en = db.Column(db.String(200), nullable=False, default="")
    summary = db.Column(db.Text, nullable=False, default="")
    summary_en = db.Column(db.Text, nullable=False, default="")
    body = db.Column(db.Text, nullable=False)
    body_en = db.Column(db.Text, nullable=False, default="")
    image = db.Column(db.String(100), nullable=False, default="")
    published_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    published = db.Column(db.Boolean, nullable=False, default=True)


class Review(db.Model):
    __tablename__ = "cafe_review"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), nullable=False, default="")
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    approved = db.Column(db.Boolean, nullable=False, default=False)


class GalleryPhoto(db.Model):
    __tablename__ = "cafe_galleryphoto"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    title_en = db.Column(db.String(150), nullable=False, default="")
    image = db.Column(db.String(100), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    active = db.Column(db.Boolean, nullable=False, default=True)
    cat_id = db.Column(db.ForeignKey("cafe_cat.id"))


promotion_items = db.Table(
    "cafe_promotion_menu_items",
    db.Column("id", db.Integer, primary_key=True),
    db.Column("promotion_id", db.ForeignKey("cafe_promotion.id"), nullable=False),
    db.Column("menuitem_id", db.ForeignKey("cafe_menuitem.id"), nullable=False),
    db.UniqueConstraint("promotion_id", "menuitem_id"),
)


class MenuChoice(db.Model):
    """Keep the menu vocabulary even if the last dish in a category is removed."""
    __tablename__ = "catcafe_menu_choice"
    kind = db.Column(db.String(12), primary_key=True)
    key = db.Column(db.String(200), primary_key=True)
    label = db.Column(db.String(100), nullable=False)
    label_en = db.Column(db.String(100), nullable=False, default="")
