import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime

from flask import (Blueprint, Response, abort, current_app, flash, redirect, render_template, request, url_for)
from flask_login import current_user, login_required

from ..extensions import db
from ..forms import (ChangePasswordForm, ConfirmForm, FAQForm, LeadStatusForm, ProjectForm, ServiceForm,
                     TestimonialForm, make_settings_form)
from ..models import FAQItem, Lead, Project, Service, Testimonial
from ..services import settings as settings_service
from ..services.uploads import UploadError, delete_image, save_image

bp = Blueprint("admin", __name__, url_prefix="/admin")
PER_PAGE = 15


@bp.before_request
@login_required
def require_login():
    """Every admin route sits behind this single guard."""


@bp.context_processor
def admin_context():
    new_leads = db.session.scalar(db.select(db.func.count(Lead.id)).where(Lead.status == "new")) or 0
    return {"new_leads": new_leads, "confirm_form": ConfirmForm(formdata=None)}  # never parse the request body here


@dataclass
class Resource:
    key: str
    model: type
    form: type
    singular: str
    plural: str
    title_attr: str
    search: tuple
    extra_column: tuple = None  # (label, attribute)
    hint: str = ""


RESOURCES = {r.key: r for r in [
    Resource("services", Service, ServiceForm, "service", "Services", "title", ("title", "summary"),
             hint="Services appear on the homepage in the order shown here."),
    Resource("projects", Project, ProjectForm, "project", "Projects", "title", ("title", "description", "category"),
             ("Category", "category"), "Label fictional work as a concept project so visitors are never misled."),
    Resource("faqs", FAQItem, FAQForm, "question", "FAQ", "question", ("question", "answer")),
    Resource("testimonials", Testimonial, TestimonialForm, "testimonial", "Testimonials", "author_name",
             ("quote", "author_name", "company"),
             hint="The testimonials section stays hidden until you publish a real one."),
]}
RES_CONVERTER = "<any(services,projects,faqs,testimonials):res>"


def slugify(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:100].strip("-")
    return text or "item"


def unique_slug(model, text, exclude_id=None):
    base = slugify(text)
    candidate, n = base, 2
    while True:
        query = db.select(model.id).where(model.slug == candidate)
        if exclude_id:
            query = query.where(model.id != exclude_id)
        if not db.session.scalar(query):
            return candidate
        candidate, n = f"{base}-{n}", n + 1


def _upload_dir():
    return current_app.config["UPLOAD_DIR"]


# -------------------------------------------------------------- dashboard

@bp.get("/")
def dashboard():
    site = settings_service.get_settings()
    count = lambda q: db.session.scalar(q) or 0  # noqa: E731
    stats = {
        "leads_new": count(db.select(db.func.count(Lead.id)).where(Lead.status == "new")),
        "leads_total": count(db.select(db.func.count(Lead.id))),
        "services": count(db.select(db.func.count(Service.id)).where(Service.status == "published")),
        "services_draft": count(db.select(db.func.count(Service.id)).where(Service.status == "draft")),
        "projects": count(db.select(db.func.count(Project.id)).where(Project.status == "published")),
        "projects_draft": count(db.select(db.func.count(Project.id)).where(Project.status == "draft")),
    }
    settings_url, services_url = url_for("admin.settings"), url_for("admin.resource_list", res="services")
    projects_url = url_for("admin.resource_list", res="projects")
    checklist = [
        (bool(site.get("contact_email")), "Add a public contact email", settings_url),
        (bool(site.get("site_url")), "Set the public site URL for canonical links and the sitemap", settings_url),
        (len(site.get("seo_description") or "") >= 50, "Write a homepage description for search results", settings_url),
        (stats["services"] > 0, "Publish at least one service", services_url),
        (stats["projects"] > 0, "Publish at least one project", projects_url),
        (not site.flag("demo_mode"), "Replace the sample content, then turn off the demonstration notice", settings_url),
    ]
    recent = db.session.scalars(db.select(Lead).order_by(Lead.created_at.desc()).limit(5)).all()
    return render_template("admin/dashboard.html", stats=stats, checklist=checklist, recent=recent)


