"""Page metadata, sitemap helpers and structured data built only from configured facts."""
from flask import request, url_for


def base_url(site):
    configured = (site.get("site_url") or "").strip().rstrip("/")
    return configured or request.url_root.rstrip("/")


def make_meta(site, title=None, description=None, path=None, noindex=False, image=None, og_type="website"):
    business = site.get("business_name") or "NOVA"
    tagline = site.get("business_tagline")
    default_title = f"{business} | {tagline}" if tagline else business
    full_title = f"{title} | {business}" if title else (site.get("seo_title") or default_title)
    path = request.path if path is None else path
    image_url = image or url_for("static", filename="img/og-default.png")
    if image_url.startswith("/"):
        image_url = base_url(site) + image_url
    return {
        "title": full_title,
        "description": description or site.get("seo_description") or site.get("hero_subtext") or "",
        "canonical": base_url(site) + path,
        "robots": "noindex, nofollow" if noindex else "index, follow",
        "image": image_url,
        "og_type": og_type,
        "site_name": business,
    }


def organization_json_ld(site):
    """Only facts the owner configured. Nothing is invented."""
    data = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": site.get("business_name"),
        "url": base_url(site),
    }
    if site.get("business_tagline"):
        data["description"] = site["business_tagline"]
    if site.get("contact_email"):
        data["email"] = site["contact_email"]
    same_as = [url for _, url in site.socials]
    if same_as:
        data["sameAs"] = same_as
    return data
