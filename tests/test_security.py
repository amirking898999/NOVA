import re

import pytest

from app import create_app
from app.extensions import db
from app.models import Project

from .conftest import login, post


def test_security_headers_on_public_pages(client):
    h = client.get("/").headers
    csp = h["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
    assert "unsafe-inline" not in csp and "unsafe-eval" not in csp
    assert h["X-Content-Type-Options"] == "nosniff" and h["X-Frame-Options"] == "DENY"
    assert h["Referrer-Policy"] and "camera=()" in h["Permissions-Policy"]


def test_inline_scripts_and_styles_carry_the_csp_nonce(client, seeded):
    resp = client.get("/")
    nonce = re.search(r"script-src 'self' 'nonce-([^']+)'", resp.headers["Content-Security-Policy"]).group(1)
    html = resp.get_data(as_text=True)
    for tag in re.findall(r"<(?:script|style)(?![^>]*\bsrc=)[^>]*>", html):
        assert f'nonce="{nonce}"' in tag, tag
    assert not re.search(r'\sstyle="', html) and not re.search(r"\son(click|load|error)=", html)


def test_nonce_changes_per_request(client):
    pattern = r"nonce-([^']+)'"
    a = re.search(pattern, client.get("/").headers["Content-Security-Policy"]).group(1)
    b = re.search(pattern, client.get("/").headers["Content-Security-Policy"]).group(1)
    assert a != b


def test_admin_pages_not_cached_and_noindex(auth):
    resp = auth.get("/admin/")
    assert resp.headers["Cache-Control"] == "no-store"
    assert "noindex" in resp.get_data(as_text=True)


def test_stored_xss_is_escaped_on_public_site(client, app):
    with app.app_context():
        db.session.add(Project(title="<img src=x onerror=alert(1)>", slug="xss", category="<b>cat</b>",
                               description="<script>alert(2)</script>", technologies="<i>t</i>", status="published"))
        db.session.commit()
    for url in ("/", "/work/xss"):
        html = client.get(url).get_data(as_text=True)
        assert "<img src=x" not in html and "<script>alert(2)" not in html and "<b>cat</b>" not in html


def test_settings_cannot_inject_markup(auth, app):
    from app.services import settings as s
    data = {f.key: f.default for f in s.SCHEMA if f.kind != "bool"}
    data["business_name"] = "<script>alert(1)</script>"
    post(auth, "/admin/settings", data)
    for url in ("/", "/privacy", "/admin/"):
        assert "<script>alert(1)</script>" not in auth.get(url).get_data(as_text=True)


def test_json_ld_cannot_break_out_of_script(client, app):
    from app.services.settings import save_settings
    with app.app_context():
        save_settings({"business_name": "</script><script>alert(1)</script>"})
    html = client.get("/").get_data(as_text=True)
    assert "</script><script>alert(1)" not in html


def test_sql_injection_strings_are_harmless(auth, seeded):
    for payload in ["' OR 1=1 --", "%'; DROP TABLE services; --", "\" OR \"\"=\""]:
        assert auth.get("/admin/services/", query_string={"q": payload}).status_code == 200
        assert auth.get("/admin/leads/", query_string={"q": payload}).status_code == 200
    assert "Business Website Development" in auth.get("/").get_data(as_text=True)


def test_production_requires_secret_key(monkeypatch, tmp_path):
    from app.config import ProductionConfig
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'p.db').as_posix()}",
                                  "UPLOAD_DIR": str(tmp_path / "u")})


def test_production_cookie_and_hsts_settings(monkeypatch, tmp_path):
    from app.config import ProductionConfig
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "x" * 40)
    app = create_app("production", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'p.db').as_posix()}",
                                    "UPLOAD_DIR": str(tmp_path / "u"), "RATELIMIT_ENABLED": False})
    assert app.config["SESSION_COOKIE_SECURE"] is True and app.config["SESSION_COOKIE_HTTPONLY"] is True
    with app.app_context():
        db.create_all()
    resp = app.test_client().get("/", base_url="https://example.com")
    assert "max-age=31536000" in resp.headers["Strict-Transport-Security"]


def test_production_errors_do_not_leak_details(client, app, monkeypatch):
    app.config["PROPAGATE_EXCEPTIONS"] = False
    import app.blueprints.public as public

    def boom(*a, **k):
        raise RuntimeError("secret database password is hunter2")
    monkeypatch.setattr(public, "render_template", boom)
    resp = client.get("/privacy")
    assert resp.status_code == 500
    assert "hunter2" not in resp.get_data(as_text=True) and "Traceback" not in resp.get_data(as_text=True)


def test_logs_do_not_contain_private_form_content(client, app, caplog):
    import logging
    from .conftest import contact_data
    with caplog.at_level(logging.DEBUG):
        client.post("/contact", data=contact_data(client, message="TOP-SECRET-PROJECT-DETAILS " * 2))
    assert "TOP-SECRET" not in caplog.text and "ada@example.org" not in caplog.text


def test_cors_and_method_restrictions(client):
    assert client.post("/", data={}).status_code == 405
    assert "Access-Control-Allow-Origin" not in client.get("/").headers


def test_unauthenticated_user_cannot_reach_uploads_admin(client):
    resp = client.post("/admin/projects/new", data={"title": "x"})
    assert resp.status_code in (302, 400)
    assert resp.status_code != 200


def test_env_example_contains_placeholders_only():
    import pathlib
    text = (pathlib.Path(__file__).resolve().parent.parent / ".env.example").read_text()
    assert "SECRET_KEY=" in text
    assert re.search(r"^SECRET_KEY=replace-with", text, re.M), "SECRET_KEY must be an obvious placeholder"
    assert not re.search(r"PASSWORD=\S+", text.replace("MAIL_PASSWORD=", "").replace("NOVA_ADMIN_PASSWORD=", ""))
