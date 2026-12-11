"""Live integration checks for the System Check page.

Every result comes from a real query or request. Write checks run inside a
transaction that is always rolled back, so nothing is stored.
"""

import time
import uuid
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.db import DEFAULT_DB_ALIAS, connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import Count
from django.db.models.functions import Lower
from django.template.loader import get_template
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from realty.forms import LeadForm
from realty.models import Builder, FloorPlan, Lead, Location, Project, ProjectImage

from .access import assignable_users, leads_for
from .intake import pick_agent
from .models import SiteVisit
from .roles import MANAGER, ROLE_PERMISSIONS, SALES_AGENT, SUPER_ADMIN

PASS, WARN, FAIL = "pass", "warning", "fail"
LIST_LIMIT = 8


@dataclass
class Result:
    key: str
    title: str
    status: str
    summary: str
    items: list = field(default_factory=list)
    ms: int = 0


class _Rollback(Exception):
    pass


def _timed(fn):
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            result = fn(*args, **kwargs)
        except Exception as exc:  # a broken check must report itself, not crash the page
            result = Result(fn.__name__.removeprefix("check_"), fn.__doc__.strip().splitlines()[0], FAIL,
                            f"The check itself failed: {exc.__class__.__name__}.")
        result.ms = round((time.perf_counter() - start) * 1000)
        return result
    wrapper.__name__ = fn.__name__
    return wrapper


def _project_item(project, note=""):
    return {"label": project.name, "note": note, "url": reverse("crm:project_edit", args=[project.slug])}


@_timed
def check_database():
    """Database connectivity"""
    conn = connections[DEFAULT_DB_ALIAS]
    conn.ensure_connection()
    with conn.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
    plan = MigrationExecutor(conn).migration_plan(MigrationExecutor(conn).loader.graph.leaf_nodes())
    if plan:
        return Result("database", "Database connectivity", WARN,
                      f"Connected to {conn.vendor}, but {len(plan)} migration(s) are not applied. Run manage.py migrate.",
                      [{"label": f"{m.app_label}.{m.name}", "note": "pending"} for m, _ in plan[:LIST_LIMIT]])
    return Result("database", "Database connectivity", PASS, f"Connected to {conn.vendor}. All migrations are applied.")


@_timed
def check_published_count():
    """Published properties"""
    counts = dict(Project.objects.values_list("publication_status").annotate(n=Count("pk")))
    live = counts.get(Project.PUBLISHED, 0)
    detail = ", ".join(f"{label}: {counts.get(key, 0)}" for key, label in Project.PUBLICATION)
    if not live:
        return Result("published", "Published properties", WARN, f"No property is live on the website yet. {detail}.")
    return Result("published", "Published properties", PASS, f"{live} propert{'ies are' if live != 1 else 'y is'} live. {detail}.")


@_timed
def check_required_fields():
    """Missing required property fields"""
    live, drafts = [], []
    for project in Project.objects.exclude(publication_status=Project.ARCHIVED).prefetch_related("gallery"):
        missing = project.publish_blockers()
        if missing:
            (live if project.publication_status == Project.PUBLISHED else drafts).append(_project_item(project, ", ".join(missing)))
    if live:
        return Result("fields", "Missing required property fields", FAIL,
                      f"{len(live)} live propert{'ies are' if len(live) != 1 else 'y is'} incomplete.", live[:LIST_LIMIT])
    if drafts:
        return Result("fields", "Missing required property fields", WARN,
                      f"All live listings are complete. {len(drafts)} draft(s) still need details before publishing.", drafts[:LIST_LIMIT])
    return Result("fields", "Missing required property fields", PASS, "Every property has the details needed to publish.")


@_timed
def check_images():
    """Broken image references"""
    broken, checked = [], 0
    sources = [
        (Project.objects.exclude(image=""), "image", lambda o: (o.name, reverse("crm:project_edit", args=[o.slug]), "Cover image")),
        (Project.objects.exclude(brochure=""), "brochure", lambda o: (o.name, reverse("crm:project_edit", args=[o.slug]), "Brochure")),
        (ProjectImage.objects.select_related("project"), "image",
         lambda o: (o.project.name, reverse("crm:project_edit", args=[o.project.slug]), "Gallery image")),
        (FloorPlan.objects.exclude(image="").select_related("project"), "image",
         lambda o: (o.project.name, reverse("crm:project_edit", args=[o.project.slug]), f"Floor plan {o.title or o.configuration}")),
        (Builder.objects.exclude(logo=""), "logo", lambda o: (o.name, reverse("crm:builder_edit", args=[o.slug]), "Builder logo")),
        (Location.objects.exclude(image=""), "image", lambda o: (o.name, reverse("crm:location_edit", args=[o.slug]), "Location image")),
    ]
    for queryset, attr, describe in sources:
        for obj in queryset:
            file = getattr(obj, attr)
            checked += 1
            if not file.storage.exists(file.name):
                label, url, kind = describe(obj)
                broken.append({"label": label, "note": f"{kind} file is missing", "url": url})
    if broken:
        return Result("images", "Broken image references", FAIL, f"{len(broken)} of {checked} file reference(s) point to missing files.", broken[:LIST_LIMIT])
    return Result("images", "Broken image references", PASS, f"All {checked} stored file reference(s) exist.")


