from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from realty.models import Lead, Project

from .access import leads_for, visits_for
from .models import AuditLog, SiteVisit

PRESETS = {"7": 7, "30": 30, "90": 90}
STAGE_COLORS = {
    "new": "#2563EB",
    "contacted": "#7C3AED",
    "qualified": "#0EA5E9",
    "visit": "#F59E0B",
    "visit_done": "#10B981",
    "negotiation": "#EA580C",
    "won": "#D6B36A",
    "lost": "#94A3B8",
}
SOURCE_COLORS = ["#2563EB", "#7C3AED", "#10B981", "#F59E0B", "#EC4899", "#94A3B8"]
FUNNEL_STAGES = [
    ("new", "New Lead", "#3B82F6"),
    ("contacted", "Contacted", "#22C55E"),
    ("visit", "Showing Scheduled", "#F59E0B"),
    ("negotiation", "Offer Made", "#A855F7"),
    ("visit_done", "Under Contract", "#EF4444"),
    ("won", "Closed Won", "#14B8A6"),
]


@dataclass
class Period:
    start: date
    end: date
    preset: str

    @property
    def days(self):
        return (self.end - self.start).days + 1

    @property
    def start_dt(self):
        return timezone.make_aware(datetime.combine(self.start, time.min))

    @property
    def end_dt(self):
        return timezone.make_aware(datetime.combine(self.end + timedelta(days=1), time.min))

    @property
    def previous(self):
        prev_end = self.start - timedelta(days=1)
        return Period(prev_end - timedelta(days=self.days - 1), prev_end, "prev")


def _fmt_day(value):
    return f"{value.day} {value:%b}"


def period_label(period):
    if period.start.year == period.end.year:
        return f"{_fmt_day(period.start)} – {_fmt_day(period.end)} {period.end.year}"
    return f"{_fmt_day(period.start)} {period.start.year} – {_fmt_day(period.end)} {period.end.year}"


def period_from_request(request):
    today = timezone.localdate()
    preset = request.GET.get("range", "30")
    if preset == "custom":
        try:
            start = date.fromisoformat(request.GET.get("start", ""))
            end = date.fromisoformat(request.GET.get("end", ""))
        except ValueError:
            start = end = None
        if start and end and start <= end and (end - start).days <= 366:
            return Period(start, min(end, today), "custom")
        preset = "30"
    if preset == "month":
        return Period(today.replace(day=1), today, "month")
    days = PRESETS.get(preset, 30)
    return Period(today - timedelta(days=days - 1), today, preset if preset in PRESETS else "30")


def _in(period, field):
    return {f"{field}__gte": period.start_dt, f"{field}__lt": period.end_dt}


def delta(current, previous):
    if previous:
        change = round((current - previous) / previous * 100, 1)
        return {"pct": abs(change), "direction": "up" if change > 0 else "down" if change < 0 else "flat"}
    if current:
        return {"pct": None, "direction": "new"}
    return {"pct": None, "direction": "flat"}


def kpis(user, period):
    prev = period.previous
    leads = leads_for(user)
    visits = visits_for(user)
    cards = []
    current = previous = 0

    if user.has_perm("realty.view_lead"):
        current = leads.filter(**_in(period, "created_at")).count()
        previous = leads.filter(**_in(prev, "created_at")).count()
        cards.append({
            "key": "leads", "label": "New Leads", "icon": "users", "tone": "blue",
            "value": current, "delta": delta(current, previous), "url": "crm:lead_list",
        })

    if user.has_perm("crm.view_sitevisit"):
        visit_now = visits.filter(**_in(period, "scheduled_at")).exclude(status="cancelled").count()
        visit_prev = visits.filter(**_in(prev, "scheduled_at")).exclude(status="cancelled").count()
        cards.append({
            "key": "visits", "label": "Site Visits", "icon": "calendar", "tone": "green",
            "value": visit_now, "delta": delta(visit_now, visit_prev), "url": "crm:visit_list",
        })

    if user.has_perm("realty.view_project"):
        projects = Project.objects.filter(archived_at__isnull=True)
        now_count = projects.count()
        prev_count = projects.filter(created_at__lt=period.start_dt).count()
        cards.append({
            "key": "projects", "label": "Properties", "icon": "building", "tone": "violet",
            "value": now_count, "delta": delta(now_count, prev_count),
            "url": "crm:project_list",
        })
        published = projects.filter(is_published=True)
        pub_now = published.count()
        pub_prev = published.filter(created_at__lt=period.start_dt).count()
        cards.append({
            "key": "listings", "label": "Projects", "icon": "home", "tone": "amber",
            "value": pub_now, "delta": delta(pub_now, pub_prev),
            "url": "crm:project_list", "query": "status=published",
        })

    if user.has_perm("realty.view_lead"):
        won = leads.filter(stage="won", **_in(period, "stage_changed_at")).count()
        won_prev = leads.filter(stage="won", **_in(prev, "stage_changed_at")).count()
        cards.append({
            "key": "deals", "label": "Conversions", "icon": "handshake", "tone": "gold",
            "value": won, "delta": delta(won, won_prev), "url": "crm:customer_list",
        })
        total_enquiries = leads.filter(archived_at__isnull=True).count()
        cards.append({
            "key": "enquiries", "label": "Enquiries (Total)", "icon": "inbox", "tone": "sky",
            "value": total_enquiries, "delta": delta(current, previous), "url": "crm:lead_list",
        })
        open_qs = leads.filter(archived_at__isnull=True).exclude(stage__in=Lead.CLOSED_STAGES)
        open_now = open_qs.count()
        open_prev = leads.filter(archived_at__isnull=True).exclude(stage__in=Lead.CLOSED_STAGES).filter(
            created_at__lt=period.start_dt
        ).count()
        cards.append({
            "key": "contacts", "label": "Active Clients", "icon": "user-check", "tone": "teal",
            "value": open_now, "delta": delta(open_now, open_prev), "url": "crm:lead_list",
        })
        pipeline = leads.filter(archived_at__isnull=True).exclude(stage__in=Lead.CLOSED_STAGES).count()
        pipeline_prev = leads.filter(archived_at__isnull=True).exclude(stage__in=Lead.CLOSED_STAGES).filter(
            created_at__lt=period.start_dt
        ).count()
        cards.append({
            "key": "pipeline", "label": "Deals in Pipeline", "icon": "kanban", "tone": "amber",
            "value": pipeline, "delta": delta(pipeline, pipeline_prev), "url": "crm:lead_pipeline",
            "hidden": True,
        })
        rate = round(won / current * 100, 1) if current else None
        rate_prev = round(won_prev / previous * 100, 1) if previous else None
        cards.append({
            "key": "conversion", "label": "Conversion Rate", "icon": "chart", "tone": "orange",
            "value": rate, "suffix": "%",
            "point_delta": None if rate is None or rate_prev is None else round(rate - rate_prev, 1),
            "hint": "Deals closed ÷ leads in period", "hidden": True,
        })
    return cards