# ------------------------------------------------------- generic resources

def _resource(res):
    return RESOURCES.get(res) or abort(404)


@bp.get(f"/{RES_CONVERTER}/", endpoint="resource_list")
def resource_list(res):
    r = _resource(res)
    q = (request.args.get("q") or "").strip()[:100]
    status = request.args.get("status", "")
    query = db.select(r.model).order_by(r.model.position, r.model.id)
    if q:
        query = query.where(db.or_(*[getattr(r.model, c).icontains(q, autoescape=True) for c in r.search]))
    if status in ("draft", "published"):
        query = query.where(r.model.status == status)
    page = db.paginate(query, page=request.args.get("page", 1, type=int), per_page=PER_PAGE, error_out=False)
    return render_template("admin/list.html", r=r, page=page, q=q, status=status)


@bp.route(f"/{RES_CONVERTER}/new", methods=["GET", "POST"], endpoint="resource_new")
def resource_new(res):
    return _edit(_resource(res), None)


@bp.route(f"/{RES_CONVERTER}/<int:item_id>/edit", methods=["GET", "POST"], endpoint="resource_edit")
def resource_edit(res, item_id):
    r = _resource(res)
    return _edit(r, db.get_or_404(r.model, item_id))


def _edit(r, obj):
    form = r.form(obj=obj)
    if form.validate_on_submit():
        is_new = obj is None
        obj = obj or r.model()
        new_image = None
        try:
            if r.key == "projects":
                file = form.cover.data
                if file and getattr(file, "filename", ""):
                    new_image = save_image(file, _upload_dir())
        except UploadError as exc:
            form.cover.errors = list(form.cover.errors) + [str(exc)]
            return render_template("admin/form.html", r=r, form=form, obj=obj if not is_new else None), 422

        columns = {c.name for c in r.model.__table__.columns} - {"id", "created_at", "updated_at"}
        for field in form:
            if field.name in columns and field.name not in ("slug", "cover_image"):
                setattr(obj, field.name, field.data)
        if hasattr(r.model, "slug"):
            obj.slug = unique_slug(r.model, form.slug.data or form.title.data, obj.id)
        if r.key == "projects":
            old = obj.cover_image
            if new_image:
                obj.cover_image = new_image
                delete_image(_upload_dir(), old)
            elif form.remove_cover.data:
                obj.cover_image = None
                delete_image(_upload_dir(), old)
            if obj.cover_image and not obj.cover_alt:
                obj.cover_alt = f"{obj.title} cover image"
        try:
            db.session.add(obj)
            db.session.commit()
        except Exception:
            db.session.rollback()
            delete_image(_upload_dir(), new_image)
            raise
        flash(f"{r.singular.capitalize()} {'created' if is_new else 'saved'}.", "success")
        return redirect(url_for("admin.resource_list", res=r.key))
    return render_template("admin/form.html", r=r, form=form, obj=obj), (422 if form.errors else 200)


@bp.post(f"/{RES_CONVERTER}/<int:item_id>/delete", endpoint="resource_delete")
def resource_delete(res, item_id):
    r = _resource(res)
    if not ConfirmForm().validate_on_submit():
        abort(400)
    obj = db.get_or_404(r.model, item_id)
    if r.key == "projects":
        delete_image(_upload_dir(), obj.cover_image)
    db.session.delete(obj)
    db.session.commit()
    flash(f"{r.singular.capitalize()} deleted.", "success")
    return redirect(url_for("admin.resource_list", res=r.key))


@bp.post(f"/{RES_CONVERTER}/<int:item_id>/toggle", endpoint="resource_toggle")
def resource_toggle(res, item_id):
    r = _resource(res)
    if not ConfirmForm().validate_on_submit():
        abort(400)
    obj = db.get_or_404(r.model, item_id)
    obj.status = "draft" if obj.status == "published" else "published"
    db.session.commit()
    flash(f"{r.singular.capitalize()} {'published' if obj.status == 'published' else 'moved to draft'}.", "success")
    return redirect(request.referrer if _same_site(request.referrer) else url_for("admin.resource_list", res=r.key))


def _same_site(url):
    return bool(url) and url.startswith(request.host_url + "admin/")


