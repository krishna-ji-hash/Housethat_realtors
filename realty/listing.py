"""Filtering, sorting and facet data for the public property listing page."""

import re
from decimal import Decimal, InvalidOperation

from django.db.models import Count, Q

from .models import Builder, Location, LocationAmenity, Project

PAGE_SIZE = 8

CATEGORY_OPTIONS = [
    ("buy", "Buy"),
    ("commercial", "Commercial"),
    ("new", "New Launch"),
    ("rent", "Rent"),
]
BHK_OPTIONS = [("1", "1 BHK"), ("2", "2 BHK"), ("3", "3 BHK"), ("4", "4 BHK"), ("5", "5+ BHK")]
PROJECT_STATUS_OPTIONS = [
    ("verified", "Verified details"),
    ("rera", "RERA number listed"),
    ("featured", "Featured by HouseThat"),
]
SORT_OPTIONS = [
    ("placement", "Recommended"),
    ("newest", "Newest First"),
    ("price_asc", "Price: Low to High"),
    ("price_desc", "Price: High to Low"),
    ("area_desc", "Largest Area"),
    ("name", "Name A–Z"),
]
SORT_ORDERING = {
    "placement": ("place_priority", "pk"),
    "newest": ("-created_at", "-pk"),
    "price_asc": ("price_from", "pk"),
    "price_desc": ("-price_from", "-pk"),
    "area_desc": ("-area_sqft", "-pk"),
    "name": ("name", "pk"),
}
PRICE_PRESETS = [
    (2500000, "₹25 L"),
    (5000000, "₹50 L"),
    (7500000, "₹75 L"),
    (10000000, "₹1 Cr"),
    (15000000, "₹1.5 Cr"),
    (20000000, "₹2 Cr"),
    (30000000, "₹3 Cr"),
    (50000000, "₹5 Cr"),
    (100000000, "₹10 Cr"),
]
RESIDENTIAL_TYPES = {"apartment", "villa", "plot", "penthouse"}
COMMERCIAL_TYPES = {"office", "retail", "mixed"}

_PRICE_RE = re.compile(r"^\s*(?:₹|rs\.?|inr)?\s*([0-9]+(?:\.[0-9]+)?)\s*(cr|crore|crores|l|lac|lakh|lakhs|k)?\s*$", re.I)


def _residential_type_q():
    """Match apartments/villas/plots even when CRM free-text is messy (e.g. Residecial apartment)."""
    q = Q()
    for key in RESIDENTIAL_TYPES:
        q |= Q(property_type__iexact=key)
        q |= Q(property_type__icontains=key)
    q |= Q(property_type__icontains="residenc")  # residential / residency / residecial
    q |= Q(property_type__icontains="flat")
    q |= Q(property_type__icontains="bungalow")
    return q


def _commercial_type_q():
    """Match office / retail / mixed-use free-text property types."""
    q = Q()
    for key in COMMERCIAL_TYPES:
        q |= Q(property_type__iexact=key)
        q |= Q(property_type__icontains=key)
    q |= Q(property_type__icontains="commercial")
    q |= Q(property_type__icontains="shop")
    q |= Q(property_type__icontains="showroom")
    q |= Q(property_type__icontains="warehouse")
    return q


def _category_filter_q(value):
    """Map nav/filter category chips onto the right inventory bucket."""
    if value == "new":
        return Q(status="new")
    if value == "commercial":
        # Commercial page: commercial transaction type or commercial product types,
        # but never residential stock that was miscategorised as commercial.
        return (Q(category="commercial") | _commercial_type_q()) & ~_residential_type_q()
    if value == "buy":
        # Buy page: buy listings that are not commercial stock.
        return Q(category="buy") & ~_commercial_type_q()
    if value == "rent":
        return Q(category="rent")
    return Q(category=value)


def parse_price(raw):
    """Accept '7500000', '75L', '75 lakh', '1.5Cr'. Bare numbers below 10,000 are read as lakhs."""
    match = _PRICE_RE.match(str(raw or "").replace(",", ""))
    if not match:
        return None
    try:
        number = Decimal(match.group(1))
    except InvalidOperation:
        return None
    unit = (match.group(2) or "").lower()
    if unit.startswith("c"):
        number *= 10_000_000
    elif unit.startswith("l"):
        number *= 100_000
    elif unit == "k":
        number *= 1_000
    elif number < 10_000:
        number *= 100_000
    return int(number) if number > 0 else None


