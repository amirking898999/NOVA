import re

from app.extensions import db
from app.models import FAQItem, Project, Service, Testimonial
from app.services.settings import save_settings


def test_home_renders_hero_and_ctas(client, seeded):
    html = client.get("/").get_data(as_text=True)
    assert "Business websites" in html
    assert "Start a Project" in html and "Explore Our Work" in html
    assert 'id="services"' in html and 'id="work"' in html and 'id="process"' in html and 'id="contact"' in html
    assert '<main id="main"' in html and 'class="skip-link"' in html
    assert 'lang="en"' in html


def test_home_works_with_empty_database(client):
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Services will appear here" in html and "Projects will appear here" in html


def test_all_five_services_listed(client, seeded):
    html = client.get("/").get_data(as_text=True)
    for title in ["Business Website Development", "3D Interactive Web Experiences", "E-commerce Experiences",
                  "Web Applications and Admin Dashboards", "Website Optimization and Maintenance"]:
        assert title in html


def test_process_has_six_steps(client):
    html = client.get("/").get_data(as_text=True)
    section = html.split('id="process"')[1].split("</section>")[0]
    assert section.count("<li>") == 6


def test_concept_projects_are_labelled(client, seeded):
    html = client.get("/").get_data(as_text=True)
    assert html.count("Concept project") >= 4
    assert "fictional" in html


def test_draft_items_are_hidden_publicly(client, seeded, app):
    with app.app_context():
        db.session.add(Project(title="Secret Draft", slug="secret-draft", category="Business website",
                               description="hidden", status="draft"))
        db.session.add(Service(title="Draft Service", slug="draft-service", summary="x", status="draft"))
        db.session.commit()
    html = client.get("/").get_data(as_text=True)
    assert "Secret Draft" not in html and "Draft Service" not in html
    assert client.get("/work/secret-draft").status_code == 404
    assert "secret-draft" not in client.get("/sitemap.xml").get_data(as_text=True)


def test_published_project_page_and_sitemap(client, seeded):
    resp = client.get("/work/atelier-nord")
    assert resp.status_code == 200
    assert "Atelier Nord" in resp.get_data(as_text=True)
    assert "/work/atelier-nord" in client.get("/sitemap.xml").get_data(as_text=True)


def test_trust_sections_hidden_when_unconfigured(client, app):
    html = client.get("/").get_data(as_text=True)
    for marker in ('id="about"', 'id="testimonials"', 'id="faq"', "Credentials", "Kind words"):
        assert marker not in html
    assert ">About<" not in html  # nav link hidden too


def test_trust_sections_appear_when_supplied(client, app):
    with app.app_context():
        db.session.add(Testimonial(quote="Great work.", author_name="Real Person", status="published"))
        db.session.add(FAQItem(question="Is it fast?", answer="Yes.", status="published"))
        db.session.commit()
        save_settings({"about_text": "We are a studio.", "credentials": "Certified thing\nOther thing"})
    html = client.get("/").get_data(as_text=True)
    assert "Great work." in html and "Is it fast?" in html and "Certified thing" in html
    assert 'id="about"' in html


def test_filter_buttons_only_for_multiple_categories(client, seeded):
    html = client.get("/").get_data(as_text=True)
    assert "data-filters" in html
    assert 'data-filter="E-commerce"' in html


def test_seo_metadata_present(client, seeded):
    html = client.get("/").get_data(as_text=True)
    assert re.search(r"<title>.+</title>", html)
    assert 'name="description"' in html and 'rel="canonical"' in html and 'property="og:image"' in html
    assert "application/ld+json" in html


def test_structured_data_contains_only_configured_facts(client, app):
    with app.app_context():
        save_settings({"contact_email": "", "social_github": ""})
    html = client.get("/").get_data(as_text=True)
    ld = html.split('application/ld+json')[1].split("</script>")[0]
    assert '"email"' not in ld and "sameAs" not in ld
    with app.app_context():
        save_settings({"contact_email": "hi@example.com", "social_github": "https://github.com/example"})
    ld = client.get("/").get_data(as_text=True).split('application/ld+json')[1].split("</script>")[0]
    assert "hi@example.com" in ld and "github.com/example" in ld


def test_site_url_controls_canonical_and_sitemap(client, app):
    with app.app_context():
        save_settings({"site_url": "https://example.com"})
    assert 'href="https://example.com/"' in client.get("/").get_data(as_text=True)
    assert "https://example.com/contact" in client.get("/sitemap.xml").get_data(as_text=True)
    robots = client.get("/robots.txt").get_data(as_text=True)
    assert "Disallow: /admin/" in robots and "https://example.com/sitemap.xml" in robots


def test_analytics_disabled_until_configured(client, app):
    assert "plausible" not in client.get("/").get_data(as_text=True)
    with app.app_context():
        save_settings({"analytics_domain": "example.com"})
    resp = client.get("/")
    assert "plausible.io/js/script.js" in resp.get_data(as_text=True)
    assert "plausible.io" in resp.headers["Content-Security-Policy"]


def test_demo_notice_follows_setting(client, seeded, app):
    assert "Demonstration content" in client.get("/").get_data(as_text=True)
    with app.app_context():
        save_settings({"demo_mode": "0"})
    assert "Demonstration content" not in client.get("/").get_data(as_text=True)


def test_privacy_and_thanks_pages(client):
    assert "Privacy notice" in client.get("/privacy").get_data(as_text=True)
    thanks = client.get("/contact/thanks").get_data(as_text=True)
    assert "noindex" in thanks


def test_custom_404(client):
    resp = client.get("/does-not-exist")
    assert resp.status_code == 404 and "Page not found" in resp.get_data(as_text=True)


def test_accent_colour_setting_reaches_css_variable(client, app):
    with app.app_context():
        save_settings({"accent_color": "#7C5CFF"})
    assert "--accent:#7C5CFF" in client.get("/").get_data(as_text=True)


def test_static_assets_present(client):
    for path in ["/static/css/site.css", "/static/js/main.js", "/static/js/hero3d.js",
                 "/static/vendor/three/three.module.min.js", "/static/img/og-default.png"]:
        assert client.get(path).status_code == 200, path
    assert client.get("/static/js/main.js").headers["Cache-Control"] == "no-cache"


def test_healthcheck(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}
