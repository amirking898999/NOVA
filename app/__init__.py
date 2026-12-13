import logging
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request, url_for
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import get_config
from .extensions import compress, csrf, db, limiter, login_manager, migrate
from .services.settings import DEFAULTS, Site, get_settings


def create_app(config_name=None, overrides=None):
    app = Flask(__name__, instance_relative_config=True)
    cfg = get_config(config_name)
    app.config.from_object(cfg)
    if overrides:
        app.config.update(overrides)

    os.makedirs(app.instance_path, exist_ok=True)
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        db_path = Path(app.instance_path, "nova.db").as_posix()
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
    if not app.config.get("UPLOAD_DIR"):
        app.config["UPLOAD_DIR"] = str(Path(app.instance_path, "uploads"))
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)

    if not app.config.get("SECRET_KEY"):
        if app.config["ENV_NAME"] == "production":
            raise RuntimeError("SECRET_KEY is not set. Generate one and put it in your environment (see .env.example).")
        app.config["SECRET_KEY"] = secrets.token_hex(32)
        logging.getLogger(__name__).warning(
            "SECRET_KEY not set: using a temporary key. Sessions reset on every restart.")

    if app.config["TRUSTED_PROXY_COUNT"]:
        n = app.config["TRUSTED_PROXY_COUNT"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)
    compress.init_app(app)
    login_manager.init_app(app)

    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        user = db.session.get(User, int(user_id)) if str(user_id).isdigit() else None
        return user if user and user.active else None

    from .blueprints import admin, auth, public
    app.register_blueprint(public.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(admin.bp)

    register_request_hooks(app)
    register_errors(app)

    from .cli import register_cli
    register_cli(app)
    return app


def register_request_hooks(app):
    @app.before_request
    def make_nonce():
        g.csp_nonce = secrets.token_urlsafe(16)

    @app.context_processor
    def inject_globals():
        try:
            site = get_settings()
        except Exception:  # database unavailable: still render the error page
            db.session.rollback()
            site = Site(DEFAULTS)

        def asset(filename):
            """Static URL with a version so long cache lifetimes are safe."""
            try:
                version = int(os.path.getmtime(os.path.join(app.static_folder, filename)))
            except OSError:
                version = 0
            return url_for("static", filename=filename, v=version)

        return {"site": site, "nonce": getattr(g, "csp_nonce", ""), "asset": asset,
                "year": datetime.now(timezone.utc).year}

    @app.after_request
    def security_headers(resp):
        nonce = getattr(g, "csp_nonce", "")
        analytics = ""
        try:
            if request.blueprint == "public" and get_settings().get("analytics_domain"):
                analytics = " https://plausible.io"
        except Exception:
            db.session.rollback()
        resp.headers.setdefault("Content-Security-Policy", (
            f"default-src 'self'; script-src 'self' 'nonce-{nonce}'{analytics}; "
            f"style-src 'self' 'nonce-{nonce}'; img-src 'self' data:; font-src 'self'; "
            f"connect-src 'self'{analytics}; object-src 'none'; base-uri 'self'; "
            f"form-action 'self'; frame-ancestors 'none'"))
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), interest-cohort=()")
        resp.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if request.is_secure and app.config["ENV_NAME"] == "production":
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")

        path = request.path
        if request.blueprint in ("admin", "auth"):
            resp.headers["Cache-Control"] = "no-store"
        elif path.startswith("/static/js/"):
            resp.headers["Cache-Control"] = "no-cache"  # modules import each other unversioned: always revalidate
        elif path.startswith("/static/") or path.startswith("/media/"):
            pass  # versioned or content-addressed: keep the long cache
        elif resp.mimetype == "text/html":
            resp.headers["Cache-Control"] = "no-cache"
        return resp


def wants_json():
    return request.headers.get("X-Requested-With") == "fetch" or request.accept_mimetypes.best == "application/json"


def register_errors(app):
    def respond(code, title, message):
        if wants_json():
            return jsonify(ok=False, message=message), code
        try:
            site = get_settings()
        except Exception:
            db.session.rollback()
            site = Site(DEFAULTS)
        from .services.seo import make_meta
        seo = make_meta(site, title=title, noindex=True)
        return render_template("public/error.html", code=code, title=title, message=message, seo=seo), code

    @app.errorhandler(404)
    def not_found(_):
        return respond(404, "Page not found", "The page you are looking for does not exist or has moved.")

    @app.errorhandler(403)
    def forbidden(_):
        return respond(403, "Not allowed", "You do not have permission to open this page.")

    @app.errorhandler(405)
    def method_not_allowed(_):
        return respond(405, "Not allowed", "That action is not available here.")

    @app.errorhandler(413)
    def too_large(_):
        return respond(413, "File too large", "That upload is too large. Images can be up to 5 MB.")

    @app.errorhandler(429)
    def rate_limited(_):
        return respond(429, "Too many attempts", "You have tried too many times. Wait a minute and try again.")

    @app.errorhandler(CSRFError)
    def csrf_failed(_):
        return respond(400, "Session expired", "Your session expired or the request could not be verified. "
                                               "Reload the page and try again.")

    @app.errorhandler(500)
    def server_error(_):
        db.session.rollback()
        return respond(500, "Something went wrong", "An unexpected error occurred. Please try again shortly.")
