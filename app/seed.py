"""Demonstration content. Everything here is fictional and labelled as such on the site."""
from .extensions import db
from .models import FAQItem, Project, Service
from .services.settings import save_settings

SERVICES = [
    ("Business Website Development",
     "Fast, accessible websites that explain what you do and make it easy to get in touch.",
     ["Page structure and copy guidance", "Responsive design system", "Contact form with lead storage",
      "SEO fundamentals and sitemap", "Admin panel to edit your content"]),
    ("3D Interactive Web Experiences",
     "Interactive 3D scenes that support the message instead of slowing the page down.",
     ["Custom procedural 3D scene", "Pointer and touch interaction", "Fallback for devices without WebGL",
      "Reduced-motion behaviour", "Performance budget"]),
    ("E-commerce Experiences",
     "Product pages and checkout flows designed around how people actually buy.",
     ["Catalogue and product page design", "Cart and checkout flow", "Payment provider integration",
      "Order and stock management", "Analytics set-up"]),
    ("Web Applications and Admin Dashboards",
     "Internal tools and customer portals with secure sign-in and a clear data model.",
     ["Authentication and roles", "Database design and migrations", "Create, edit and delete workflows",
      "Search, filters and exports", "Automated tests"]),
    ("Website Optimization and Maintenance",
     "Measured improvements to speed, accessibility and search visibility, then ongoing care.",
     ["Performance and accessibility audit", "Prioritised fix list", "Core Web Vitals work",
      "Security and dependency updates", "Monthly support (optional)"]),
]

PROJECTS = [
    ("Atelier Nord", "Business website",
     "A concept site for a fictional architecture practice. It explores project-led storytelling and a calm, "
     "image-first layout with a simple enquiry flow.", "Flask, Jinja2, CSS"),
    ("Halcyon Audio", "E-commerce",
     "A concept online store for a fictional headphone brand, built around a rotating 3D product view and a "
     "short, clear checkout.", "Three.js, Flask, PostgreSQL"),
    ("Meridian Ops", "Web application",
     "A concept dashboard for a fictional logistics team: shipment search, status filters and weekly exports.",
     "Flask, SQLAlchemy, PostgreSQL"),
    ("Loom & Field", "3D experience",
     "A concept interactive page for a fictional textile maker, where visitors explore fabric patterns on a "
     "procedural 3D surface.", "Three.js, WebGL, JavaScript modules"),
]

FAQS = [
    ("How does a project start?",
     "Send the enquiry form. We reply to confirm the scope, the timeline and the next step before any work begins."),
    ("Can I edit the website myself?",
     "Yes. The admin panel lets you edit services, projects, contact details, SEO settings and more without touching code."),
    ("What happens to enquiries?",
     "Each one is saved in the admin panel with a status, and can be exported as CSV. Email notification is optional."),
    ("Does the 3D scene slow the site down?",
     "It loads after the text and buttons, pauses when off-screen, and is replaced by a static version on devices "
     "without WebGL or when reduced motion is requested."),
    ("How is my personal data handled?",
     "Enquiries are kept for a limited period that the business sets, and no tracking runs unless analytics is "
     "switched on. See the privacy page for details."),
]


def seed_demo(force=False):
    if not force and (db.session.scalar(db.select(db.func.count(Service.id))) or
                      db.session.scalar(db.select(db.func.count(Project.id)))):
        return False
    for i, (title, summary, items) in enumerate(SERVICES):
        slug = title.lower().replace(" and ", "-").replace(" ", "-")
        db.session.add(Service(title=title, slug=_free(Service, slug), summary=summary,
                               deliverables="\n".join(items), position=i, status="published"))
    for i, (title, category, description, tech) in enumerate(PROJECTS):
        slug = title.lower().replace(" & ", "-").replace(" ", "-")
        db.session.add(Project(title=title, slug=_free(Project, slug), category=category, description=description,
                               technologies=tech, is_concept=True, cover_alt=f"Generated artwork for the {title} concept",
                               position=i, status="published"))
    for i, (q, a) in enumerate(FAQS):
        db.session.add(FAQItem(question=q, answer=a, position=i, status="published"))
    db.session.commit()
    save_settings({
        "contact_email": "hello@example.com",
        "demo_mode": "1",
        "about_text": "NOVA® is a demonstration studio used to show what this website system can do. "
                      "Replace this text in the admin panel with your own business story.",
        "expectations": "You approve the design direction before development starts.\n"
                        "You receive a written scope and timeline before any work begins.\n"
                        "You can review work in progress at agreed checkpoints.",
    })
    return True


def _free(model, slug):
    candidate, n = slug, 2
    while db.session.scalar(db.select(model.id).where(model.slug == candidate)):
        candidate, n = f"{slug}-{n}", n + 1
    return candidate
