"""Normalize published projects for the comparison page.

``DESIGN_COMPARE`` is a layout fixture only. Public compare views must not
serve it as live inventory.
"""

from decimal import Decimal

from django.db.models import Prefetch
from django.urls import reverse

from .models import LocationAmenity, Project, Tower

COMPARE_LIMIT = 4

_EXTRA = [
    "Indoor Games", "Library", "Yoga Deck", "Spa", "Parking", "Power Backup", "Lifts", "Rainwater",
    "Pet Park", "Party Lawn", "Creche", "Squash", "Tennis", "Amphitheatre", "Co-working", "Mini Theatre",
]

_AMENITY_LABEL = {
    "clubhouse": "Clubhouse",
    "pool": "Pool",
    "gym": "Gym",
    "kids": "Kids Area",
    "sports": "Sports",
    "garden": "Garden",
    "security": "Security",
    "jogging": "Jogging",
    "hall": "Hall",
    "parking": "Parking",
    "power": "Power",
    "lift": "Lifts",
    "rainwater": "Rainwater",
    "pet": "Pets",
    "other": "Amenity",
}

_LINK_LABEL = {
    "highway": "Expressway",
    "metro": "Metro",
    "airport": "Airport",
}

_NEAR_LABEL = {
    "school": "School",
    "hospital": "Hospital",
    "mall": "Mall",
}


def money(amount):
    amount = Decimal(amount)
    if amount >= Decimal("10000000"):
        crore = amount / Decimal("10000000")
        text = f"{crore:.2f}".rstrip("0").rstrip(".")
        return f"₹ {text} Cr"
    if amount >= Decimal("100000"):
        lakh = amount / Decimal("100000")
        text = f"{lakh:.2f}".rstrip("0").rstrip(".")
        return f"₹ {text} L"
    return f"₹ {amount:,.0f}"


def area_span(low, high=None):
    if low is None:
        return ""
    low = Decimal(low)
    if low <= 0:
        return ""
    start = f"{int(low):,}"
    if high is not None and Decimal(high) > low:
        return f"{start} – {int(Decimal(high)):,} sq.ft."
    return f"{start} sq.ft."


def _rate(value):
    if value is None:
        return ""
    return f"₹ {Decimal(value):,.0f} / sq.ft."


