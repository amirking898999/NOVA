import io
import os

from app.extensions import db
from app.models import FAQItem, Lead, Project, Service, Testimonial

from .conftest import contact_data, png_bytes, post, token


def service_form(**over):
    data = {"title": "Brand Strategy", "slug": "", "summary": "We shape the story.", "deliverables": "Workshop\n\nReport ",
            "cta_label": "Talk strategy", "position": "3", "status": "published"}
    data.update(over)
    return data


# ---------------------------------------------------------------- services

def test_service_create_edit_delete_cycle(auth, app):
    resp = post(auth, "/admin/services/new", service_form())
    assert resp.status_code == 302
    with app.app_context():
        svc = db.session.scalar(db.select(Service).filter_by(slug="brand-strategy"))
        assert svc and svc.deliverables == "Workshop\nReport" and svc.deliverable_list == ["Workshop", "Report"]
        sid = svc.id
    assert "Brand Strategy" in auth.get("/").get_data(as_text=True)

    resp = post(auth, f"/admin/services/{sid}/edit", service_form(title="Brand Strategy Pro", summary="Updated."))
    assert resp.status_code == 302
    html = auth.get("/").get_data(as_text=True)
    assert "Brand Strategy Pro" in html and "Updated." in html

    resp = post(auth, f"/admin/services/{sid}/delete", token_url="/admin/services/")
    assert resp.status_code == 302
    with app.app_context():
        assert db.session.get(Service, sid) is None
    assert "Brand Strategy Pro" not in auth.get("/").get_data(as_text=True)


def test_draft_service_hidden_then_published_via_toggle(auth, app):
    post(auth, "/admin/services/new", service_form(status="draft", title="Hidden Thing"))
    assert "Hidden Thing" not in auth.get("/").get_data(as_text=True)
    with app.app_context():
        sid = db.session.scalar(db.select(Service)).id
    post(auth, f"/admin/services/{sid}/toggle", token_url="/admin/services/")
    assert "Hidden Thing" in auth.get("/").get_data(as_text=True)
    post(auth, f"/admin/services/{sid}/toggle", token_url="/admin/services/")
    assert "Hidden Thing" not in auth.get("/").get_data(as_text=True)


def test_service_validation_errors(auth, app):
    resp = post(auth, "/admin/services/new", service_form(title="", summary=""))
    assert resp.status_code == 422 and "This field is required." in resp.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Service.id))) == 0


def test_duplicate_titles_get_unique_slugs(auth, app):
    for _ in range(3):
        post(auth, "/admin/services/new", service_form(title="Same Title"))
    with app.app_context():
        slugs = sorted(s.slug for s in db.session.scalars(db.select(Service)))
    assert slugs == ["same-title", "same-title-2", "same-title-3"]


def test_service_appears_in_contact_project_types(auth):
    post(auth, "/admin/services/new", service_form(title="Quirky Offer"))
    assert "Quirky Offer" in auth.get("/contact").get_data(as_text=True)


def test_missing_csrf_on_delete_rejected(auth, app, seeded):
    resp = auth.post("/admin/services/1/delete", data={})
    assert resp.status_code == 400
    with app.app_context():
        assert db.session.get(Service, 1) is not None


def test_search_filter_and_pagination(auth, app):
    with app.app_context():
        for i in range(20):
            db.session.add(Service(title=f"Service {i:02d}", slug=f"s{i}", summary="s", position=i,
                                   status="published" if i % 2 else "draft"))
        db.session.commit()
    page1 = auth.get("/admin/services/").get_data(as_text=True)
    assert "Page 1 of 2" in page1 and "Service 00" in page1 and "Service 19" not in page1
    page2 = auth.get("/admin/services/?page=2").get_data(as_text=True)
    assert "Service 19" in page2
    only_draft = auth.get("/admin/services/?status=draft").get_data(as_text=True)
    assert "Service 00" in only_draft and "Service 01<" not in only_draft
    assert "Service 07" in auth.get("/admin/services/?q=Service 07").get_data(as_text=True)
    assert "Nothing matches" in auth.get("/admin/services/?q=zzzz").get_data(as_text=True)
    assert "Nothing matches" in auth.get("/admin/services/?q=%25").get_data(as_text=True)  # wildcard is escaped