@_timed
def check_floor_plans():
    """Missing floor plans"""
    residential = Project.objects.filter(publication_status=Project.PUBLISHED, property_type__in=Project.RESIDENTIAL_TYPES)
    missing = residential.annotate(n=Count("floor_plans")).filter(n=0)
    items = [_project_item(p, "no floor plan") for p in missing[:LIST_LIMIT]]
    total = missing.count()
    if total:
        return Result("floorplans", "Missing floor plans", WARN,
                      f"{total} live residential propert{'ies have' if total != 1 else 'y has'} no floor plan. The page shows “Floor plan on request”.", items)
    return Result("floorplans", "Missing floor plans", PASS, "Every live residential property has at least one floor plan.")


@_timed
def check_slugs():
    """Duplicate slug conflicts"""
    dupes = list(Project.objects.annotate(s=Lower("slug")).values("s").annotate(n=Count("pk")).filter(n__gt=1))
    empty = Project.objects.filter(slug="").count()
    if dupes or empty:
        items = [{"label": d["s"], "note": f"used by {d['n']} properties (case-insensitive)"} for d in dupes[:LIST_LIMIT]]
        if empty:
            items.append({"label": "(blank)", "note": f"{empty} propert{'ies have' if empty != 1 else 'y has'} no slug"})
        return Result("slugs", "Duplicate slug conflicts", FAIL, "Some property URLs clash or are blank.", items)
    return Result("slugs", "Duplicate slug conflicts", PASS, f"All {Project.objects.count()} property URLs are unique.")


@_timed
def check_enquiry(host):
    """Enquiry form integration"""
    problems = []
    url = reverse("inquiry")
    if "django.middleware.csrf.CsrfViewMiddleware" not in settings.MIDDLEWARE:
        problems.append("CSRF middleware is not enabled")
    source = get_template("realty/detail.html").template.source
    if 'name="company_website"' not in source:
        problems.append("Spam trap field is missing from the property page form")
    if not LeadForm(data={"name": "Check", "phone": "9876543210", "consent": "on"}).is_valid():
        problems.append("A valid enquiry was rejected by the form")
    if LeadForm(data={"name": "", "phone": "123"}).is_valid():
        problems.append("An invalid enquiry was accepted")
    probe = f"diag:{uuid.uuid4().hex}"
    cache.set(probe, 1, 30)
    if cache.get(probe) != 1:
        problems.append("Cache used for rate limiting is not working")
    cache.delete(probe)

    before = Lead.objects.count()
    strict = Client(enforce_csrf_checks=True, HTTP_HOST=host)
    if strict.post(url, {"name": "x"}).status_code != 403:
        problems.append("Enquiries without a CSRF token are not rejected")
    trap = Client(HTTP_HOST=host).post(url, {"name": "Bot", "phone": "9876543210", "consent": "on", "company_website": "x"},
                                       HTTP_X_REQUESTED_WITH="XMLHttpRequest")
    if trap.status_code != 200 or Lead.objects.count() != before:
        problems.append("Spam trap submission was not silently discarded")
    if problems:
        return Result("enquiry", "Enquiry form integration", FAIL, "; ".join(problems) + ".")
    return Result("enquiry", "Enquiry form integration", PASS,
                  "Form validation, CSRF rejection, spam trap and rate-limit cache all work. No lead was stored.")


@_timed
def check_lead_creation():
    """CRM lead creation"""
    project = Project.objects.filter(publication_status=Project.PUBLISHED).first()
    try:
        with transaction.atomic():
            lead = Lead.objects.create(name="System check", phone="9000000000", project=project, source="System check", consent=True)
            stored = Lead.objects.filter(pk=lead.pk, project=project).exists()
            raise _Rollback(stored)
    except _Rollback as rollback:
        stored = rollback.args[0]
    leftover = Lead.objects.filter(source="System check", phone="9000000000").exists()
    if not stored:
        return Result("leads", "CRM lead creation", FAIL, "A test lead could not be written to the database.")
    if leftover:
        return Result("leads", "CRM lead creation", FAIL, "The test lead was not rolled back.")
    target = f" linked to “{project.name}”" if project else " (no live property to link)"
    return Result("leads", "CRM lead creation", PASS, f"A lead{target} was created and rolled back.")