DESIGN_COMPARE = [
    {
        "slug": "ace-arte",
        "name": "ACE Arte",
        "place": "Sector 150, Noida",
        "badge": "Premium",
        "tone": "premium",
        "static_image": "realty/img/sector/home-1.webp",
        "price": "₹1.69 Cr",
        "rate": "₹ 10,500 / sq.ft.",
        "bhk": "3, 4 BHK Apartments",
        "super": "2,030 – 4,100 sq.ft.",
        "carpet": "1,220 – 2,800 sq.ft.",
        "status": "Under Construction",
        "possession": "Dec 2028",
        "rera": "UPRERAPRJ4512",
        "lat": 28.4216,
        "lon": 77.4862,
        "pin": {"left": "47%", "top": "30%", "color": "#2F6FED"},
        "amenities": [
            {"kind": "clubhouse", "label": "Clubhouse"},
            {"kind": "pool", "label": "Pool"},
            {"kind": "gym", "label": "Gym"},
            {"kind": "kids", "label": "Kids Area"},
        ],
        "more": [{"kind": "other", "label": name} for name in _EXTRA[:12]],
        "links": [
            {"kind": "highway", "label": "Expressway", "note": "2 mins"},
            {"kind": "metro", "label": "Metro", "note": "10 mins"},
            {"kind": "airport", "label": "Airport", "note": "45 mins"},
        ],
        "nearby": [
            {"kind": "school", "label": "School", "note": ""},
            {"kind": "hospital", "label": "Hospital", "note": ""},
            {"kind": "mall", "label": "Mall", "note": ""},
        ],
    },
    {
        "slug": "ats-picturesque-reprieves",
        "name": "ATS Picturesque Reprieves",
        "place": "Sector 150, Noida",
        "badge": "New Launch",
        "tone": "new",
        "static_image": "realty/img/sector/home-2.webp",
        "price": "₹1.85 Cr",
        "rate": "₹ 11,200 / sq.ft.",
        "bhk": "3, 4 BHK Apartments",
        "super": "1,850 – 3,200 sq.ft.",
        "carpet": "1,200 – 2,400 sq.ft.",
        "status": "New Launch",
        "possession": "Dec 2029",
        "rera": "UPRERAPRJ7823",
        "lat": 28.4184,
        "lon": 77.4721,
        "pin": {"left": "24%", "top": "40%", "color": "#16A34A"},
        "amenities": [
            {"kind": "clubhouse", "label": "Clubhouse"},
            {"kind": "sports", "label": "Sports"},
            {"kind": "garden", "label": "Garden"},
            {"kind": "security", "label": "Security"},
        ],
        "more": [{"kind": "other", "label": name} for name in _EXTRA[:14]],
        "links": [
            {"kind": "highway", "label": "Expressway", "note": "5 mins"},
            {"kind": "metro", "label": "Metro", "note": "15 mins"},
            {"kind": "airport", "label": "Airport", "note": "40 mins"},
        ],
        "nearby": [
            {"kind": "school", "label": "School", "note": ""},
            {"kind": "hospital", "label": "Hospital", "note": ""},
            {"kind": "mall", "label": "Mall", "note": ""},
        ],
    },
    {
        "slug": "godrej-tropical-isle",
        "name": "Godrej Tropical Isle",
        "place": "Sector 146, Noida",
        "badge": "Ready to Move",
        "tone": "ready",
        "static_image": "realty/img/sector/home-3.webp",
        "price": "₹1.72 Cr",
        "rate": "₹ 10,800 / sq.ft.",
        "bhk": "3, 4 BHK Apartments",
        "super": "1,800 – 3,050 sq.ft.",
        "carpet": "1,150 – 2,350 sq.ft.",
        "status": "Ready to Move",
        "possession": "Dec 2024",
        "rera": "UPRERAPRJ6678",
        "lat": 28.4128,
        "lon": 77.4794,
        "pin": {"left": "44%", "top": "62%", "color": "#EA580C"},
        "amenities": [
            {"kind": "clubhouse", "label": "Clubhouse"},
            {"kind": "pool", "label": "Pool"},
            {"kind": "garden", "label": "Green Area"},
            {"kind": "hall", "label": "Multipurpose"},
        ],
        "more": [{"kind": "other", "label": name} for name in _EXTRA[:10]],
        "links": [
            {"kind": "highway", "label": "Expressway", "note": "3 mins"},
            {"kind": "metro", "label": "Metro", "note": "15 mins"},
            {"kind": "airport", "label": "Airport", "note": "38 mins"},
        ],
        "nearby": [
            {"kind": "school", "label": "School", "note": ""},
            {"kind": "hospital", "label": "Hospital", "note": ""},
            {"kind": "mall", "label": "Mall", "note": ""},
        ],
    },
    {
        "slug": "mahagun-medalleo",
        "name": "Mahagun Medalleo",
        "place": "Sector 150, Noida",
        "badge": "Luxury",
        "tone": "luxury",
        "static_image": "realty/img/sector/home-4.webp",
        "price": "₹1.95 Cr",
        "rate": "₹ 11,800 / sq.ft.",
        "bhk": "3, 4 BHK Apartments",
        "super": "2,050 – 4,300 sq.ft.",
        "carpet": "1,400 – 2,900 sq.ft.",
        "status": "Under Construction",
        "possession": "Dec 2027",
        "rera": "UPRERAPRJ3345",
        "lat": 28.4198,
        "lon": 77.4946,
        "pin": {"left": "74%", "top": "46%", "color": "#7C3AED"},
        "amenities": [
            {"kind": "clubhouse", "label": "Clubhouse"},
            {"kind": "gym", "label": "Gym"},
            {"kind": "jogging", "label": "Jogging"},
            {"kind": "kids", "label": "Kids Area"},
        ],
        "more": [{"kind": "other", "label": name} for name in _EXTRA[:16]],
        "links": [
            {"kind": "highway", "label": "Expressway", "note": "2 mins"},
            {"kind": "metro", "label": "Metro", "note": "10 mins"},
            {"kind": "airport", "label": "Airport", "note": "35 mins"},
        ],
        "nearby": [
            {"kind": "school", "label": "School", "note": ""},
            {"kind": "hospital", "label": "Hospital", "note": ""},
            {"kind": "mall", "label": "Mall", "note": ""},
        ],
    },
]


def design_by_slug():
    return {item["slug"]: item for item in DESIGN_COMPARE}


