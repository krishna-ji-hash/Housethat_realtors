"""Fill CRM home inputs with the copy and photos already shown on the public site."""

from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile

from .models import (
    SITE_SECTION_DEFS,
    SITE_SECTION_LINK_LABELS,
    HomeInsightCard,
    InsightCategory,
    ListingPageChrome,
    SiteSection,
    SiteSetting,
)

STATIC_IMG = Path(settings.BASE_DIR) / "realty" / "static" / "realty" / "img"

SECTION_IMAGES = {
    "home_why": "why-consultation.webp",
    "home_cta": "cta-family-terrace.webp",
    "home_launches": "launch-towers-evening.webp",
    "home_featured": "cta-architecture.webp",
    "home_locations": "loc-noida.webp",
    "home_brief": "hero-family-balcony.webp",
    "home_tools": "loc-gurgaon.webp",
    "home_catalog": "listing-hero.webp",
    "home_insights": "listing-hero.webp",
    "home_testimonials": "why-consultation.webp",
    "listing_hero": "listing-hero.webp",
    "listing_buy": "listing-hero.webp",
    "listing_rent": "listing-hero.webp",
    "listing_commercial": "listing-hero.webp",
    "listing_residencies": "listing-hero.webp",
    "listing_new": "listing-hero.webp",
    "listing_pre": "listing-hero.webp",
    "listing_ready": "listing-hero.webp",
    "listing_cta": "listing-cta.webp",
    "insights_hero": "listing-hero.webp",
    "insights_market": "listing-hero.webp",
    "insights_case": "listing-hero.webp",
    "stories_hero": "listing-hero.webp",
    "builders_hero": "sector/video.webp",
    "builders_cta": "why-consultation.webp",
    "compare_hero": "listing-hero.webp",
    "compare_cta": "cta-architecture.webp",
}

HERO_IMAGE = "hero-family-balcony.webp"

