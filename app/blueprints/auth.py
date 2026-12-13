from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db, limiter
from ..forms import LoginForm
from ..models import User, utcnow

bp = Blueprint("auth", __name__, url_prefix="/admin")
_DUMMY_HASH = generate_password_hash("not-a-real-password")  # keeps timing similar for unknown emails


def safe_next(target):
    """Only allow same-site paths inside /admin to stop open redirects."""
    if not target or "\\" in target:
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not parsed.path.startswith("/admin"):
        return None
    return target


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute; 60 per hour", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(db.select(User).filter_by(email=form.email.data.lower()))
        if user is None:
            check_password_hash(_DUMMY_HASH, form.password.data)
        if user and user.active and user.check_password(form.password.data):
            session.clear()
            login_user(user)
            user.last_login_at = utcnow()
            db.session.commit()
            return redirect(safe_next(request.args.get("next")) or url_for("admin.dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("admin/login.html", form=form), (422 if form.errors else 200)


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