def lead_trend(user, period):
    rows = (
        leads_for(user)
        .filter(**_in(period, "created_at"))
        .annotate(day=TruncDate("created_at", tzinfo=timezone.get_current_timezone()))
        .values("day")
        .annotate(total=Count("id"))
    )
    counts = {row["day"]: row["total"] for row in rows}
    points = []
    day = period.start
    while day <= period.end:
        points.append({"date": day.isoformat(), "label": _fmt_day(day), "value": counts.get(day, 0)})
        day += timedelta(days=1)
    return points


def lead_sources(user, period):
    rows = (
        leads_for(user)
        .filter(**_in(period, "created_at"))
        .values("source")
        .annotate(total=Count("id"))
        .order_by("-total", "source")
    )
    rows = list(rows)
    total = sum(r["total"] for r in rows)
    top = rows[:5]
    other = sum(r["total"] for r in rows[5:])
    items = [{"label": r["source"] or "Unknown", "value": r["total"]} for r in top]
    if other:
        items.append({"label": "Others", "value": other})
    for index, item in enumerate(items):
        item["color"] = SOURCE_COLORS[index % len(SOURCE_COLORS)]
        item["pct"] = round(item["value"] / total * 100) if total else 0
    return {"total": total, "items": items}


def property_interest(user, period):
    rows = (
        leads_for(user)
        .filter(**_in(period, "created_at"))
        .exclude(project__isnull=True)
        .values("project__property_type")
        .annotate(total=Count("id"))
        .order_by("-total")
    )
    rows = list(rows)
    total = sum(r["total"] for r in rows)
    labels = dict(Project.PROPERTY_TYPES)
    items = []
    for index, row in enumerate(rows):
        key = row["project__property_type"] or "unknown"
        items.append({
            "label": labels.get(key, key.replace("_", " ").title()),
            "value": row["total"],
            "color": SOURCE_COLORS[index % len(SOURCE_COLORS)],
            "pct": round(row["total"] / total * 100) if total else 0,
        })
    return {"total": total, "items": items}


def lead_status(user, period):
    rows = leads_for(user).filter(**_in(period, "created_at")).values("stage").annotate(total=Count("id"))
    counts = {r["stage"]: r["total"] for r in rows}
    total = sum(counts.values())
    items = []
    for key, label in Lead.STAGES:
        value = counts.get(key, 0)
        items.append({
            "key": key, "label": label, "value": value, "color": STAGE_COLORS[key],
            "pct": round(value / total * 100) if total else 0,
        })
    return {"total": total, "items": items}


def recent_leads(user, limit=5):
    return leads_for(user).order_by("-created_at")[:limit]


def upcoming_visits(user, limit=5):
    return (
        visits_for(user)
        .filter(status__in=SiteVisit.OPEN_STATUSES, scheduled_at__gte=timezone.now() - timedelta(hours=2))
        .select_related("lead", "project", "project__location")
        .order_by("scheduled_at")[:limit]
    )