SECTION_GUIDE = {
    "home_trust_1": {"where": "Homepage, just under search · 1st trust card", "url": "/#trust"},
    "home_trust_2": {"where": "Homepage, just under search · 2nd trust card", "url": "/#trust"},
    "home_trust_3": {"where": "Homepage, just under search · 3rd trust card", "url": "/#trust"},
    "home_trust_4": {"where": "Homepage, just under search · 4th trust card", "url": "/#trust"},
    "home_featured": {"where": "Homepage · Featured Projects", "url": "/#projects"},
    "home_locations": {"where": "Homepage · Explore by Location", "url": "/#locations"},
    "home_why": {"where": "Homepage · Why Choose HouseThat", "url": "/#why"},
    "home_brief": {"where": "Homepage · Shortlist / rank / budget tools · section heading", "url": "/#brief"},
    "home_brief_swipe": {"where": "Homepage · Brief · step 01 Swipe", "url": "/#brief"},
    "home_brief_rank": {"where": "Homepage · Brief · step 02 Rank", "url": "/#brief"},
    "home_brief_budget": {"where": "Homepage · Brief · step 03 Budget", "url": "/#brief"},
    "home_tools": {"where": "Homepage · Map column", "url": "/#tools"},
    "home_tools_panel": {"where": "Homepage · Tools panel heading", "url": "/#tools"},
    "home_tool_emi": {"where": "Homepage · Tools · EMI card", "url": "/#tools"},
    "home_tool_trends": {"where": "Homepage · Tools · Price Trends card", "url": "/#tools"},
    "home_tool_compare": {"where": "Homepage · Tools · Comparison card", "url": "/#tools"},
    "home_tool_roi": {"where": "Homepage · Tools · ROI card", "url": "/#tools"},
    "home_launches": {"where": "Homepage · New launches banner", "url": "/#launches"},
    "home_all_projects": {"where": "Homepage · All Projects under launches", "url": "/#all-projects"},
    "home_catalog": {"where": "Homepage · Browse the catalog", "url": "/#catalog"},
    "home_metrics": {"where": "Homepage · Numbers strip", "url": "/#credibility"},
    "home_testimonials": {"where": "Homepage · Client reviews", "url": "/#testimonials"},
    "home_insights": {"where": "Homepage · Insights cards", "url": "/#insights"},
    "home_cta": {"where": "Homepage · Schedule a visit band", "url": "/#visit"},
    "listing_hero": {"where": "Projects all listings · /properties/", "url": "/properties/"},
    "listing_buy": {"where": "Buy Properties in header", "url": "/properties/?category=buy"},
    "listing_rent": {"where": "Rent filter on listing / sidebar", "url": "/properties/?category=rent"},
    "listing_commercial": {"where": "Commercial Properties in header", "url": "/properties/?category=commercial"},
    "listing_residencies": {"where": "Residencies in header", "url": "/properties/?segment=residential"},
    "listing_new": {"where": "Projects ▸ New Launch in header", "url": "/properties/?possession=new"},
    "listing_pre": {"where": "Projects ▸ Pre Launch in header", "url": "/properties/?possession=pre"},
    "listing_ready": {"where": "Projects ▸ Ready to Move in header", "url": "/properties/?possession=ready"},
    "listing_cta": {"where": "Property detail · bottom banner fallback", "url": "/properties/"},
    "listing_hero_cta": {"where": "All Properties · bottom banner", "url": "/properties/"},
    "listing_buy_cta": {"where": "Buy Properties · bottom banner", "url": "/properties/?category=buy"},
    "listing_commercial_cta": {"where": "Commercial · bottom banner", "url": "/properties/?category=commercial"},
    "listing_residencies_cta": {"where": "Residencies · bottom banner", "url": "/properties/?segment=residential"},
    "listing_new_cta": {"where": "New Launch · bottom banner", "url": "/properties/?possession=new"},
    "listing_pre_cta": {"where": "Pre Launch · bottom banner", "url": "/properties/?possession=pre"},
    "listing_ready_cta": {"where": "Ready to Move · bottom banner", "url": "/properties/?possession=ready"},
    "listing_rent_cta": {"where": "Rent · bottom banner", "url": "/properties/?category=rent"},
    "insights_hero": {"where": "Blogs and Insights in header · /insights/", "url": "/insights/"},
    "insights_market": {"where": "Market Updates in header", "url": "/insights/?category=market-updates"},
    "insights_case": {"where": "Case Study in header", "url": "/insights/?category=case-study"},
    "insights_featured": {"where": "Insights · Featured Story heading", "url": "/insights/"},
    "insights_latest": {"where": "Insights · Latest Insights heading", "url": "/insights/"},
    "insights_newsletter": {"where": "Insights · Newsletter band", "url": "/insights/"},
    "insights_market_featured": {"where": "Market Updates · Featured heading", "url": "/insights/?category=market-updates"},
    "insights_market_latest": {"where": "Market Updates · Latest heading", "url": "/insights/?category=market-updates"},
    "insights_market_newsletter": {"where": "Market Updates · Newsletter band", "url": "/insights/?category=market-updates"},
    "insights_case_featured": {"where": "Case Study · Featured heading", "url": "/insights/?category=case-study"},
    "insights_case_latest": {"where": "Case Study · Latest heading", "url": "/insights/?category=case-study"},
    "insights_case_newsletter": {"where": "Case Study · Newsletter band", "url": "/insights/?category=case-study"},
    "stories_hero": {"where": "Web Stories in header · /web-stories/", "url": "/web-stories/"},
    "stories_featured": {"where": "Web Stories · Featured heading", "url": "/web-stories/"},
    "stories_all": {"where": "Web Stories · All Stories heading", "url": "/web-stories/"},
    "builders_hero": {"where": "Builders list · top banner", "url": "/builders/"},
    "builders_featured": {"where": "Builders · Featured heading", "url": "/builders/"},
    "builders_directory": {"where": "Builders · Directory heading", "url": "/builders/"},
    "builders_cta": {"where": "Builders pages · bottom banner", "url": "/builders/"},
    "compare_hero": {"where": "Compare properties · top banner", "url": "/compare/"},
    "compare_points": {"where": "Compare · Hero benefit chips", "url": "/compare/"},
    "compare_picker": {"where": "Compare · Add properties block", "url": "/compare/"},
    "compare_highlights": {"where": "Compare · Key highlights", "url": "/compare/"},
    "compare_advice": {"where": "Compare · Advice aside", "url": "/compare/"},
    "compare_cta": {"where": "Compare properties · bottom banner", "url": "/compare/"},
}


def _attach_image(field, relative_path):
    if field and getattr(field, "name", ""):
        return False
    src = STATIC_IMG / relative_path
    if not src.is_file():
        return False
    field.save(src.name, ContentFile(src.read_bytes()), save=False)
    return True