def _positive_int(raw, ceiling=10_000_000):
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return value if 0 < value <= ceiling else None


def _choice_list(params, name, allowed):
    allowed = {key for key, _ in allowed}
    seen = []
    for value in params.getlist(name):
        if value in allowed and value not in seen:
            seen.append(value)
    return seen


def _id_list(params, name):
    seen = []
    for value in params.getlist(name):
        pk = _positive_int(value)
        if pk and pk not in seen:
            seen.append(pk)
    return seen


def read_filters(params):
    """Normalise GET parameters into a filter state; unknown or malformed values are ignored."""
    # Default keeps ProjectPlacement editorial order from projects_for_section_qs.
    sort = params.get("sort") or "placement"
    min_price = parse_price(params.get("min_price"))
    max_price = parse_price(params.get("max_price"))
    if min_price and max_price and min_price > max_price:
        min_price, max_price = max_price, min_price
    min_area = _positive_int(params.get("min_area"), 1_000_000)
    max_area = _positive_int(params.get("max_area"), 1_000_000)
    if min_area and max_area and min_area > max_area:
        min_area, max_area = max_area, min_area
    return {
        "location": (params.get("location") or "").strip()[:120],
        "q": (params.get("q") or "").strip()[:160],
        "category": _choice_list(params, "category", CATEGORY_OPTIONS),
        "bhk": _choice_list(params, "bhk", BHK_OPTIONS),
        "property_type": _choice_list(params, "property_type", Project.PROPERTY_TYPES),
        "possession": _choice_list(params, "possession", Project.STATUS),
        "project_status": _choice_list(params, "project_status", PROJECT_STATUS_OPTIONS),
        "nearby": _choice_list(params, "nearby", LocationAmenity.CATEGORIES),
        "city": [c for c in params.getlist("city") if c.strip()][:20],
        "sector": _id_list(params, "sector"),
        "builder": _id_list(params, "builder"),
        "min_price": min_price,
        "max_price": max_price,
        "min_area": min_area,
        "max_area": max_area,
        "sort": sort if sort in SORT_ORDERING else "placement",
        "view": "list" if params.get("view") == "list" else "grid",
        "segment": "residential" if params.get("segment") == "residential" else "",
    }


def _bhk_q(value):
    if value == "5":
        return Q(bhk__regex=r"(^|[^0-9])([5-9]|1[0-9])([^0-9]|$)")
    return Q(bhk__regex=rf"(^|[^0-9]){value}([^0-9]|$)")


