import pytest

from app.extensions import db
from app.models import User

from .conftest import ADMIN_EMAIL, PASSWORD, login, post, token

PROTECTED = ["/admin/", "/admin/services/", "/admin/services/new", "/admin/projects/", "/admin/projects/new",
             "/admin/faqs/", "/admin/testimonials/", "/admin/leads/", "/admin/leads/export.csv",
             "/admin/settings", "/admin/account", "/admin/leads/1", "/admin/services/1/edit"]


@pytest.mark.parametrize("url", PROTECTED)
def test_admin_routes_require_login(client, url):
    resp = client.get(url)
    assert resp.status_code == 302 and "/admin/login" in resp.headers["Location"]


@pytest.mark.parametrize("url", ["/admin/services/1/delete", "/admin/services/1/toggle", "/admin/leads/1/delete",
                                 "/admin/leads/1/status", "/admin/logout"])
def test_admin_posts_require_login(client, url):
    resp = client.post(url, data={})
    assert resp.status_code in (302, 400)
    if resp.status_code == 302:
        assert "/admin/login" in resp.headers["Location"]


def test_login_page(client):
    html = client.get("/admin/login").get_data(as_text=True)
    assert "Sign in" in html and "noindex" in html


def test_successful_login_and_dashboard(client, admin):
    resp = login(client)
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/admin/")
    assert "Dashboard" in client.get("/admin/").get_data(as_text=True)


def test_wrong_password_rejected_with_generic_message(client, admin):
    resp = login(client, password="wrong-password-123")
    assert resp.status_code == 200 and "Email or password is incorrect." in resp.get_data(as_text=True)
    assert client.get("/admin/").status_code == 302


def test_unknown_email_gets_same_message(client, admin):
    resp = login(client, email="nobody@example.com")
    assert "Email or password is incorrect." in resp.get_data(as_text=True)


def test_inactive_user_cannot_log_in(client, app, admin):
    with app.app_context():
        user = db.session.scalar(db.select(User))
        user.active = False
        db.session.commit()
    assert "incorrect" in login(client).get_data(as_text=True)


def test_passwords_are_hashed(app, admin):
    with app.app_context():
        user = db.session.scalar(db.select(User))
        assert user.password_hash != PASSWORD and PASSWORD not in user.password_hash
        assert user.password_hash.startswith(("scrypt:", "pbkdf2:"))
        assert user.check_password(PASSWORD) and not user.check_password("other")


def test_logout_requires_post_and_csrf(auth):
    assert auth.get("/admin/logout").status_code == 405
    assert auth.post("/admin/logout", data={}).status_code == 400
    assert auth.get("/admin/").status_code == 200  # still signed in


def test_logout_ends_session(auth):
    resp = post(auth, "/admin/logout", token_url="/admin/")
    assert resp.status_code == 302
    assert auth.get("/admin/").status_code == 302


def test_login_requires_csrf(client, admin):
    resp = client.post("/admin/login", data={"email": ADMIN_EMAIL, "password": PASSWORD})
    assert resp.status_code == 400


@pytest.mark.parametrize("target", ["https://evil.example/", "//evil.example", "/\\evil.example", "/other", "javascript:alert(1)"])
def test_open_redirect_blocked(client, admin, target):
    resp = client.post(f"/admin/login?next={target}", data={
        "csrf_token": token(client, "/admin/login"), "email": ADMIN_EMAIL, "password": PASSWORD})
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/admin/")


def test_safe_next_is_honoured(client, admin):
    resp = client.post("/admin/login?next=/admin/settings", data={
        "csrf_token": token(client, "/admin/login"), "email": ADMIN_EMAIL, "password": PASSWORD})
    assert resp.headers["Location"].endswith("/admin/settings")


def test_session_cookie_flags(client, admin):
    resp = client.post("/admin/login", data={"csrf_token": token(client, "/admin/login"),
                                             "email": ADMIN_EMAIL, "password": PASSWORD})
    cookie = [h for h in resp.headers.getlist("Set-Cookie") if h.startswith("nova_session")][0]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_login_rate_limited(tmp_path):
    from app import create_app
    from app.extensions import limiter
    app = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'rl.db').as_posix()}",
                                 "UPLOAD_DIR": str(tmp_path / "u"), "RATELIMIT_ENABLED": True})
    with app.app_context():
        db.create_all()
    client = app.test_client()
    codes = [client.post("/admin/login", data={"csrf_token": token(client, "/admin/login"),
                                               "email": "a@example.com", "password": "x" * 12}).status_code
             for _ in range(12)]
    limiter.reset()
    assert 429 in codes
    with app.app_context():
        db.drop_all(); db.engine.dispose()


def test_change_password(auth, app):
    resp = post(auth, "/admin/account", {"current": PASSWORD, "new": "a-brand-new-passphrase", "confirm": "a-brand-new-passphrase"})
    assert resp.status_code == 302
    with app.app_context():
        assert db.session.scalar(db.select(User)).check_password("a-brand-new-passphrase")


def test_change_password_rejects_weak_or_wrong(auth, app):
    assert post(auth, "/admin/account", {"current": PASSWORD, "new": "short", "confirm": "short"}).status_code == 422
    assert post(auth, "/admin/account", {"current": "wrong", "new": "a-brand-new-passphrase", "confirm": "a-brand-new-passphrase"}).status_code == 422
    with app.app_context():
        assert db.session.scalar(db.select(User)).check_password(PASSWORD)


def test_create_admin_cli_validates_and_hashes(app):
    runner = app.test_cli_runner()
    bad = runner.invoke(args=["create-admin", "--email", "boss@example.com", "--password", "short"])
    assert bad.exit_code != 0
    ok = runner.invoke(args=["create-admin", "--email", "Boss@Example.com", "--password", "a-long-secure-passphrase"])
    assert ok.exit_code == 0, ok.output
    with app.app_context():
        user = db.session.scalar(db.select(User).filter_by(email="boss@example.com"))
        assert user and user.check_password("a-long-secure-passphrase")
    dup = runner.invoke(args=["create-admin", "--email", "boss@example.com", "--password", "a-long-secure-passphrase"])
    assert dup.exit_code != 0
