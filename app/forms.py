import re
from urllib.parse import urlparse

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (BooleanField, HiddenField, IntegerField, PasswordField, SelectField, StringField,
                     TextAreaField)
from wtforms.validators import (DataRequired, Email, EqualTo, InputRequired, Length, NumberRange, Optional,
                                ValidationError)

from .models import STATUSES
from .services import settings as settings_service

CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")


def clean_text(value):
    return CONTROL_CHARS.sub("", value).strip() if isinstance(value, str) else value


def clean_lines(value):
    if not isinstance(value, str):
        return value
    lines = [CONTROL_CHARS.sub("", ln).strip() for ln in value.replace("\r", "").split("\n")]
    return "\n".join(ln for ln in lines if ln)


def clean_commas(value):
    if not isinstance(value, str):
        return value
    return ", ".join(p.strip() for p in CONTROL_CHARS.sub("", value).split(",") if p.strip())


def http_url(form, field):
    """Only http(s) links. Blocks javascript:, data: and other schemes."""
    value = (field.data or "").strip()
    if not value:
        return
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or " " in value:
        raise ValidationError("Enter a full link starting with https://")


def hex_color(form, field):
    if field.data and not HEX_RE.match(field.data):
        raise ValidationError("Use a hex colour such as #C6FF3D.")


def domain_name(form, field):
    if field.data and not DOMAIN_RE.match(field.data.lower()):
        raise ValidationError("Enter a domain such as example.com, without https://")


# ---------------------------------------------------------------- public

class ContactForm(FlaskForm):
    name = StringField("Your name", filters=[clean_text], validators=[
        DataRequired("Enter your name."), Length(min=2, max=100, message="Use 2 to 100 characters.")])
    email = StringField("Email", filters=[clean_text], validators=[
        DataRequired("Enter your email address."), Length(max=254),
        Email(message="Enter a valid email address.", check_deliverability=False)])
    company = StringField("Company or business name", filters=[clean_text], validators=[
        Optional(), Length(max=120)])
    project_type = SelectField("Project type", validators=[DataRequired("Choose a project type.")])
    budget = SelectField("Budget range (optional)", validators=[Optional()])
    message = TextAreaField("Tell us about your project", filters=[clean_text], validators=[
        DataRequired("Describe your project."),
        Length(min=20, max=4000, message="Please write at least 20 characters so we can understand the project.")])
    consent = BooleanField("I agree to be contacted about this enquiry and to the privacy notice.",
                           validators=[DataRequired("Please agree so we can reply to you.")])
    website = StringField("Leave this field empty", filters=[clean_text])  # honeypot
    ts = HiddenField()

    def set_choices(self, project_types, budgets):
        self.project_type.choices = [("", "Choose one")] + [(p, p) for p in project_types]
        self.budget.choices = [("", "Prefer not to say")] + [(b, b) for b in budgets]


# ----------------------------------------------------------------- admin

class LoginForm(FlaskForm):
    email = StringField("Email", filters=[clean_text], validators=[DataRequired(), Length(max=254)])
    password = PasswordField("Password", validators=[DataRequired(), Length(max=256)])


class ChangePasswordForm(FlaskForm):
    current = PasswordField("Current password", validators=[DataRequired()])
    new = PasswordField("New password", validators=[
        DataRequired(), Length(min=12, max=256, message="Use at least 12 characters.")])
    confirm = PasswordField("Repeat new password", validators=[
        DataRequired(), EqualTo("new", message="The passwords do not match.")])


class _PublishableForm(FlaskForm):
    position = IntegerField("Display order", default=0, validators=[
        InputRequired(), NumberRange(min=0, max=9999)], description="Lower numbers appear first.")
    status = SelectField("Status", choices=[(s, s.capitalize()) for s in STATUSES], default="draft")


