"""Configuration. Every secret and deployment-specific value comes from the environment."""
import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def env_flag(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def database_url():
    url = os.environ.get("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):  # older providers still emit this scheme
        url = "postgresql://" + url[len("postgres://"):]
    return url


class BaseConfig:
    ENV_NAME = "development"
    TESTING = False
    DEBUG = False
    SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
    SQLALCHEMY_DATABASE_URI = database_url()  # empty -> app factory falls back to instance/nova.db
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "").strip()  # empty -> instance/uploads

    SESSION_COOKIE_NAME = "nova_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    MAX_CONTENT_LENGTH = 6 * 1024 * 1024  # request body cap, also bounds uploads
    WTF_CSRF_TIME_LIMIT = 7200
    SEND_FILE_MAX_AGE_DEFAULT = 31536000  # asset URLs are versioned; JS is overridden to revalidate

    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_ENABLED = True
    MIN_FORM_SECONDS = 3  # contact form submitted faster than this is treated as a bot
    TRUSTED_PROXY_COUNT = int(os.environ.get("TRUSTED_PROXY_COUNT", "0") or 0)

    # Optional lead notification email. Disabled unless MAIL_SERVER and LEAD_NOTIFY_EMAIL are set.
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "").strip()
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587") or 587)
    MAIL_USE_TLS = env_flag("MAIL_USE_TLS", True)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "").strip()
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_FROM = os.environ.get("MAIL_FROM", "").strip()
    LEAD_NOTIFY_EMAIL = os.environ.get("LEAD_NOTIFY_EMAIL", "").strip()


class DevelopmentConfig(BaseConfig):
    pass


class ProductionConfig(BaseConfig):
    ENV_NAME = "production"
    SESSION_COOKIE_SECURE = env_flag("SESSION_COOKIE_SECURE", True)
    REMEMBER_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"


class TestingConfig(BaseConfig):
    ENV_NAME = "testing"
    TESTING = True
    SECRET_KEY = "test-secret-key-not-for-production"
    RATELIMIT_ENABLED = False
    MIN_FORM_SECONDS = 0


CONFIGS = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config(name=None):
    name = (name or os.environ.get("NOVA_ENV") or "development").lower()
    if name not in CONFIGS:
        raise RuntimeError(f"Unknown NOVA_ENV '{name}'. Use development, production or testing.")
    return CONFIGS[name]
