from django.db.models import Count, Q
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.text import slugify

from realty.models import Project

from .access import can_access_dashboard, leads_for, tasks_for, visits_for
from .models import SiteVisit
from .notifications import unread_count
from .roles import primary_role

LEAD_STAGE_QUERIES = (
    "stage=new",
    "stage=contacted",
    "stage=won",
    "stage=lost",
)

NAV_GROUPS = [
    {
        "heading": None,
        "icon": None,
        "items": [
            {"label": "Dashboard", "icon": "grid", "route": "crm:dashboard", "exact": True},
        ],
    },
    {
        "heading": "Properties",
        "icon": "home",
        "items": [
            {"label": "All Properties", "icon": "home", "route": "crm:project_list", "perm": "realty.view_project",
             "match": "/dashboard/projects/", "not_match": "/dashboard/projects/new/",
             "unless_query": ("status=published", "status=pending"), "count": "pending"},
            {"label": "Add Property", "icon": "plus", "route": "crm:project_create", "perm": "realty.add_project"},
            {"label": "Property Images", "icon": "image", "route": "crm:media_library", "perm": "realty.view_article"},
            {"label": "Floor Plans", "icon": "grid", "route": "crm:inventory", "perm": "realty.view_project"},
            {"label": "Amenities", "icon": "check-circle", "route": "crm:amenity_list", "perm": "realty.view_amenitycatalog"},
            {"label": "Projects", "icon": "building", "route": "crm:project_list", "query": "status=published", "perm": "realty.view_project"},
            {"label": "Builders", "icon": "briefcase", "route": "crm:builder_list", "perm": "realty.view_builder"},
            {"label": "Locations", "icon": "pin", "route": "crm:location_list", "perm": "realty.view_location"},
        ],
    },
    {
        "heading": "CRM and Leads",
        "icon": "users",
        "items": [
            {"label": "All Leads", "icon": "users", "route": "crm:lead_list", "perm": "realty.view_lead",
             "match": "/dashboard/leads/", "not_match": "/dashboard/leads/pipeline/",
             "unless_query": LEAD_STAGE_QUERIES, "count": "leads"},
            {"label": "New Leads", "icon": "inbox", "route": "crm:lead_list", "query": "stage=new",
             "perm": "realty.view_lead", "count": "new"},
            {"label": "Contacted", "icon": "phone", "route": "crm:lead_list", "query": "stage=contacted",
             "perm": "realty.view_lead", "count": "contacted"},
            {"label": "Site Visit", "icon": "calendar", "route": "crm:visit_list", "perm": "crm.view_sitevisit",
             "count": "visits"},
            {"label": "Converted", "icon": "check-circle", "route": "crm:lead_list", "query": "stage=won",
             "perm": "realty.view_lead", "count": "converted"},
            {"label": "Not Interested", "icon": "x-circle", "route": "crm:lead_list", "query": "stage=lost",
             "perm": "realty.view_lead", "count": "lost"},
            {"label": "Follow-up Tasks", "icon": "clock", "route": "crm:task_list", "perm": "crm.view_followuptask",
             "count": "tasks"},
            {"label": "CRM Pipeline", "icon": "kanban", "route": "crm:lead_pipeline", "perm": "realty.view_lead"},
        ],
    },
    {
        "heading": "Insights and Blogs",
        "icon": "file",
        "items": [
            {"label": "Blogs", "icon": "file", "route": "crm:article_list", "query": "kind=blogs", "perm": "realty.view_article"},
            {"label": "Add Blog", "icon": "plus", "route": "crm:article_create", "perm": "realty.add_article"},
            {"label": "Categories", "icon": "file", "route": "crm:insight_category_list", "perm": "realty.view_article"},
            {"label": "Add Category", "icon": "plus", "route": "crm:insight_category_create", "perm": "realty.add_article"},
            {"label": "Web Stories", "icon": "book", "route": "crm:article_list", "query": "kind=stories", "perm": "realty.view_article"},
            {"label": "Add Web Story", "icon": "plus", "route": "crm:story_create", "perm": "realty.add_article"},
            {"label": "Media Library", "icon": "image", "route": "crm:media_library", "perm": "realty.view_article"},
            {"label": "Testimonials", "icon": "star", "route": "crm:testimonial_list", "perm": "realty.view_testimonial"},
            {"label": "SEO Manager", "icon": "search", "route": "crm:seo_manager", "perms_any": ["realty.view_project", "realty.view_article"]},
            {"label": "Global SEO Settings", "icon": "search", "route": "crm:global_seo_settings", "perm": "realty.change_sitesetting"},
        ],
    },
    {
        "heading": "Analytics",
        "icon": "bar",
        "items": [
            {"label": "Reports", "icon": "bar", "route": "crm:reports", "perm": "crm.view_reports"},
            {"label": "Automation", "icon": "activity", "route": "crm:automation_log", "perm": "crm.view_automationevent"},
            {"label": "Activity", "icon": "activity", "route": "crm:activity"},
        ],
    },
    {
        "heading": "Users and Settings",
        "icon": "shield",
        "items": [
            {"label": "Team and Roles", "icon": "shield", "route": "crm:team", "perm": "auth.view_user"},
            {"label": "Website pages", "icon": "home", "route": "crm:website_content", "perms_any": ["realty.change_sitesetting", "realty.change_companypage"]},
            {"label": "Security Log", "icon": "lock", "route": "crm:audit_log", "perm": "crm.view_security_log"},
            {"label": "System Check", "icon": "activity", "route": "crm:system_check", "superuser": True},
            {"label": "My Security", "icon": "key", "route": "crm:account_security"},
        ],
    },
]