def blank_column():
    return {
        "pk": None,
        "slug": "",
        "name": "",
        "place": "",
        "badge": "",
        "tone": "premium",
        "static_image": "",
        "image": None,
        "url": "",
        "price": "",
        "rate": "",
        "payment": "",
        "booking": "",
        "maintenance": "",
        "bhk": "",
        "property_type": "",
        "floor": "",
        "facing": "",
        "super": "",
        "carpet": "",
        "status": "",
        "possession": "",
        "rera": "",
        "land": "",
        "towers": "",
        "units": "",
        "plans": [],
        "amenities": [],
        "more": [],
        "links": [],
        "nearby": [],
        "pin": None,
        "lat": None,
        "lon": None,
        "real": False,
        "remove_url": "",
    }


def design_column(source):
    column = blank_column()
    column.update(source)
    column["plans"] = [{"title": source["bhk"], "image": "", "sample": True}]
    column["url"] = reverse("listing") + "?q=" + source["name"]
    column["real"] = False
    return column


def public_compare_queryset():
    return (
        Project.objects.public()
        .select_related("builder", "location")
        .prefetch_related(
            "gallery",
            "floor_plans",
            "project_amenities",
            Prefetch("towers", queryset=Tower.objects.filter(is_published=True)),
            Prefetch("location__amenities", queryset=LocationAmenity.objects.filter(is_published=True)),
        )
    )


def column_from_project(project):
    column = blank_column()
    column["pk"] = project.pk
    column["slug"] = project.slug
    column["name"] = project.name
    column["place"] = f"{project.location.name}, {project.location.city}"
    column["badge"] = project.get_status_display()
    column["tone"] = {"new": "new", "ready": "ready"}.get(project.status, "premium")
    column["image"] = project.image if project.image else None
    if column["image"] is None:
        gallery = list(project.gallery.all())
        if gallery:
            column["image"] = gallery[0].image
    column["url"] = reverse("project_page", kwargs={"slug": project.slug})
    if project.price_from and project.price_from > 0:
        column["price"] = money(project.price_from)
    column["rate"] = _rate(project.price_per_sqft)
    column["bhk"] = project.bhk
    column["property_type"] = project.get_property_type_display()
    column["floor"] = project.floor
    column["facing"] = project.get_facing_display() if project.facing else ""
    column["super"] = area_span(project.area_sqft, project.area_max_sqft)
    column["carpet"] = area_span(project.carpet_area_sqft, project.carpet_area_max_sqft)
    column["status"] = project.get_status_display()
    column["possession"] = project.possession_label or ""
    column["rera"] = (project.rera_number or "").strip()
    column["land"] = project.land_area
    towers = list(project.towers.all())
    if towers:
        column["towers"] = str(len(towers))
    unit_values = [tower.total_units for tower in towers if tower.total_units]
    if unit_values:
        column["units"] = f"{sum(unit_values):,}"
    plans = []
    for plan in project.floor_plans.all():
        plans.append({
            "title": plan.title or plan.configuration,
            "image": plan.image.url if plan.image else "",
            "sample": False,
            "super": area_span(plan.super_area_sqft),
            "carpet": area_span(plan.carpet_area_sqft),
        })
    column["plans"] = plans
    amenities = []
    for amenity in project.project_amenities.all():
        amenities.append({
            "kind": amenity.kind if amenity.kind in _AMENITY_LABEL else "other",
            "label": amenity.label,
        })
    column["amenities"] = amenities[:4]
    column["more"] = amenities[4:]
    links = []
    nearby = []
    for place in project.location.amenities.all():
        item = {"kind": place.category, "label": place.name, "note": place.distance_note}
        if place.category in _LINK_LABEL:
            item["label"] = _LINK_LABEL[place.category]
            if place.distance_note:
                item["note"] = place.distance_note
            links.append(item)
        elif place.category in _NEAR_LABEL:
            item["kind"] = place.category
            nearby.append(item)
    column["links"] = links[:3]
    column["nearby"] = nearby[:4]
    if project.has_coordinates:
        column["lat"] = float(project.latitude)
        column["lon"] = float(project.longitude)
    column["real"] = True
    return column


def search_design(query):
    needle = query.lower()
    matches = []
    for item in DESIGN_COMPARE:
        hay = f"{item['name']} {item['place']} {item.get('rera', '')}".lower()
        if needle in hay:
            matches.append({
                "slug": item["slug"],
                "name": item["name"],
                "place": item["place"],
                "rera": item.get("rera", ""),
            })
    return matches