def test_empty_state_in_admin(auth):
    assert "No services yet" in auth.get("/admin/services/").get_data(as_text=True)
    assert "No enquiries yet" in auth.get("/admin/leads/").get_data(as_text=True)


# ---------------------------------------------------------------- projects

def project_form(**over):
    data = {"title": "Test Project", "slug": "", "category": "Business website", "description": "A concept.",
            "cover_alt": "", "project_url": "", "technologies": "Flask,  Three.js ,, CSS", "is_concept": "y",
            "position": "0", "status": "published"}
    data.update(over)
    return data


def test_project_crud_with_image_upload(auth, app):
    data = project_form(cover=(png_bytes(), "cover.png"), cover_alt="A red rectangle")
    resp = post(auth, "/admin/projects/new", data, content_type="multipart/form-data")
    assert resp.status_code == 302
    with app.app_context():
        p = db.session.scalar(db.select(Project))
        assert p.technologies == "Flask, Three.js, CSS" and p.is_concept is True
        name = p.cover_image
        pid = p.id
    assert name.endswith(".webp")
    upload_dir = app.config["UPLOAD_DIR"]
    assert os.path.exists(os.path.join(upload_dir, name)) and os.path.exists(os.path.join(upload_dir, name[:-5] + "-800.webp"))
    served = auth.get(f"/media/{name}")
    assert served.status_code == 200 and served.mimetype == "image/webp" and "immutable" in served.headers["Cache-Control"]
    html = auth.get("/").get_data(as_text=True)
    assert f"/media/{name}" in html and 'alt="A red rectangle"' in html and 'loading="lazy"' in html

    post(auth, f"/admin/projects/{pid}/delete", token_url="/admin/projects/")
    assert not os.path.exists(os.path.join(upload_dir, name))


def test_replacing_and_removing_cover_cleans_up_files(auth, app):
    post(auth, "/admin/projects/new", project_form(cover=(png_bytes(), "a.png")), content_type="multipart/form-data")
    with app.app_context():
        pid, first = db.session.scalar(db.select(Project)).id, db.session.scalar(db.select(Project)).cover_image
    post(auth, f"/admin/projects/{pid}/edit", project_form(cover=(png_bytes(color="blue"), "b.png")),
         content_type="multipart/form-data")
    with app.app_context():
        second = db.session.get(Project, pid).cover_image
    assert second != first and not os.path.exists(os.path.join(app.config["UPLOAD_DIR"], first))
    post(auth, f"/admin/projects/{pid}/edit", project_form(remove_cover="y"), content_type="multipart/form-data")
    with app.app_context():
        assert db.session.get(Project, pid).cover_image is None
    assert not os.path.exists(os.path.join(app.config["UPLOAD_DIR"], second))


def test_upload_rejects_non_images_and_bad_types(auth, app):
    fake = post(auth, "/admin/projects/new", project_form(cover=(io.BytesIO(b"<script>alert(1)</script>"), "evil.png")),
                content_type="multipart/form-data")
    assert fake.status_code == 422 and "not a valid image" in fake.get_data(as_text=True)
    svg = post(auth, "/admin/projects/new", project_form(cover=(io.BytesIO(b"<svg xmlns='http://www.w3.org/2000/svg'/>"), "x.svg")),
               content_type="multipart/form-data")
    assert svg.status_code == 422
    exe = post(auth, "/admin/projects/new", project_form(cover=(png_bytes(), "shell.php")), content_type="multipart/form-data")
    assert exe.status_code == 422
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Project.id))) == 0
    assert not [f for f in os.listdir(app.config["UPLOAD_DIR"])]


