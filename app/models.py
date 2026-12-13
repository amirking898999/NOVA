from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

STATUSES = ("draft", "published")
LEAD_STATUSES = ("new", "read", "archived")


def utcnow():
    """Naive UTC timestamps: consistent across SQLite and PostgreSQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Timestamps:
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Publishable(Timestamps):
    status = db.Column(db.String(10), default="draft", nullable=False, index=True)
    position = db.Column(db.Integer, default=0, nullable=False)

    @classmethod
    def published(cls):
        return db.select(cls).where(cls.status == "published").order_by(cls.position, cls.id)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    last_login_at = db.Column(db.DateTime)

    @property
    def is_active(self):
        return bool(self.active)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class SiteSetting(db.Model):
    __tablename__ = "site_settings"
    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.Text, default="", nullable=False)


class Service(Publishable, db.Model):
    __tablename__ = "services"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False)
    summary = db.Column(db.String(300), nullable=False)
    deliverables = db.Column(db.Text, default="", nullable=False)  # one per line
    cta_label = db.Column(db.String(60), default="Discuss this service", nullable=False)

    @property
    def deliverable_list(self):
        return [line.strip() for line in (self.deliverables or "").splitlines() if line.strip()]


class Project(Publishable, db.Model):
    __tablename__ = "projects"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False)
    category = db.Column(db.String(60), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    cover_image = db.Column(db.String(64))
    cover_alt = db.Column(db.String(200), default="", nullable=False)
    project_url = db.Column(db.String(500))
    technologies = db.Column(db.String(300), default="", nullable=False)  # comma separated
    is_concept = db.Column(db.Boolean, default=True, nullable=False)

    @property
    def tech_list(self):
        return [t.strip() for t in (self.technologies or "").split(",") if t.strip()]

    @property
    def art_variant(self):
        """Deterministic 0-5 value that picks a generated cover when no image is uploaded."""
        return sum(ord(c) for c in self.slug or "") % 6


class FAQItem(Publishable, db.Model):
    __tablename__ = "faq_items"
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(200), nullable=False)
    answer = db.Column(db.Text, nullable=False)


class Testimonial(Publishable, db.Model):
    __test__ = False  # keeps pytest from trying to collect this model as a test class
    __tablename__ = "testimonials"
    id = db.Column(db.Integer, primary_key=True)
    quote = db.Column(db.Text, nullable=False)
    author_name = db.Column(db.String(100), nullable=False)
    author_role = db.Column(db.String(100), default="", nullable=False)
    company = db.Column(db.String(120), default="", nullable=False)


class Lead(db.Model):
    __tablename__ = "leads"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), nullable=False)
    company = db.Column(db.String(120), default="", nullable=False)
    project_type = db.Column(db.String(120), default="", nullable=False)
    budget = db.Column(db.String(80), default="", nullable=False)
    message = db.Column(db.Text, nullable=False)
    consent = db.Column(db.Boolean, default=False, nullable=False)
    status = db.Column(db.String(10), default="new", nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