def top_projects(user, period, limit=5):
    if not user.has_perm("realty.view_lead"):
        return []
    lead_scope = leads_for(user).filter(**_in(period, "created_at"))
    rows = (
        lead_scope.exclude(project__isnull=True)
        .values("project")
        .annotate(
            leads=Count("id"),
            deals=Count("id", filter=Q(stage="won")),
        )
        .order_by("-leads")[:limit]
    )
    rows = list(rows)
    if not rows:
        return []
    projects = Project.objects.in_bulk([r["project"] for r in rows])
    visit_counts = dict(
        visits_for(user)
        .filter(project_id__in=projects.keys(), **_in(period, "scheduled_at"))
        .exclude(status="cancelled")
        .values_list("project")
        .annotate(total=Count("id"))
    )
    result = []
    for row in rows:
        project = projects.get(row["project"])
        if not project:
            continue
        if row["deals"]:
            badge, badge_tone = "Converted", "green"
        elif visit_counts.get(project.pk):
            badge, badge_tone = "Showing Scheduled", "blue"
        else:
            badge, badge_tone = "New Lead", "green"
        result.append({
            "project": project,
            "leads": row["leads"],
            "visits": visit_counts.get(project.pk, 0),
            "deals": row["deals"],
            "conversion": round(row["deals"] / row["leads"] * 100, 1) if row["leads"] else 0,
            "badge": badge,
            "badge_tone": badge_tone,
        })
    return result


def funnel(user, period):
    rows = (
        leads_for(user)
        .filter(archived_at__isnull=True, **_in(period, "created_at"))
        .exclude(stage="lost")
        .values("stage")
        .annotate(total=Count("id"))
    )
    counts = {key: 0 for key, _label, _color in FUNNEL_STAGES}
    for row in rows:
        stage = row["stage"]
        if stage == "qualified":
            counts["contacted"] += row["total"]
        elif stage in counts:
            counts[stage] += row["total"]
        else:
            counts["new"] += row["total"]
    total = sum(counts.values())
    keys = [key for key, _label, _color in FUNNEL_STAGES]
    items = []
    n = len(FUNNEL_STAGES)
    for index, (key, label, color) in enumerate(FUNNEL_STAGES):
        value = sum(counts[k] for k in keys[index:])
        width = 100 if n <= 1 else round(100 - (index / (n - 1)) * 42)
        items.append({
            "key": key, "label": label, "value": value, "color": color,
            "pct": round(value / total * 100, 1) if total else 0,
            "width": width,
        })
    won = counts["won"]
    conversion = round(won / total * 100, 1) if total else 0
    return {"total": total, "items": items, "conversion": conversion}


def dashboard_tasks(user, limit=6):
    items = []
    now = timezone.now()
    if user.has_perm("crm.view_sitevisit"):
        for visit in upcoming_visits(user, limit):
            local = timezone.localtime(visit.scheduled_at)
            when = "Today" if local.date() == timezone.localdate() else local.strftime("%d %b")
            items.append({
                "kind": "visit",
                "icon": "calendar",
                "tone": "blue",
                "title": "Property showing" if visit.project_id else "Site visit",
                "detail": visit.project.name if visit.project_id else visit.lead.name,
                "when": when,
                "time": local.strftime("%I:%M %p").lstrip("0"),
                "sort": visit.scheduled_at,
                "url_name": "crm:visit_edit",
                "pk": visit.pk,
            })
    if user.has_perm("realty.view_lead"):
        overdue = (
            leads_for(user)
            .filter(follow_up_at__isnull=False, follow_up_at__lt=now, archived_at__isnull=True)
            .exclude(stage__in=Lead.CLOSED_STAGES)
            .order_by("follow_up_at")[:limit]
        )
        for lead in overdue:
            local = timezone.localtime(lead.follow_up_at)
            items.append({
                "kind": "followup",
                "icon": "phone",
                "tone": "green",
                "title": "Follow-up call",
                "detail": lead.name,
                "when": "Overdue",
                "time": local.strftime("%d %b"),
                "sort": lead.follow_up_at,
                "url_name": "crm:lead_detail",
                "pk": lead.pk,
            })
    items.sort(key=lambda row: row["sort"])
    return items[:limit]


def activity_for(user, limit=6):
    qs = AuditLog.objects.filter(is_security=False).select_related("actor", "target_type")
    if user.has_perm("realty.view_all_leads") or user.is_superuser:
        return qs[:limit]
    lead_ids = list(leads_for(user, include_archived=True).values_list("pk", flat=True)[:500])
    visit_ids = list(visits_for(user).values_list("pk", flat=True)[:500])
    from django.contrib.contenttypes.models import ContentType

    lead_ct = ContentType.objects.get_for_model(Lead)
    visit_ct = ContentType.objects.get_for_model(SiteVisit)
    return qs.filter(
        Q(actor=user)
        | Q(target_type=lead_ct, target_id__in=lead_ids)
        | Q(target_type=visit_ct, target_id__in=visit_ids)
    )[:limit]