def test_uploaded_image_is_reencoded_and_resized(auth, app):
    post(auth, "/admin/projects/new", project_form(cover=(png_bytes(size=(3000, 2000)), "big.png")),
         content_type="multipart/form-data")
    from PIL import Image
    with app.app_context():
        name = db.session.scalar(db.select(Project)).cover_image
    full = Image.open(os.path.join(app.config["UPLOAD_DIR"], name))
    small = Image.open(os.path.join(app.config["UPLOAD_DIR"], name[:-5] + "-800.webp"))
    assert full.format == "WEBP" and max(full.size) == 1600 and max(small.size) == 800


def test_oversized_request_rejected(auth, app):
    app.config["MAX_CONTENT_LENGTH"] = 2000
    resp = post(auth, "/admin/projects/new", project_form(cover=(png_bytes(size=(1500, 1500), color="white"), "x.png")),
                content_type="multipart/form-data")
    assert resp.status_code in (413, 400)


def test_project_url_scheme_validated(auth, app):
    bad = post(auth, "/admin/projects/new", project_form(project_url="javascript:alert(1)"))
    assert bad.status_code == 422
    good = post(auth, "/admin/projects/new", project_form(project_url="https://example.com/x"))
    assert good.status_code == 302
    html = auth.get("/work/test-project").get_data(as_text=True)
    assert 'href="https://example.com/x"' in html and 'rel="noopener noreferrer"' in html


def test_media_route_rejects_unexpected_names(client):
    for name in ["../../etc/passwd", "shell.php", "abc.webp", "..%2f..%2fapp.py"]:
        assert client.get(f"/media/{name}").status_code == 404


# ------------------------------------------------------------- faq / testimonials

def test_faq_and_testimonial_crud(auth, app):
    assert post(auth, "/admin/faqs/new", {"question": "Why?", "answer": "Because.", "position": "0", "status": "published"}).status_code == 302
    assert post(auth, "/admin/testimonials/new", {"quote": "Lovely.", "author_name": "Pat", "author_role": "CEO",
                                                  "company": "Acme", "position": "0", "status": "published"}).status_code == 302
    html = auth.get("/").get_data(as_text=True)
    assert "Why?" in html and "Lovely." in html and "Pat" in html
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(FAQItem.id))) == 1
        assert db.session.scalar(db.select(db.func.count(Testimonial.id))) == 1


# ------------------------------------------------------------------- leads

def make_lead(app, **over):
    with app.app_context():
        lead = Lead(name="Grace", email="grace@example.org", company="Navy", project_type="Web app", budget="",
                    message="Need a compiler dashboard please.", consent=True)
        for k, v in over.items():
            setattr(lead, k, v)
        db.session.add(lead)
        db.session.commit()
        return lead.id


def test_lead_lifecycle(auth, app):
    lid = make_lead(app)
    assert "1 new" in auth.get("/admin/").get_data(as_text=True)
    detail = auth.get(f"/admin/leads/{lid}").get_data(as_text=True)
    assert "Grace" in detail and "Need a compiler dashboard" in detail
    with app.app_context():
        assert db.session.get(Lead, lid).status == "read"
    assert post(auth, f"/admin/leads/{lid}/status", {"status": "archived"}, token_url=f"/admin/leads/{lid}").status_code == 302
    with app.app_context():
        assert db.session.get(Lead, lid).status == "archived"
    assert "Grace" in auth.get("/admin/leads/?status=archived").get_data(as_text=True)
    assert "Grace" not in auth.get("/admin/leads/?status=new").get_data(as_text=True)
    assert "Grace" in auth.get("/admin/leads/?q=navy").get_data(as_text=True)
    assert post(auth, f"/admin/leads/{lid}/delete", token_url=f"/admin/leads/{lid}").status_code == 302
    with app.app_context():
        assert db.session.get(Lead, lid) is None


