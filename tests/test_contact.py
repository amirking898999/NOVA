from app.extensions import db
from app.models import Lead

from .conftest import contact_data, token


def leads(app):
    with app.app_context():
        return db.session.scalars(db.select(Lead)).all()


def test_contact_page_renders_form_with_labels(client, seeded):
    html = client.get("/contact").get_data(as_text=True)
    for label in ["Your name", "Email", "Company or business name", "Project type", "Budget range", "Tell us about"]:
        assert label in html
    assert 'name="csrf_token"' in html and 'name="website"' in html


def test_valid_submission_stores_lead(client, app, seeded):
    resp = client.post("/contact", data=contact_data(client, budget="Under €5,000", project_type="E-commerce Experiences"))
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/contact/thanks")
    (lead,) = leads(app)
    assert lead.name == "Ada Lovelace" and lead.email == "ada@example.org"
    assert lead.project_type == "E-commerce Experiences" and lead.budget == "Under €5,000"
    assert lead.consent is True and lead.status == "new"


def test_json_submission_flow(client, app):
    resp = client.post("/contact", data=contact_data(client), headers={"X-Requested-With": "fetch"})
    assert resp.status_code == 200 and resp.get_json()["ok"] is True
    assert len(leads(app)) == 1


def test_validation_errors_nothing_stored(client, app):
    bad = contact_data(client, email="not-an-email", message="short", name="", consent="")
    resp = client.post("/contact", data=bad)
    html = resp.get_data(as_text=True)
    assert resp.status_code == 422
    assert "Enter a valid email address." in html and "at least 20 characters" in html
    assert "Enter your name." in html and "Please agree so we can reply to you." in html
    assert leads(app) == []


def test_validation_errors_as_json(client):
    resp = client.post("/contact", data=contact_data(client, email="nope"), headers={"X-Requested-With": "fetch"})
    body = resp.get_json()
    assert resp.status_code == 422 and body["ok"] is False and "email" in body["errors"]
    assert "ts" not in body["errors"] and "website" not in body["errors"]


def test_invalid_project_type_rejected(client, app):
    resp = client.post("/contact", data=contact_data(client, project_type="Hack the planet"))
    assert resp.status_code == 422 and leads(app) == []


def test_budget_is_optional(client, app):
    assert client.post("/contact", data=contact_data(client, budget="")).status_code == 302
    assert leads(app)[0].budget == ""


def test_missing_csrf_token_rejected(client, app):
    data = contact_data(client)
    del data["csrf_token"]
    resp = client.post("/contact", data=data)
    assert resp.status_code == 400 and leads(app) == []


def test_honeypot_silently_drops_bot_submissions(client, app):
    resp = client.post("/contact", data=contact_data(client, website="http://spam.example"))
    assert resp.status_code == 302  # looks successful to the bot
    assert leads(app) == []


def test_submissions_faster_than_threshold_rejected(client, app):
    app.config["MIN_FORM_SECONDS"] = 60
    resp = client.post("/contact", data=contact_data(client))
    assert resp.status_code == 422 and "very quick" in resp.get_data(as_text=True)
    assert leads(app) == []


def test_tampered_timestamp_rejected(client, app):
    resp = client.post("/contact", data=contact_data(client, ts="forged"))
    assert resp.status_code == 422 and leads(app) == []


def test_over_long_message_rejected(client, app):
    resp = client.post("/contact", data=contact_data(client, message="x" * 4001))
    assert resp.status_code == 422 and leads(app) == []


def test_html_in_message_is_stored_raw_but_escaped_in_admin(client, app, admin):
    payload = "<script>alert(1)</script> please build us a very nice website"
    client.post("/contact", data=contact_data(client, message=payload))
    assert leads(app)[0].message == payload
    from .conftest import login
    login(client)
    lead_id = leads(app)[0].id
    html = client.get(f"/admin/leads/{lead_id}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_control_characters_stripped(client, app):
    client.post("/contact", data=contact_data(client, name="Ada\x00 L\x07ovelace"))
    assert leads(app)[0].name == "Ada Lovelace"


def test_rate_limit_blocks_repeated_submissions(tmp_path):
    from app import create_app
    from app.extensions import limiter
    app = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'rl.db').as_posix()}",
                                 "UPLOAD_DIR": str(tmp_path / "u"), "RATELIMIT_ENABLED": True})
    with app.app_context():
        db.create_all()
    client = app.test_client()
    statuses = [client.post("/contact", data={"csrf_token": token(client, "/contact")}).status_code for _ in range(7)]
    limiter.reset()
    assert 429 in statuses and statuses[0] != 429
    with app.app_context():
        db.drop_all(); db.engine.dispose()


def test_lead_notification_noop_without_smtp(client, app):
    assert not app.config["MAIL_SERVER"]
    assert client.post("/contact", data=contact_data(client)).status_code == 302