# ------------------------------------------------------------------ leads

@bp.get("/leads/")
def leads():
    q = (request.args.get("q") or "").strip()[:100]
    status = request.args.get("status", "")
    query = db.select(Lead).order_by(Lead.created_at.desc(), Lead.id.desc())
    if q:
        query = query.where(db.or_(*[getattr(Lead, c).icontains(q, autoescape=True)
                                     for c in ("name", "email", "company", "message")]))
    if status in ("new", "read", "archived"):
        query = query.where(Lead.status == status)
    page = db.paginate(query, page=request.args.get("page", 1, type=int), per_page=PER_PAGE, error_out=False)
    counts = dict(db.session.execute(db.select(Lead.status, db.func.count(Lead.id)).group_by(Lead.status)).all())
    return render_template("admin/leads.html", page=page, q=q, status=status, counts=counts)


@bp.get("/leads/<int:lead_id>")
def lead_detail(lead_id):
    lead = db.get_or_404(Lead, lead_id)
    if lead.status == "new":
        lead.status = "read"
        db.session.commit()
    return render_template("admin/lead.html", lead=lead, form=LeadStatusForm(obj=lead))


@bp.post("/leads/<int:lead_id>/status")
def lead_status(lead_id):
    lead = db.get_or_404(Lead, lead_id)
    form = LeadStatusForm()
    if form.validate_on_submit():
        lead.status = form.status.data
        db.session.commit()
        flash("Lead updated.", "success")
    else:
        flash("That status is not valid.", "error")
    return redirect(url_for("admin.lead_detail", lead_id=lead.id))


@bp.post("/leads/<int:lead_id>/delete")
def lead_delete(lead_id):
    if not ConfirmForm().validate_on_submit():
        abort(400)
    db.session.delete(db.get_or_404(Lead, lead_id))
    db.session.commit()
    flash("Lead deleted.", "success")
    return redirect(url_for("admin.leads"))


def _csv_safe(value):
    """Stops spreadsheet formula injection from stored form input."""
    text = str(value if value is not None else "")
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@bp.get("/leads/export.csv")
def leads_export():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Received (UTC)", "Name", "Email", "Company", "Project type", "Budget", "Status", "Message"])
    for lead in db.session.scalars(db.select(Lead).order_by(Lead.created_at.desc())):
        writer.writerow([lead.created_at.isoformat(sep=" ", timespec="minutes")] + [_csv_safe(v) for v in (
            lead.name, lead.email, lead.company, lead.project_type, lead.budget, lead.status, lead.message)])
    filename = f"leads-{datetime.utcnow():%Y%m%d}.csv"
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


# --------------------------------------------------------------- settings

@bp.route("/settings", methods=["GET", "POST"])
def settings():
    Form = make_settings_form()
    current = settings_service.get_settings()
    if request.method == "GET":
        data = {k: (current.get(k) == "1" if settings_service.BY_KEY[k].kind == "bool" else current.get(k))
                for k in settings_service.BY_KEY}
        data["lead_retention_days"] = int(current.get("lead_retention_days") or 365)
        form = Form(data=data)
    else:
        form = Form()
        if form.validate_on_submit():
            values = {}
            for f in settings_service.SCHEMA:
                raw = form[f.key].data
                values[f.key] = ("1" if raw else "0") if f.kind == "bool" else ("" if raw is None else str(raw))
            if values["site_url"]:
                values["site_url"] = values["site_url"].rstrip("/")
            settings_service.save_settings(values)
            flash("Settings saved.", "success")
            return redirect(url_for("admin.settings"))
    groups = [(g, [f for f in settings_service.SCHEMA if f.group == g]) for g in settings_service.GROUPS]
    return render_template("admin/settings.html", form=form, groups=groups), (422 if form.errors else 200)


@bp.route("/account", methods=["GET", "POST"])
def account():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current.data):
            form.current.errors.append("That is not your current password.")
        else:
            current_user.set_password(form.new.data)
            db.session.commit()
            flash("Password changed.", "success")
            return redirect(url_for("admin.account"))
    return render_template("admin/account.html", form=form), (422 if form.errors else 200)