def apply_filters(qs, state):
    text = state["location"]
    if text:
        qs = qs.filter(
            Q(location__name__icontains=text)
            | Q(location__city__icontains=text)
            | Q(name__icontains=text)
            | Q(builder__name__icontains=text)
        )
    if state["q"]:
        q = state["q"]
        qs = qs.filter(
            Q(name__icontains=q) | Q(location__name__icontains=q) | Q(location__city__icontains=q)
            | Q(builder__name__icontains=q) | Q(bhk__icontains=q)
        )
    if state["category"]:
        cond = Q()
        for value in state["category"]:
            cond |= _category_filter_q(value)
        qs = qs.filter(cond)
    if state["bhk"]:
        cond = Q()
        for value in state["bhk"]:
            cond |= _bhk_q(value)
        qs = qs.filter(cond)
    if state["property_type"]:
        types = state["property_type"]
        if state["segment"] == "residential":
            types = [t for t in types if t.lower() in RESIDENTIAL_TYPES]
            if not types:
                return qs.none()
        type_q = Q()
        for value in types:
            key = (value or "").strip().lower()
            type_q |= Q(property_type__iexact=value)
            if key in RESIDENTIAL_TYPES or key in COMMERCIAL_TYPES:
                type_q |= Q(property_type__icontains=key)
        qs = qs.filter(type_q)
    elif state["segment"] == "residential":
        # Residencies nav: residential product types, never commercial inventory.
        qs = qs.filter(_residential_type_q() | (~Q(category="commercial") & ~_commercial_type_q()))
        qs = qs.exclude(_commercial_type_q())
    if state["possession"]:
        qs = qs.filter(status__in=state["possession"])
    if "verified" in state["project_status"]:
        qs = qs.filter(verified_at__isnull=False)
    if "rera" in state["project_status"]:
        qs = qs.exclude(rera_number="")
    if "featured" in state["project_status"]:
        qs = qs.filter(featured=True)
    if state["city"]:
        cond = Q()
        for city in state["city"]:
            cond |= Q(location__city__iexact=city)
        qs = qs.filter(cond)
    if state["sector"]:
        qs = qs.filter(location_id__in=state["sector"])
    if state["builder"]:
        qs = qs.filter(builder_id__in=state["builder"])
    if state["min_price"]:
        qs = qs.filter(price_from__gte=state["min_price"])
    if state["max_price"]:
        qs = qs.filter(price_from__lte=state["max_price"])
    if state["min_area"]:
        qs = qs.filter(area_sqft__gte=state["min_area"])
    if state["max_area"]:
        qs = qs.filter(area_sqft__gt=0, area_sqft__lte=state["max_area"])
    if state["nearby"]:
        qs = qs.filter(
            location__amenities__category__in=state["nearby"],
            location__amenities__is_published=True,
        ).distinct()
    if state["sort"] == "placement" and "place_priority" not in qs.query.annotations:
        return qs.order_by(*SORT_ORDERING["newest"])
    return qs.order_by(*SORT_ORDERING[state["sort"]])


def published_projects():
    return Project.objects.public().select_related("location", "builder")


def facet_options(project_qs=None):
    """Facet choices/counts. When ``project_qs`` is given (e.g. properties placement), counts follow that set."""
    if project_qs is None:
        project_filter = Q(
            projects__publication_status=Project.PUBLISHED,
            projects__is_published=True,
            projects__archived_at__isnull=True,
        )
    else:
        ids = list(project_qs.values_list("pk", flat=True))
        project_filter = Q(projects__pk__in=ids)
    locations = list(
        Location.objects.annotate(n=Count("projects", filter=project_filter, distinct=True))
        .order_by("city", "display_order", "name")
    )
    cities = {}
    for loc in locations:
        cities[loc.city] = cities.get(loc.city, 0) + loc.n
    builders = Builder.objects.annotate(n=Count("projects", filter=project_filter, distinct=True)).order_by("name")
    return {
        "categories": CATEGORY_OPTIONS,
        "bhk": BHK_OPTIONS,
        "property_types": Project.PROPERTY_TYPES,
        "possession": Project.STATUS,
        "project_status": PROJECT_STATUS_OPTIONS,
        "nearby": LocationAmenity.CATEGORIES,
        "cities": sorted(cities.items()),
        "sectors": locations,
        "builders": list(builders),
        "sort": SORT_OPTIONS,
        "price_presets": PRICE_PRESETS,
    }


LISTING_LEAD = (
    "Compare published projects{place} by budget, configuration, builder and possession — "
    "then talk to our team for pricing details and site visits."
)
LISTING_CTA_TITLE = "Need Help Finding the Right Property?"
LISTING_CTA_BODY = "Connect with our experts for personalized recommendations, pricing details, and site visits."


def listing_section_key(state):
    cats = list(state.get("category") or [])
    possession = list(state.get("possession") or [])
    segment = state.get("segment") or ""
    if cats == ["new"] or possession == ["new"]:
        return "listing_new"
    if possession == ["pre"]:
        return "listing_pre"
    if possession == ["ready"]:
        return "listing_ready"
    if segment == "residential" and not cats and not possession:
        return "listing_residencies"
    if cats == ["buy"]:
        return "listing_buy"
    if cats == ["rent"]:
        return "listing_rent"
    if cats == ["commercial"]:
        return "listing_commercial"
    return "listing_hero"