@_timed
def check_assignment():
    """Agent assignment"""
    pool = list(assignable_users())
    agents = [u for u in pool if u.groups.filter(name=SALES_AGENT).exists()]
    picked = pick_agent()
    unassigned = Lead.objects.filter(archived_at__isnull=True, assigned_to__isnull=True).exclude(stage__in=Lead.CLOSED_STAGES).count()
    items = [{"label": u.get_full_name() or u.username, "note": "next in line" if picked and u.pk == picked.pk else "sales agent"} for u in agents[:LIST_LIMIT]]
    if not pool:
        return Result("assignment", "Agent assignment", FAIL, "No active staff member can own leads. Add a Sales Agent or Manager.")
    if not agents:
        return Result("assignment", "Agent assignment", WARN,
                      f"No active Sales Agent, so new enquiries stay unassigned for managers. {unassigned} open lead(s) unassigned.")
    if not getattr(settings, "CRM_AUTO_ASSIGN_LEADS", True):
        return Result("assignment", "Agent assignment", WARN, "Automatic assignment is turned off (CRM_AUTO_ASSIGN_LEADS).", items)
    status = WARN if unassigned else PASS
    return Result("assignment", "Agent assignment", status,
                  f"{len(agents)} sales agent(s) in rotation; next enquiry goes to {picked.get_full_name() or picked.username}. "
                  f"{unassigned} open lead(s) unassigned.", items)


@_timed
def check_site_visits():
    """Site visit workflow"""
    now = timezone.now()
    lead = Lead.objects.filter(archived_at__isnull=True).first()
    ok = None
    if lead:
        try:
            with transaction.atomic():
                visit = SiteVisit.objects.create(lead=lead, project=lead.project, scheduled_at=now + timedelta(days=1))
                visit.status = "completed"
                visit.save(update_fields=["status"])
                raise _Rollback(SiteVisit.objects.filter(pk=visit.pk, status="completed").exists())
        except _Rollback as rollback:
            ok = rollback.args[0]
    stale = SiteVisit.objects.filter(status__in=SiteVisit.OPEN_STATUSES, scheduled_at__lt=now - timedelta(hours=2), lead__archived_at__isnull=True)
    stale_count = stale.count()
    items = [{"label": v.lead.name, "note": f"still open since {timezone.localtime(v.scheduled_at):%d %b, %I:%M %p}",
              "url": reverse("crm:visit_edit", args=[v.pk])} for v in stale.select_related("lead")[:LIST_LIMIT]]
    if ok is False:
        return Result("visits", "Site visit workflow", FAIL, "A test visit could not be scheduled and completed.")
    probe = "Scheduling and completing a test visit works (rolled back)." if ok else "No lead exists yet, so the write test was skipped."
    if stale_count:
        return Result("visits", "Site visit workflow", WARN, f"{probe} {stale_count} past visit(s) were never marked done.", items)
    return Result("visits", "Site visit workflow", PASS if ok else WARN, f"{probe} No overdue visits.")


@_timed
def check_permissions(host):
    """Permission checks"""
    problems, warnings = [], []
    for role, perms in ROLE_PERMISSIONS.items():
        if role == SUPER_ADMIN:
            continue
        group = Group.objects.filter(name=role).first()
        if not group:
            problems.append(f"Role group “{role}” is missing")
            continue
        have = {f"{p.content_type.app_label}.{p.codename}" for p in group.permissions.select_related("content_type")}
        if have != set(perms):
            problems.append(f"“{role}” permissions differ from the definition ({len(have)} vs {len(perms)})")
    agent_group = Group.objects.filter(name=SALES_AGENT).first()
    for agent in agent_group.user_set.filter(is_active=True) if agent_group else []:
        if not agent.has_perm("realty.view_all_leads") and leads_for(agent).exclude(assigned_to=agent).exists():
            problems.append(f"{agent.username} can see leads owned by someone else")
    if not Group.objects.filter(name=MANAGER, user__is_active=True).exists():
        warnings.append("no active Manager can approve properties besides superusers")
    if Client(HTTP_HOST=host).get(reverse("crm:dashboard")).status_code != 302:
        problems.append("The dashboard does not redirect signed-out visitors to the login page")
    if settings.DEBUG:
        warnings.append("DEBUG is on (turn it off in production)")
    if problems:
        return Result("permissions", "Permission checks", FAIL, "; ".join(problems) + ".")
    if warnings:
        return Result("permissions", "Permission checks", WARN, "Roles and lead visibility are correct, but " + "; ".join(warnings) + ".")
    return Result("permissions", "Permission checks", PASS, "Role permissions match, agents only see their own leads, and signed-out visitors are blocked.")


@_timed
def check_followups():
    """Overdue follow-ups"""
    overdue = Lead.objects.filter(archived_at__isnull=True, follow_up_at__lt=timezone.now()).exclude(stage__in=Lead.CLOSED_STAGES)
    count = overdue.count()
    items = [{"label": lead.name, "note": f"due {timezone.localtime(lead.follow_up_at):%d %b}", "url": reverse("crm:lead_detail", args=[lead.pk])}
             for lead in overdue.order_by("follow_up_at")[:LIST_LIMIT]]
    if count:
        return Result("followups", "Overdue follow-ups", WARN, f"{count} open lead(s) have a follow-up date in the past.", items)
    return Result("followups", "Overdue follow-ups", PASS, "No follow-ups are overdue.")


def run_all(host, include_writes=False):
    results = [
        check_database(),
        check_published_count(),
        check_required_fields(),
        check_images(),
        check_floor_plans(),
        check_slugs(),
        check_enquiry(host),
        check_assignment(),
        check_permissions(host),
        check_followups(),
    ]
    if include_writes:
        results.insert(7, check_lead_creation())
        results.insert(9, check_site_visits())
    return results
