"""Site settings: a typed schema, defaults, and per-request cached access."""
from dataclasses import dataclass

from flask import g

from ..extensions import db
from ..models import SiteSetting


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    kind: str = "text"  # text | textarea | email | url | hex | int | bool | domain
    default: str = ""
    group: str = "Business"
    help: str = ""
    max: int = 200
    required: bool = False


SCHEMA = [
    Field("business_name", "Business name", default="NOVA®", required=True, max=80),
    Field("business_tagline", "Short description", default="Digital studio for business websites", max=120),
    Field("contact_email", "Public contact email", "email", group="Business",
          help="Shown on the site. Leave empty to hide it."),
    Field("messaging_url", "Messaging link (optional)", "url",
          help="A https link to WhatsApp, Signal, Telegram, Calendly or similar."),
    Field("messaging_label", "Messaging link label", default="Message us", max=60),
    Field("phone", "Phone (optional)", max=40),
    Field("location", "Location (optional)", max=120),
    Field("about_text", "About the business", "textarea", max=1500,
          help="Leave empty to hide the About section."),
    Field("demo_mode", "Show demonstration-content notice", "bool", default="0",
          help="Turn off once you have replaced the sample content."),

    Field("hero_headline", "Hero headline", "textarea", group="Homepage",
          default="Business websites\nthat turn visitors\ninto enquiries.", required=True, max=160,
          help="One line per row. Keep it to three short lines."),
    Field("hero_subtext", "Hero paragraph", "textarea", group="Homepage", required=True, max=300,
          default="We design and build fast, accessible websites with an admin panel you control, "
                  "so every enquiry lands in one place."),
    Field("cta_primary", "Primary button label", group="Homepage", default="Start a Project", required=True, max=40),
    Field("cta_secondary", "Secondary button label", group="Homepage", default="Explore Our Work", required=True, max=40),
    Field("accent_color", "Accent colour", "hex", group="Branding", default="#C6FF3D",
          help="Hex colour, for example #C6FF3D. Used for buttons, focus rings and highlights."),

    Field("social_linkedin", "LinkedIn URL", "url", group="Social links"),
    Field("social_instagram", "Instagram URL", "url", group="Social links"),
    Field("social_github", "GitHub URL", "url", group="Social links"),
    Field("social_x", "X (Twitter) URL", "url", group="Social links"),

    Field("founder_name", "Founder or team lead name", group="Trust", max=100),
    Field("founder_role", "Founder or team lead role", group="Trust", max=100),
    Field("founder_bio", "Founder or team introduction", "textarea", group="Trust", max=1000),
    Field("credentials", "Verifiable credentials", "textarea", group="Trust", max=1000,
          help="One per line. Only add credentials someone can verify."),
    Field("expectations", "Project expectations", "textarea", group="Trust", max=1500,
          help="One per line. What clients can expect, such as timelines and review points."),

    Field("budget_ranges", "Budget ranges in the contact form", "textarea", group="Contact form", max=500,
          default="Under €5,000\n€5,000 – €15,000\n€15,000 – €40,000\n€40,000 or more",
          help="One per line. Clear the field to hide the budget question."),
    Field("lead_retention_days", "Delete leads after (days)", "int", group="Privacy", default="365",
          help="Used by the purge-leads command and shown on the privacy page."),
    Field("analytics_domain", "Plausible analytics domain", "domain", group="Privacy",
          help="Leave empty to keep analytics fully disabled. Example: example.com"),

    Field("site_url", "Public site URL", "url", group="SEO", max=200,
          help="Used for canonical links and the sitemap, for example https://example.com"),
    Field("seo_title", "Homepage title", group="SEO", max=70,
          help="Leave empty to use the business name and short description."),
    Field("seo_description", "Homepage description", "textarea", group="SEO", max=160,
          help="Shown in search results. Leave empty to use the hero paragraph."),
]
BY_KEY = {f.key: f for f in SCHEMA}
DEFAULTS = {f.key: f.default for f in SCHEMA}
GROUPS = list(dict.fromkeys(f.group for f in SCHEMA))


def _luminance(hex_color):
    r, g_, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g_) + 0.0722 * lin(b)


class Site(dict):
    """Settings with a few helpers. Behaves like a dict inside templates."""

    def flag(self, key):
        return self.get(key) == "1"

    def lines(self, key):
        return [ln.strip() for ln in (self.get(key) or "").splitlines() if ln.strip()]

    @property
    def accent(self):
        value = self.get("accent_color") or "#C6FF3D"
        return value if len(value) == 7 and value.startswith("#") else "#C6FF3D"

    @property
    def accent_ink(self):
        """Dark or light text that stays readable on the accent colour."""
        try:
            return "#0e0e0c" if _luminance(self.accent) > 0.4 else "#ffffff"
        except ValueError:
            return "#0e0e0c"

    @property
    def socials(self):
        names = {"social_linkedin": "LinkedIn", "social_instagram": "Instagram",
                 "social_github": "GitHub", "social_x": "X"}
        return [(label, self[key]) for key, label in names.items() if self.get(key)]

    @property
    def show_about(self):
        return bool(self.get("about_text"))

    @property
    def show_trust(self):
        return any(self.get(k) for k in ("founder_name", "founder_bio", "credentials", "expectations"))


def get_settings():
    if "site_settings" not in g:
        rows = {r.key: r.value for r in db.session.scalars(db.select(SiteSetting))}
        data = dict(DEFAULTS)
        data.update({k: v for k, v in rows.items() if k in DEFAULTS})
        g.site_settings = Site(data)
    return g.site_settings


def save_settings(values):
    existing = {r.key: r for r in db.session.scalars(db.select(SiteSetting))}
    for key, value in values.items():
        if key not in BY_KEY:
            continue
        if key in existing:
            existing[key].value = value
        else:
            db.session.add(SiteSetting(key=key, value=value))
    db.session.commit()
    g.pop("site_settings", None)
