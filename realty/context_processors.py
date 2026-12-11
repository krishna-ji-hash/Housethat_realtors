from django.conf import settings
from django.db.utils import OperationalError, ProgrammingError

from .forms import NewsletterForm, PropertySearchForm, SiteVisitForm
from .models import SITE_SECTION_DEFS, SiteSection, SiteSetting


def site_chrome(request):
    favorites = request.session.get("favorites", [])
    compare_ids = request.session.get("compare", [])
    global_json_ld = ""
    try:
        site_settings = SiteSetting.load()
        sections = {row.key: row for row in SiteSection.objects.all()}
        if len(sections) < len(SITE_SECTION_DEFS):
            SiteSection.ensure_defaults()
            sections = {row.key: row for row in SiteSection.objects.all()}
        path = getattr(request, "path", "") or ""
        if not path.startswith(("/dashboard", "/admin")):
            from .schema import dumps_ld, global_graph

            graph = global_graph(request, site_settings)
            global_json_ld = dumps_ld(graph) if graph else ""
    except (OperationalError, ProgrammingError):
        site_settings = SiteSetting(company_name="HouseThat Realtors", tagline="Real Estate. Real People.")
        sections = {}
    default_og = ""
    favicon_url = ""
    try:
        if getattr(site_settings, "default_og_image", None):
            default_og = site_settings.default_og_image.url
        if getattr(site_settings, "favicon", None) and getattr(site_settings.favicon, "name", ""):
            favicon_url = site_settings.favicon.url
        elif getattr(site_settings, "logo", None) and getattr(site_settings.logo, "name", ""):
            favicon_url = site_settings.logo.url
    except ValueError:
        pass
    if not favicon_url:
        from django.templatetags.static import static

        favicon_url = static("realty/img/favicon.svg")
    return {
        "site_settings": site_settings,
        "site_sections": sections,
        "favorites_count": len(favorites),
        "compare_count": len(compare_ids),
        "header_search_form": PropertySearchForm(),
        "newsletter_form": NewsletterForm(),
        "header_visit_form": SiteVisitForm(auto_id="hv_%s", initial={"intent": "site_visit"}),
        "google_site_verification": getattr(settings, "GOOGLE_SITE_VERIFICATION", ""),
        "global_json_ld": global_json_ld,
        "default_og_image_url": default_og,
        "favicon_url": favicon_url,
        "default_robots_content": getattr(site_settings, "resolved_default_robots", lambda: "index, follow")(),
    }