def _nav_counts(user):
    counts = {}
    if user.has_perm("realty.view_lead"):
        totals = leads_for(user).aggregate(
            leads=Count("pk"),
            new=Count("pk", filter=Q(stage="new")),
            contacted=Count("pk", filter=Q(stage="contacted")),
            converted=Count("pk", filter=Q(stage="won")),
            lost=Count("pk", filter=Q(stage="lost")),
        )
        counts.update(totals)
    if user.has_perm("crm.view_sitevisit"):
        counts["visits"] = visits_for(user).filter(status__in=SiteVisit.OPEN_STATUSES, scheduled_at__gte=timezone.now()).count()
    if user.has_perm("crm.view_followuptask"):
        counts["tasks"] = tasks_for(user).filter(status="open", due_at__lt=timezone.now()).count()
    if user.has_perm("realty.view_project"):
        counts["pending"] = Project.objects.filter(publication_status=Project.PENDING).count()
    return counts


def _allowed(user, item):
    if item.get("superuser") and not user.is_superuser:
        return False
    if "perm" in item and not user.has_perm(item["perm"]):
        return False
    if "perms_any" in item and not any(user.has_perm(p) for p in item["perms_any"]):
        return False
    return True


def _is_active(request, item, url):
    path = request.path
    query = request.META.get("QUERY_STRING", "")
    if item.get("exact"):
        return path == url
    if item.get("query"):
        return path == url.split("?")[0] and item["query"] in query
    match = item.get("match", url.split("?")[0])
    if item.get("not_match") and path.startswith(item["not_match"]):
        return False
    if any(q in query for q in item.get("unless_query", ())):
        return False
    if item.get("route") == "crm:reports":
        return path.startswith("/dashboard/reports/")
    return path.startswith(match)


def _decorate(request, user, counts, item):
    if not _allowed(user, item):
        return None
    try:
        url = item.get("href") or reverse(item["route"])
    except NoReverseMatch:
        return None
    if item.get("query"):
        url = f"{url}?{item['query']}"
    return {
        **item,
        "url": url,
        "active": _is_active(request, item, url) if "route" in item or item.get("href") else False,
        "badge": counts.get(item.get("count"), 0),
    }


def dashboard_chrome(request):
    if not request.path.startswith("/dashboard/"):
        return {}
    user = getattr(request, "user", None)
    if not user or not can_access_dashboard(user):
        return {}
    counts = _nav_counts(user)
    groups = []
    for group in NAV_GROUPS:
        items = []
        for item in group["items"]:
            decorated = _decorate(request, user, counts, item)
            if decorated:
                items.append(decorated)
        if not items:
            continue
        heading = group.get("heading")
        groups.append({
            "heading": heading,
            "icon": group.get("icon"),
            "slug": slugify(heading) if heading else "main",
            "items": items,
            "active": any(item["active"] for item in items),
        })
    name = user.get_full_name() or user.get_username()
    initials = "".join(part[0] for part in name.split()[:2]).upper() or "U"
    return {
        "crm_nav": groups,
        "crm_unread": unread_count(user),
        "crm_role": primary_role(user),
        "crm_user_name": name,
        "crm_user_initials": initials,
    }