def test_public_form_to_admin_end_to_end(client, auth, app):
    public = app.test_client()
    assert public.post("/contact", data=contact_data(public, name="End To End")).status_code == 302
    assert "End To End" in auth.get("/admin/leads/").get_data(as_text=True)


def test_invalid_lead_status_rejected(auth, app):
    lid = make_lead(app)
    resp = post(auth, f"/admin/leads/{lid}/status", {"status": "hacked"}, token_url=f"/admin/leads/{lid}")
    with app.app_context():
        assert db.session.get(Lead, lid).status == "read" or db.session.get(Lead, lid).status == "new"
    assert resp.status_code == 302


def test_csv_export_blocks_formula_injection(auth, app):
    make_lead(app, name="=HYPERLINK(\"http://evil\")", message="+cmd|' /C calc'!A0")
    resp = auth.get("/admin/leads/export.csv")
    body = resp.get_data(as_text=True)
    assert resp.mimetype == "text/csv" and "attachment" in resp.headers["Content-Disposition"]
    assert "'=HYPERLINK" in body.replace('""', '"') and "'+cmd" in body
    assert "\n=HYPERLINK" not in body and ",=HYPERLINK" not in body


def test_purge_leads_command(app):
    from datetime import timedelta
    from app.models import utcnow
    old = make_lead(app)
    fresh = make_lead(app, name="Fresh")
    with app.app_context():
        db.session.get(Lead, old).created_at = utcnow() - timedelta(days=400)
        db.session.commit()
    runner = app.test_cli_runner()
    assert "Would delete 1" in runner.invoke(args=["purge-leads", "--days", "365", "--dry-run"]).output
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Lead.id))) == 2
    assert "Deleted 1" in runner.invoke(args=["purge-leads", "--days", "365"]).output
    with app.app_context():
        assert [l.id for l in db.session.scalars(db.select(Lead))] == [fresh]


# ---------------------------------------------------------------- settings

def test_settings_persist_and_show_publicly(auth, app):
    form = auth.get("/admin/settings").get_data(as_text=True)
    assert "Hero headline" in form and "Homepage description" in form
    from app.services import settings as s
    data = {f.key: f.default for f in s.SCHEMA if f.kind != "bool"}
    data.update({"business_name": "Acme Studio", "hero_headline": "We make things\nthat last.", "contact_email": "team@acme-studio.com",
                 "site_url": "https://acme-studio.com/", "seo_description": "Acme builds durable things for demanding clients.",
                 "social_linkedin": "https://linkedin.com/company/acme", "accent_color": "#7C5CFF", "cta_primary": "Get in touch"})
    resp = post(auth, "/admin/settings", data)
    assert resp.status_code == 302
    public = app.test_client().get("/").get_data(as_text=True)
    assert "Acme Studio" in public and "We make things" in public and "team@acme-studio.com" in public
    assert "Get in touch" in public and "--accent:#7C5CFF" in public and "linkedin.com/company/acme" in public
    assert 'href="https://acme-studio.com/"' in public  # trailing slash normalised
    assert "Business websites" not in public


def test_settings_validation(auth, app):
    from app.services import settings as s
    base = {f.key: f.default for f in s.SCHEMA if f.kind != "bool"}
    for key, bad in [("accent_color", "red"), ("social_github", "javascript:alert(1)"), ("contact_email", "nope"),
                     ("analytics_domain", "https://x.com"), ("seo_description", "x" * 161), ("business_name", "")]:
        resp = post(auth, "/admin/settings", {**base, key: bad})
        assert resp.status_code == 422, key
    assert 'value="red"' not in app.test_client().get("/").get_data(as_text=True)


def test_dashboard_checklist_reflects_state(auth, seeded):
    html = auth.get("/admin/").get_data(as_text=True)
    assert "Launch checklist" in html and "Replace the sample content" in html