def sync_homepage_cms():
    """Put live homepage text and default photos into SiteSetting + SiteSection."""
    SiteSection.ensure_defaults()
    InsightCategory.ensure_defaults()
    HomeInsightCard.ensure_defaults()
    settings_row = SiteSetting.load()
    changed_settings = False
    if not settings_row.hero_eyebrow:
        settings_row.hero_eyebrow = "Premium properties · Trusted guidance"
        changed_settings = True
    if not settings_row.hero_title:
        settings_row.hero_title = "Find a Home That Moves You."
        changed_settings = True
    if not settings_row.hero_subtitle:
        settings_row.hero_subtitle = (
            "Discover verified property models across Noida, Greater Noida, Gurgaon and "
            "Yamuna Expressway — with expert guidance at every step."
        )
        changed_settings = True
    if _attach_image(settings_row.hero_image, HERO_IMAGE):
        changed_settings = True
    if not settings_row.metric_label_years:
        settings_row.metric_label_years = "Years of practice"
        changed_settings = True
    if not settings_row.metric_label_families:
        settings_row.metric_label_families = "Families guided"
        changed_settings = True
    if not settings_row.metric_label_projects:
        settings_row.metric_label_projects = "Projects covered"
        changed_settings = True
    if not settings_row.metric_label_sectors:
        settings_row.metric_label_sectors = "Sectors covered"
        changed_settings = True
    if not settings_row.footer_blurb:
        settings_row.footer_blurb = (
            "Discover properties with clarity, local expertise and human guidance across "
            "Noida, Greater Noida, Gurgaon and Yamuna Expressway."
        )
        changed_settings = True
    search_defaults = {
        "search_tabs": "buy|Buy\ncommercial|Commercial\nnew|New Launch",
        "search_location_label": "Location",
        "search_location_placeholder": "City, sector or project",
        "search_bhk_label": "BHK",
        "search_bhk_options": "|Any BHK\n1|1 BHK\n2|2 BHK\n3|3 BHK\n4|4 BHK\n5|5+ BHK",
        "search_budget_label": "Budget",
        "search_budget_options": (
            "|Any Budget\n5000000|Up to ₹50 L\n10000000|Up to ₹1 Cr\n"
            "20000000|Up to ₹2 Cr\n35000000|Up to ₹3.5 Cr\n50000000|Up to ₹5 Cr"
        ),
        "search_type_label": "Type",
        "search_type_options": (
            "|Any Type\napartment|Apartment\nvilla|Villa\nplot|Plot\n"
            "penthouse|Penthouse\noffice|Office\nretail|Retail"
        ),
        "search_possession_label": "Possession",
        "search_possession_options": "|Any\nready|Ready to Move\nconstruction|Under Construction\nnew|New Launch",
        "search_button_label": "Search",
        "search_popular_label": "Popular searches",
        "search_popular_links": (
            "Noida|location=Noida\nGreater Noida|location=Greater Noida\n"
            "Gurgaon|location=Gurgaon\nYamuna Expressway|location=Yamuna Expressway"
        ),
    }
    for field, default in search_defaults.items():
        if not getattr(settings_row, field, ""):
            setattr(settings_row, field, default)
            changed_settings = True
    if changed_settings:
        settings_row.save()

    ListingPageChrome.ensure_defaults()
    chrome_seed = {
        "search_location_label": getattr(settings_row, "listing_search_location_label", "") or "Location",
        "search_location_placeholder": getattr(settings_row, "listing_search_location_placeholder", "")
        or "City, sector or project",
        "search_bhk_label": getattr(settings_row, "listing_search_bhk_label", "") or "BHK",
        "search_bhk_any": getattr(settings_row, "listing_search_bhk_any", "") or "Any",
        "search_min_price_label": getattr(settings_row, "listing_search_min_price_label", "") or "Min Price",
        "search_min_price_any": getattr(settings_row, "listing_search_min_price_any", "") or "No min",
        "search_max_price_label": getattr(settings_row, "listing_search_max_price_label", "") or "Max Price",
        "search_max_price_any": getattr(settings_row, "listing_search_max_price_any", "") or "No max",
        "search_type_label": getattr(settings_row, "listing_search_type_label", "") or "Property Type",
        "search_type_any": getattr(settings_row, "listing_search_type_any", "") or "All types",
        "search_possession_label": getattr(settings_row, "listing_search_possession_label", "") or "Possession",
        "search_possession_any": getattr(settings_row, "listing_search_possession_any", "") or "Any",
        "search_button_label": getattr(settings_row, "listing_search_button_label", "") or "Search",
        "filters_title": getattr(settings_row, "listing_filters_title", "") or "Filters",
        "filters_clear_label": getattr(settings_row, "listing_filters_clear_label", "") or "Clear All",
        "filters_apply_label": getattr(settings_row, "listing_filters_apply_label", "") or "Apply Filters",
        "filter_groups": getattr(settings_row, "listing_filter_groups", "") or "",
        "sort_label": getattr(settings_row, "listing_sort_label", "") or "Sort by",
        "empty_title": getattr(settings_row, "listing_empty_title", "") or "No properties match these filters",
        "empty_body": getattr(settings_row, "listing_empty_body", "")
        or "Try widening your budget or removing a filter. Our team can also share options that are not listed yet.",
        "empty_clear_label": getattr(settings_row, "listing_empty_clear_label", "") or "Clear all filters",
        "empty_cta_label": getattr(settings_row, "listing_empty_cta_label", "") or "Talk to an expert",
    }
    for chrome in ListingPageChrome.objects.all():
        chrome_changed = False
        for field, value in chrome_seed.items():
            if value and not getattr(chrome, field, ""):
                setattr(chrome, field, value)
                chrome_changed = True
        if chrome_changed:
            chrome.save()

    shared_cta = SiteSection.objects.filter(key="listing_cta").first()
    if shared_cta:
        for key, _order, _label, _e, _t, _b in SITE_SECTION_DEFS:
            if not key.endswith("_cta") or not key.startswith("listing_") or key == "listing_cta":
                continue
            row = SiteSection.objects.filter(key=key).first()
            if not row:
                continue
            changed_cta = False
            if not row.title and shared_cta.title:
                row.title = shared_cta.title
                changed_cta = True
            if not row.body and shared_cta.body:
                row.body = shared_cta.body
                changed_cta = True
            if not row.link_label and shared_cta.link_label:
                row.link_label = shared_cta.link_label
                changed_cta = True
            if not getattr(row.image, "name", "") and getattr(shared_cta.image, "name", ""):
                row.image = shared_cta.image
                changed_cta = True
            if changed_cta:
                row.save()

    for band in ("insights_market", "insights_case"):
        for suffix in ("featured", "latest", "newsletter"):
            source = SiteSection.objects.filter(key=f"insights_{suffix}").first()
            target = SiteSection.objects.filter(key=f"{band}_{suffix}").first()
            if not source or not target:
                continue
            changed_band = False
            if not target.eyebrow and source.eyebrow:
                target.eyebrow = source.eyebrow
                changed_band = True
            if not target.title and source.title:
                target.title = source.title
                changed_band = True
            if not target.body and source.body:
                target.body = source.body
                changed_band = True
            if not target.link_label and source.link_label:
                target.link_label = source.link_label
                changed_band = True
            if changed_band:
                target.save()

    defs = {item[0]: item for item in SITE_SECTION_DEFS}
    for section in SiteSection.objects.all():
        spec = defs.get(section.key)
        changed = False
        if spec:
            _key, _order, _label, eyebrow, title, body = spec
            if not section.eyebrow and eyebrow:
                section.eyebrow = eyebrow
                changed = True
            if not section.title and title:
                section.title = title
                changed = True
            if not section.body and body:
                section.body = body
                changed = True
        link = SITE_SECTION_LINK_LABELS.get(section.key)
        if link and not section.link_label:
            section.link_label = link
            changed = True
        image_name = SECTION_IMAGES.get(section.key)
        if image_name and _attach_image(section.image, image_name):
            changed = True
        if changed:
            section.save()

    # Homepage Insights cards — seed cover photos so the public UI never shows empty tan blocks.
    from .insight_categories import HOME_CARD_STATIC_BY_ORDER, HOME_CARD_STATIC_IMAGES

    for index, card in enumerate(HomeInsightCard.objects.select_related("category").order_by("display_order", "pk")):
        if getattr(card.image, "name", ""):
            continue
        slug = card.category.slug if card.category_id else ""
        static_path = HOME_CARD_STATIC_IMAGES.get(slug)
        if not static_path and index < len(HOME_CARD_STATIC_BY_ORDER):
            static_path = HOME_CARD_STATIC_BY_ORDER[index]
        if not static_path:
            continue
        # Paths are "realty/img/…" — cms sync reads under STATIC_IMG.
        relative = static_path.replace("realty/img/", "", 1)
        if _attach_image(card.image, relative):
            if not card.image_alt:
                card.image_alt = card.title or card.label or "HouseThat insight"
            card.save()
    return settings_row


HOME_SECTION_KEYS = [item[0] for item in SITE_SECTION_DEFS if item[0].startswith("home_")]
PROPERTY_SECTION_KEYS = [
    item[0]
    for item in SITE_SECTION_DEFS
    if item[0].startswith("listing_") or item[0].startswith("builders_") or item[0].startswith("compare_")
]
INSIGHT_SECTION_KEYS = [item[0] for item in SITE_SECTION_DEFS if item[0].startswith("insights_") or item[0].startswith("stories_")]


def public_section(*keys):
    rows = SiteSection.objects.in_bulk(list(keys), field_name="key")
    for key in keys:
        row = rows.get(key)
        if row:
            return row
    return None
