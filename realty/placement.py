"""Canonical website placement for published projects.

One ``Project`` record can appear in several public surfaces. Placement rows
decide membership and editorial order; ``Project.objects.public()`` remains the
hard gate so draft / pending / archived never leak onto the site.
"""

from django.core.cache import cache
from django.db.models import Case, Count, F, Q, When

from .models import Project, ProjectPlacement, SiteSection

PLACEMENT_SECTIONS = [
    ("home_featured", "Featured Projects"),
    ("home_launches", "New Launch Projects"),
    ("home_catalog", "Catalog & shortlist swipe"),
    ("properties", "All Properties listing"),
    ("builder", "Builder profile page"),
    ("sector", "Location / sector page"),
]
PLACEMENT_HINTS = {
    "home_featured": "Homepage · Featured Projects strip",
    "home_launches": "Homepage · New Launch strip",
    "home_catalog": "Homepage · Browse the Catalog feed + swipe cards",
    "properties": "Public /properties/ page",
    "builder": "This builder’s public profile project list",
    "sector": "This location / sector page project list",
}
PLACEMENT_GROUPS = (
    ("Homepage", ("home_featured", "home_launches", "home_catalog")),
    ("Listings & profiles", ("properties", "builder", "sector")),
)
PLACEMENT_SECTION_KEYS = [key for key, _label in PLACEMENT_SECTIONS]
HOME_PROJECT_SECTION_KEYS = ("home_featured", "home_launches", "home_catalog")
DEFAULT_PRIORITY = 100

_CACHE_VERSION_KEY = "realty:placement:v"


def placement_cache_version():
    version = cache.get(_CACHE_VERSION_KEY)
    if version is None:
        cache.add(_CACHE_VERSION_KEY, 1, timeout=None)
        version = cache.get(_CACHE_VERSION_KEY) or 1
    return version


