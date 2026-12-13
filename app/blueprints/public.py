import logging
import time

from flask import (Blueprint, abort, current_app, jsonify, redirect, render_template, request, send_from_directory,
                   url_for)
from itsdangerous import BadSignature, URLSafeTimedSerializer

from .. import wants_json
from ..extensions import db, limiter
from ..forms import ContactForm
from ..models import FAQItem, Lead, Project, Service, Testimonial
from ..services.notify import notify_new_lead
from ..services.seo import base_url, make_meta, organization_json_ld
from ..services.settings import get_settings
from ..services.uploads import FILENAME_RE

log = logging.getLogger(__name__)
bp = Blueprint("public", __name__)

PROCESS = [
    ("Discovery", "We learn about your business, your customers and what a successful enquiry looks like."),
    ("Strategy", "We agree the structure, the message and the measures of success before anything is designed."),
    ("Design", "We design the look, the content layout and the interaction, and you approve the direction."),
    ("Development", "We build the site and admin panel so you can edit your own content."),
    ("Testing", "We test on real devices, with a keyboard and with assistive technology, and fix what we find."),
    ("Launch and support", "We launch, confirm everything works in production, and stay available afterwards."),
]


def _signer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="nova-contact-form")


def _new_form():
    site = get_settings()
    form = ContactForm()
    types = [s.title for s in db.session.scalars(Service.published())] or ["Website project"]
    types.append("Not sure yet")
    form.set_choices(types, site.lines("budget_ranges"))
    return form


def _stamp(form):
    form.ts.data = _signer().dumps(int(time.time()))


def _form_age(token):
    try:
        return time.time() - _signer().loads(token or "", max_age=7200)
    except BadSignature:
        return None


@bp.get("/")
def home():
    site = get_settings()
    services = db.session.scalars(Service.published()).all()
    projects = db.session.scalars(Project.published()).all()
    form = _new_form()
    wanted = request.args.get("type", "")
    if wanted in [v for v, _ in form.project_type.choices]:
        form.project_type.data = wanted
    _stamp(form)
    return render_template(
        "public/home.html", services=services, projects=projects,
        categories=list(dict.fromkeys(p.category for p in projects)),
        faqs=db.session.scalars(FAQItem.published()).all(),
        testimonials=db.session.scalars(Testimonial.published()).all(),
        process=PROCESS, form=form, json_ld=organization_json_ld(site),
        seo=make_meta(site, path="/"))


@bp.get("/work/<slug>")
def project(slug):
    item = db.session.scalar(db.select(Project).where(Project.slug == slug, Project.status == "published"))
    if not item:
        abort(404)
    site = get_settings()
    image = url_for("public.media", filename=item.cover_image) if item.cover_image else None
    return render_template("public/project.html", project=item, seo=make_meta(
        site, title=item.title, description=item.description[:155], image=image))


@bp.route("/contact", methods=["GET", "POST"])
@limiter.limit("5 per minute; 30 per hour", methods=["POST"])
def contact():
    site = get_settings()
    form = _new_form()
    seo = make_meta(site, title="Start a Project", description="Tell us about your project and we will reply "
                                                              "with the next step.")
    if request.method == "GET":
        wanted = request.args.get("type", "")
        if wanted in [v for v, _ in form.project_type.choices]:
            form.project_type.data = wanted
        _stamp(form)
        return render_template("public/contact.html", form=form, seo=seo)

    def fail(message=None):
        _stamp(form)
        if wants_json():
            errors = {name: errs for name, errs in form.errors.items() if name not in ("ts", "website")}
            return jsonify(ok=False, errors=errors, message=message or "Check the highlighted fields and try again."), 422
        return render_template("public/contact.html", form=form, seo=seo, form_message=message), 422

    def succeed():
        target = url_for("public.thanks")
        if wants_json():
            return jsonify(ok=True, redirect=target)
        return redirect(target)

    if not form.validate_on_submit():
        return fail()
    if form.website.data:  # honeypot filled: act as if it worked, store nothing
        log.info("Contact form honeypot triggered")
        return succeed()
    age = _form_age(form.ts.data)
    if age is None:
        return fail("This form expired. Check your details and send it again.")
    if age < current_app.config["MIN_FORM_SECONDS"]:
        return fail("That was very quick. Check your details and send it again.")

    lead = Lead(name=form.name.data, email=form.email.data, company=form.company.data or "",
                project_type=form.project_type.data, budget=form.budget.data or "",
                message=form.message.data, consent=True)
    db.session.add(lead)
    db.session.commit()
    log.info("New lead stored (id=%s)", lead.id)  # no personal data in logs
    notify_new_lead(current_app._get_current_object(), lead)
    return succeed()


@bp.get("/contact/thanks")
def thanks():
    return render_template("public/thanks.html", seo=make_meta(get_settings(), title="Thank you", noindex=True))


@bp.get("/privacy")
def privacy():
    site = get_settings()
    return render_template("public/privacy.html", seo=make_meta(
        site, title="Privacy", description="How enquiries and personal data are handled."))


@bp.get("/media/<filename>")
def media(filename):
    if not FILENAME_RE.match(filename):
        abort(404)
    resp = send_from_directory(current_app.config["UPLOAD_DIR"], filename, max_age=31536000)
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


@bp.get("/sitemap.xml")
def sitemap():
    site = get_settings()
    root = base_url(site)
    entries = [(root + "/", None), (root + "/contact", None), (root + "/privacy", None)]
    for p in db.session.scalars(Project.published()):
        entries.append((f"{root}/work/{p.slug}", p.updated_at.date().isoformat()))
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, mod in entries:
        xml.append(f"<url><loc>{loc}</loc>" + (f"<lastmod>{mod}</lastmod>" if mod else "") + "</url>")
    xml.append("</urlset>")
    return current_app.response_class("\n".join(xml), mimetype="application/xml")


@bp.get("/robots.txt")
def robots():
    site = get_settings()
    body = f"User-agent: *\nDisallow: /admin/\nDisallow: /contact/thanks\nSitemap: {base_url(site)}/sitemap.xml\n"
    return current_app.response_class(body, mimetype="text/plain")


@bp.get("/healthz")
def healthz():
    db.session.execute(db.text("SELECT 1"))
    return jsonify(status="ok")