class ServiceForm(_PublishableForm):
    title = StringField("Title", filters=[clean_text], validators=[DataRequired(), Length(max=120)])
    slug = StringField("URL slug", filters=[clean_text], validators=[Optional(), Length(max=140)],
                       description="Generated from the title when left empty.")
    summary = TextAreaField("Summary", filters=[clean_text], validators=[DataRequired(), Length(max=300)])
    deliverables = TextAreaField("Deliverables", filters=[clean_lines], validators=[Length(max=1200)],
                                 description="One per line.")
    cta_label = StringField("Button label", filters=[clean_text], default="Discuss this service",
                            validators=[DataRequired(), Length(max=60)])


class ProjectForm(_PublishableForm):
    title = StringField("Title", filters=[clean_text], validators=[DataRequired(), Length(max=120)])
    slug = StringField("URL slug", filters=[clean_text], validators=[Optional(), Length(max=140)],
                       description="Generated from the title when left empty.")
    category = StringField("Category", filters=[clean_text], validators=[DataRequired(), Length(max=60)])
    description = TextAreaField("Description", filters=[clean_text], validators=[DataRequired(), Length(max=2000)])
    cover = FileField("Cover image", validators=[FileAllowed(["jpg", "jpeg", "png", "webp"],
                                                             "Upload a JPG, PNG or WebP image.")],
                      description="JPG, PNG or WebP up to 5 MB. Metadata is removed and the image is resized.")
    remove_cover = BooleanField("Remove the current cover image")
    cover_alt = StringField("Cover image description", filters=[clean_text], validators=[Length(max=200)],
                            description="Describe the image for people who cannot see it.")
    project_url = StringField("Project URL (optional)", filters=[clean_text],
                              validators=[Optional(), Length(max=500), http_url])
    technologies = StringField("Technologies", filters=[clean_commas], validators=[Length(max=300)],
                               description="Comma separated, for example Flask, Three.js, PostgreSQL.")
    is_concept = BooleanField("This is a concept project, not real client work", default=True)


class FAQForm(_PublishableForm):
    question = StringField("Question", filters=[clean_text], validators=[DataRequired(), Length(max=200)])
    answer = TextAreaField("Answer", filters=[clean_text], validators=[DataRequired(), Length(max=1500)])


class TestimonialForm(_PublishableForm):
    quote = TextAreaField("Quote", filters=[clean_text], validators=[DataRequired(), Length(max=800)],
                          description="Only add quotes a real client gave you permission to publish.")
    author_name = StringField("Name", filters=[clean_text], validators=[DataRequired(), Length(max=100)])
    author_role = StringField("Role", filters=[clean_text], validators=[Length(max=100)])
    company = StringField("Company", filters=[clean_text], validators=[Length(max=120)])


class LeadStatusForm(FlaskForm):
    status = SelectField("Status", choices=[("new", "New"), ("read", "Read"), ("archived", "Archived")])


class ConfirmForm(FlaskForm):
    """Empty form used for CSRF-protected POST buttons."""


def make_settings_form():
    """Builds the settings form from the schema so fields, limits and validation stay in one place."""
    attrs = {}
    for f in settings_service.SCHEMA:
        validators = [DataRequired(f"{f.label} is required.")] if f.required else [Optional()]
        validators.append(Length(max=f.max))
        filters = [clean_lines if f.kind == "textarea" and f.key in ("credentials", "expectations", "budget_ranges")
                   else clean_text]
        if f.kind == "email":
            validators.append(Email(message="Enter a valid email address.", check_deliverability=False))
        elif f.kind == "url":
            validators.append(http_url)
        elif f.kind == "hex":
            validators.append(hex_color)
        elif f.kind == "domain":
            validators.append(domain_name)
        if f.kind == "int":
            attrs[f.key] = IntegerField(f.label, validators=[InputRequired(), NumberRange(min=1, max=3650)],
                                        default=int(f.default or 365), description=f.help)
        elif f.kind == "bool":
            attrs[f.key] = BooleanField(f.label, description=f.help)
        elif f.kind == "textarea":
            attrs[f.key] = TextAreaField(f.label, filters=filters, validators=validators, description=f.help)
        else:
            attrs[f.key] = StringField(f.label, filters=filters, validators=validators, description=f.help)
    return type("SettingsForm", (FlaskForm,), attrs)
