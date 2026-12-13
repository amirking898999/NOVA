import io
import re

import pytest
from PIL import Image

from app import create_app
from app.extensions import db
from app.models import User

PASSWORD = "correct-horse-battery-staple"
ADMIN_EMAIL = "owner@example.com"
TOKEN_RE = re.compile(r'name="csrf_token"[^>]*value="([^"]+)"|value="([^"]+)"[^>]*name="csrf_token"')


@pytest.fixture
def app(tmp_path):
    app = create_app("testing", {
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        "UPLOAD_DIR": str(tmp_path / "uploads"),
    })
    # Do not keep an app context open: each request must get a fresh one, like production.
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def seeded(app):
    from app.seed import seed_demo
    with app.app_context():
        seed_demo()
    return app


@pytest.fixture
def admin(app):
    with app.app_context():
        user = User(email=ADMIN_EMAIL)
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()
    return ADMIN_EMAIL


def token(client, url):
    html = client.get(url).get_data(as_text=True)
    match = TOKEN_RE.search(html)
    assert match, f"no CSRF token found on {url}"
    return match.group(1) or match.group(2)


def hidden(client, url, name):
    html = client.get(url).get_data(as_text=True)
    return re.search(rf'name="{name}"[^>]*value="([^"]*)"', html).group(1)


def login(client, email=ADMIN_EMAIL, password=PASSWORD, follow=False):
    return client.post("/admin/login", data={"csrf_token": token(client, "/admin/login"),
                                             "email": email, "password": password}, follow_redirects=follow)


@pytest.fixture
def auth(client, admin):
    assert login(client).status_code == 302
    return client


def post(client, url, data=None, token_url=None, **kw):
    """POST with a valid CSRF token taken from token_url (defaults to url)."""
    payload = dict(data or {})
    payload["csrf_token"] = token(client, token_url or url)
    return client.post(url, data=payload, **kw)


def contact_data(client, **over):
    data = {"csrf_token": token(client, "/contact"), "ts": hidden(client, "/contact", "ts"),
            "name": "Ada Lovelace", "email": "ada@example.org", "company": "Analytical Ltd",
            "project_type": "Not sure yet", "budget": "",
            "message": "We need a new website for our engine company, with a booking form.",
            "consent": "y", "website": ""}
    data.update(over)
    return data


def png_bytes(size=(1200, 900), color="red", fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    buf.seek(0)
    return buf