def bust_placement_cache():
    """Bump the shared version so placement id caches miss after edits."""
    try:
        cache.add(_CACHE_VERSION_KEY, 1, timeout=None)
        cache.incr(_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(_CACHE_VERSION_KEY, 1, timeout=None)


def default_placement_rows(project=None):
    """Defaults for a new (or unconfigured) project."""
    featured = bool(getattr(project, "featured", False)) if project is not None else False
    is_new = getattr(project, "status", "") == "new" if project is not None else False
    rows = []
    for index, (key, _label) in enumerate(PLACEMENT_SECTIONS):
        enabled = True
        priority = DEFAULT_PRIORITY + index
        if key == "home_featured":
            enabled = featured
            priority = 10 if featured else DEFAULT_PRIORITY
        elif key == "home_launches":
            enabled = is_new
            priority = 10 if is_new else DEFAULT_PRIORITY
        rows.append({"section": key, "is_enabled": enabled, "priority": priority})
    return rows


def ensure_placements(project):
    """Create missing placement rows without changing existing editor choices."""
    existing = set(project.placements.values_list("section", flat=True))
    created = [
        ProjectPlacement(project=project, **row)
        for row in default_placement_rows(project)
        if row["section"] not in existing
    ]
    if created:
        ProjectPlacement.objects.bulk_create(created)
    return project.placements.all()


def sync_placements(project, selected):
    """Upsert every known section from ``selected`` mapping; keep ``featured`` in sync."""
    selected = selected or {}
    defaults = {row["section"]: row for row in default_placement_rows(project)}
    kept = []
    for key, _label in PLACEMENT_SECTIONS:
        data = selected.get(key) or defaults[key]
        enabled = bool(data.get("is_enabled"))
        try:
            priority = int(data.get("priority", defaults[key]["priority"]))
        except (TypeError, ValueError):
            priority = defaults[key]["priority"]
        priority = max(0, min(priority, 9999))
        obj, _ = ProjectPlacement.objects.update_or_create(
            project=project,
            section=key,
            defaults={"is_enabled": enabled, "priority": priority},
        )
        kept.append(obj)
    featured_row = next((row for row in kept if row.section == "home_featured"), None)
    if featured_row is not None and project.featured != featured_row.is_enabled:
        Project.objects.filter(pk=project.pk).update(featured=featured_row.is_enabled)
        project.featured = featured_row.is_enabled
    bust_placement_cache()
    return kept


def read_placements_from_post(post):
    selected = {}
    for key, _label in PLACEMENT_SECTIONS:
        selected[key] = {
            "is_enabled": post.get(f"place_{key}") in ("on", "1", "true", "True"),
            "priority": post.get(f"place_{key}_priority", str(DEFAULT_PRIORITY)),
        }
    return selected


def placement_rows_for_form(project):
    """Rows for the dashboard Website Display Settings card."""
    by_section = {}
    if project is not None and project.pk:
        by_section = {row.section: row for row in project.placements.all()}
    labels = dict(PLACEMENT_SECTIONS)
    rows_by_key = {}
    for key in PLACEMENT_SECTION_KEYS:
        existing = by_section.get(key)
        if existing is not None:
            rows_by_key[key] = {
                "key": key,
                "label": labels[key],
                "hint": PLACEMENT_HINTS.get(key, ""),
                "is_enabled": existing.is_enabled,
                "priority": existing.priority,
            }
        else:
            defaults = next(r for r in default_placement_rows(project) if r["section"] == key)
            rows_by_key[key] = {
                "key": key,
                "label": labels[key],
                "hint": PLACEMENT_HINTS.get(key, ""),
                "is_enabled": defaults["is_enabled"],
                "priority": defaults["priority"],
            }
    groups = []
    for title, keys in PLACEMENT_GROUPS:
        groups.append({"title": title, "rows": [rows_by_key[key] for key in keys]})
    return groups


def _legacy_filter(section):
    if section == "home_featured":
        return Q(featured=True)
    if section == "home_launches":
        return Q(status="new")
    return Q()


def _ordered_ids(section, base):
    from django.db.models import Max

    version = placement_cache_version()
    # Fingerprint avoids stale locmem entries after TestCase DB rollback or project churn.
    bid = getattr(base, "_place_builder_id", None)
    lid = getattr(base, "_place_location_id", None)
    stats = base.aggregate(n=Count("pk"), touched=Max("updated_at"))
    touched = stats["touched"].isoformat() if stats["touched"] else "0"
    cache_key = f"realty:placeids:{version}:{section}:{bid or 0}:{lid or 0}:{stats['n']}:{touched}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    explicit = list(
        base.filter(placements__section=section, placements__is_enabled=True)
        .order_by("placements__priority", "-featured", "-updated_at", "pk")
        .values_list("pk", flat=True)
    )
    unconfigured = base.annotate(place_count=Count("placements")).filter(place_count=0)
    legacy_qs = unconfigured.filter(_legacy_filter(section))
    if section == "home_featured" and not explicit and not legacy_qs.exists():
        legacy_qs = unconfigured
    legacy = list(legacy_qs.order_by("-featured", "-updated_at", "pk").values_list("pk", flat=True))
    seen = set(explicit)
    ids = explicit + [pk for pk in legacy if pk not in seen]
    cache.set(cache_key, ids, 60)
    return ids


def projects_for_section_qs(section, *, builder=None, location=None):
    """QuerySet of public projects for one surface, ordered by placement priority."""
    if section not in PLACEMENT_SECTION_KEYS:
        return Project.objects.none()

    base = Project.objects.public().select_related("location", "builder")
    if builder is not None:
        base = base.filter(builder=builder)
        base._place_builder_id = getattr(builder, "pk", builder)
    if location is not None:
        base = base.filter(location=location)
        base._place_location_id = getattr(location, "pk", location)

    ids = _ordered_ids(section, base)
    if not ids:
        return base.none()
    preserved = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(ids)])
    return base.filter(pk__in=ids).annotate(place_priority=preserved).order_by("place_priority")


def projects_for_section(section, *, limit=None, builder=None, location=None):
    qs = projects_for_section_qs(section, builder=builder, location=location)
    if limit is not None:
        return list(qs[:limit])
    return list(qs)


def section_enabled(key, default=True):
    section = SiteSection.objects.filter(key=key).only("is_enabled").first()
    if section is None:
        return default
    return bool(section.is_enabled)