def is_listing_nav_landing(state):
    if any(state.get(name) for name in ("location", "q", "min_price", "max_price", "min_area", "max_area")):
        return False
    for name in ("bhk", "property_type", "project_status", "nearby", "city", "sector", "builder"):
        if state.get(name):
            return False
    possession = list(state.get("possession") or [])
    cats = list(state.get("category") or [])
    if len(possession) > 1:
        return False
    if possession and cats:
        return False
    return True


def apply_listing_cms(hero, state):
    from .models import ListingPageChrome, SiteSection

    key = listing_section_key(state)
    cta_key = f"{key}_cta"
    rows = SiteSection.objects.in_bulk(
        ["listing_hero", "listing_cta", key, cta_key],
        field_name="key",
    )
    block = rows.get(key) or rows.get("listing_hero")
    image = None
    for row in (block, rows.get("listing_hero")):
        if row and getattr(row.image, "name", ""):
            image = row.image
            break
    hero["cms_image"] = image
    if is_listing_nav_landing(state) and block and block.title:
        hero["title"] = block.title
    if is_listing_nav_landing(state) and block and block.body:
        hero["lead"] = block.body
    else:
        place = f" in {hero['place']}" if hero.get("place") else ""
        hero["lead"] = LISTING_LEAD.format(place=place)
    cta = rows.get(cta_key) or rows.get("listing_cta")
    hero["cta_title"] = cta.title if cta and cta.title else LISTING_CTA_TITLE
    hero["cta_body"] = cta.body if cta and cta.body else LISTING_CTA_BODY
    hero["cta_link_label"] = (
        cta.link_label if cta and getattr(cta, "link_label", "") else "Talk to a HouseThat Expert"
    )
    hero["cta_image"] = cta.image if cta and getattr(cta.image, "name", "") else None
    hero["listing_chrome"] = ListingPageChrome.load(key)
    hero["listing_section_key"] = key
    return hero


def hero_copy(state, facets):
    """Breadcrumb trail and headings derived from the active filters."""
    place = ""
    if len(state["sector"]) == 1:
        place = next((loc.name for loc in facets["sectors"] if loc.pk == state["sector"][0]), "")
    if not place and len(state["city"]) == 1:
        place = state["city"][0]
    if not place and state["location"]:
        place = state["location"].title()

    categories = state["category"]
    types = set(state["property_type"])
    if state["segment"] == "residential":
        kind = "Residential"
    elif categories == ["commercial"] or (types and not types & RESIDENTIAL_TYPES):
        kind = "Commercial"
    elif categories == ["new"] or state["possession"] == ["new"]:
        kind = "New Launch"
    elif state["possession"] == ["pre"]:
        kind = "Pre Launch"
    elif state["possession"] == ["ready"]:
        kind = "Ready to Move"
    elif categories == ["rent"]:
        kind = "Rental"
    elif types and types <= RESIDENTIAL_TYPES or categories in (["buy"], []):
        kind = "Residential"
    else:
        kind = "All"

    trail_label = dict(CATEGORY_OPTIONS).get(categories[0]) if len(categories) == 1 else "Properties"
    return {
        "place": place,
        "title": f"{kind} Properties in {place or 'Delhi NCR'}",
        "trail_category": trail_label,
        "trail_category_param": categories[0] if len(categories) == 1 else "",
        "trail_last": f"All {kind} Properties",
    }


def carry_params(state, names):
    """(name, value) pairs for hidden inputs so one form keeps the other form's selections."""
    pairs = []
    for name in names:
        value = state.get(name)
        if isinstance(value, list):
            pairs.extend((name, str(v)) for v in value)
        elif value and not (name == "sort" and value == "newest") and not (name == "view" and value == "grid"):
            pairs.append((name, str(value)))
    return pairs


SEARCHBAR_FIELDS = {"location", "bhk", "min_price", "max_price", "property_type", "possession"}
SIDEBAR_FIELDS = {
    "category", "min_price", "max_price", "bhk", "property_type", "city", "sector", "builder",
    "possession", "project_status", "min_area", "max_area", "nearby",
}
ALWAYS_CARRIED = ["q", "sort", "view", "segment"]


def active_filter_count(state):
    keys = SIDEBAR_FIELDS | {"location", "q"}
    return sum(len(state[k]) if isinstance(state[k], list) else int(bool(state[k])) for k in keys)
