"""Persistent notifications.

Links are never stored as raw URLs. A notification references either a
database object (generic target) or a named list route; both are resolved and
re-authorised for the clicking user at the moment they open it.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from realty.models import Article, Lead, Project

from .access import can_access_dashboard, leads_for, sees_all_leads, tasks_for, visits_for
from .models import FollowUpTask, Notification, SiteVisit

ROUTE_PERMISSIONS = {
    "crm:lead_list": "realty.view_lead",
    "crm:visit_list": "crm.view_sitevisit",
    "crm:task_list": "crm.view_followuptask",
    "crm:project_list": "realty.view_project",
    "crm:article_list": "realty.view_article",
    "crm:audit_log": "crm.view_security_log",
}


def notify(recipients, *, level, category, title, body="", target=None, link_route="", link_query="",
           dedupe_key="", generated=False, expires_in=None):
    created = []
    target_type = ContentType.objects.get_for_model(target) if target is not None else None
    for user in recipients:
        if not user or not user.is_active:
            continue
        values = dict(
            level=level,
            category=category,
            title=title[:180],
            body=body[:300],
            target_type=target_type,
            target_id=getattr(target, "pk", None),
            link_route=link_route,
            link_query=link_query,
            is_generated=generated,
            expires_at=timezone.now() + expires_in if expires_in else None,
        )
        if dedupe_key:
            existing = Notification.objects.filter(recipient=user, dedupe_key=dedupe_key).first()
            if existing:
                changed = existing.title != values["title"] or existing.body != values["body"]
                for key, value in values.items():
                    setattr(existing, key, value)
                if changed and existing.dismissed_at is None:
                    existing.is_read = False
                    existing.read_at = None
                existing.save()
                created.append(existing)
                continue
        try:
            with transaction.atomic():
                created.append(Notification.objects.create(recipient=user, dedupe_key=dedupe_key, **values))
        except IntegrityError:
            continue
    return created


def visible_for(user):
    now = timezone.now()
    return (
        Notification.objects.filter(recipient=user, dismissed_at__isnull=True)
        .exclude(expires_at__lt=now)
        .order_by("is_read", "-created_at")
    )


def unread_count(user):
    return visible_for(user).filter(is_read=False).count()


def resolve_link(notification, user):
    """Return a URL only if ``user`` may open the referenced record today."""
    if notification.recipient_id != user.id or not can_access_dashboard(user):
        return None
    if notification.target_type_id and notification.target_id:
        model = notification.target_type.model_class()
        pk = notification.target_id
        if model is Lead:
            return reverse("crm:lead_detail", args=[pk]) if leads_for(user).filter(pk=pk).exists() else None
        if model is SiteVisit:
            return reverse("crm:visit_detail", args=[pk]) if visits_for(user).filter(pk=pk).exists() else None
        if model is FollowUpTask:
            task = tasks_for(user).filter(pk=pk).select_related("lead").first()
            return reverse("crm:lead_detail", args=[task.lead_id]) if task else None
        if model is Project:
            if user.has_perm("realty.change_project") and Project.objects.filter(pk=pk).exists():
                return reverse("crm:project_edit", args=[pk])
            return None
        if model is Article:
            if user.has_perm("realty.change_article") and Article.objects.filter(pk=pk).exists():
                return reverse("crm:article_edit", args=[pk])
            return None
        return None
    if notification.link_route:
        perm = ROUTE_PERMISSIONS.get(notification.link_route)
        if not perm or not user.has_perm(perm):
            return None
        try:
            url = reverse(notification.link_route)
        except NoReverseMatch:
            return None
        return url + (f"?{notification.link_query}" if notification.link_query else "")
    return None


def _resolve_stale(user, prefix, active_keys):
    Notification.objects.filter(recipient=user, is_generated=True, dedupe_key__startswith=prefix).exclude(
        dedupe_key__in=active_keys
    ).delete()


def refresh_generated_alerts(user, force=False):
    """Recompute condition-based warnings/info for one user (throttled)."""
    if not can_access_dashboard(user):
        return
    throttle_key = f"crm:alerts-refreshed:{user.pk}"
    if not force and cache.get(throttle_key):
        return
    cache.set(throttle_key, True, getattr(settings, "CRM_ALERT_REFRESH_SECONDS", 120))
    now = timezone.now()

    keys = []
    if sees_all_leads(user) and user.has_perm("realty.assign_lead"):
        unassigned = leads_for(user).filter(assigned_to__isnull=True).exclude(stage__in=Lead.CLOSED_STAGES)
        count = unassigned.count()
        if count:
            keys.append("gen:unassigned")
            notify(
                [user], level="warning", category="lead_unassigned", generated=True, dedupe_key="gen:unassigned",
                title=f"{count} lead{'s are' if count != 1 else ' is'} unassigned",
                body="Assign an owner so every inquiry gets a timely follow-up.",
                link_route="crm:lead_list", link_query="owner=unassigned",
            )
    _resolve_stale(user, "gen:unassigned", keys)

    keys = []
    open_leads = leads_for(user).exclude(stage__in=["won", "lost"])
    mine = open_leads if not sees_all_leads(user) else open_leads.filter(assigned_to=user)
    for lead in mine.filter(follow_up_at__lt=now)[:20]:
        key = f"gen:overdue:{lead.pk}"
        keys.append(key)
        notify(
            [user], level="warning", category="followup_overdue", generated=True, dedupe_key=key, target=lead,
            title=f"Follow-up overdue: {lead.name}",
            body=f"Was due {timezone.localtime(lead.follow_up_at):%d %b, %I:%M %p}.",
        )
    _resolve_stale(user, "gen:overdue:", keys)

    keys = []
    for lead in mine.filter(follow_up_at__gte=now, follow_up_at__lte=now + timedelta(hours=24))[:20]:
        key = f"gen:due:{lead.pk}"
        keys.append(key)
        notify(
            [user], level="warning", category="followup_due", generated=True, dedupe_key=key, target=lead,
            title=f"Follow-up due soon: {lead.name}",
            body=f"Due {timezone.localtime(lead.follow_up_at):%d %b, %I:%M %p}.",
        )
    _resolve_stale(user, "gen:due:", keys)

    keys = []
    upcoming = visits_for(user).filter(
        status__in=SiteVisit.OPEN_STATUSES, scheduled_at__gte=now, scheduled_at__lte=now + timedelta(hours=24)
    )
    if sees_all_leads(user):
        upcoming = upcoming.filter(agent=user)
    for visit in upcoming[:20]:
        key = f"gen:visit:{visit.pk}"
        keys.append(key)
        notify(
            [user], level="info", category="visit_upcoming", generated=True, dedupe_key=key, target=visit,
            title=f"Site visit {timezone.localtime(visit.scheduled_at):%I:%M %p, %d %b}",
            body=f"{visit.lead.name}{' · ' + visit.project.name if visit.project else ''}",
        )
    _resolve_stale(user, "gen:visit:", keys)

    keys = []
    if user.has_perm("crm.view_followuptask"):
        overdue_tasks = tasks_for(user).filter(status="open", due_at__lt=now)
        if not sees_all_leads(user):
            overdue_tasks = overdue_tasks.filter(assigned_to=user)
        else:
            overdue_tasks = overdue_tasks.filter(assigned_to=user)
        for task in overdue_tasks[:20]:
            key = f"gen:task:{task.pk}"
            keys.append(key)
            notify(
                [user], level="warning", category="task_due", generated=True, dedupe_key=key, target=task,
                title=f"Task overdue: {task.lead.name}",
                body=f"{task.title} · was due {timezone.localtime(task.due_at):%d %b, %I:%M %p}.",
            )
    _resolve_stale(user, "gen:task:", keys)

    keys = []
    if user.has_perm("realty.change_project"):
        incomplete = Project.objects.filter(is_published=True, archived_at__isnull=True).filter(
            models_q_missing_details()
        )
        count = incomplete.count()
        if count:
            keys.append("gen:project-details")
            notify(
                [user], level="warning", category="project_incomplete", generated=True,
                dedupe_key="gen:project-details",
                title=f"{count} published project{'s are' if count != 1 else ' is'} missing details",
                body="Add RERA number, image or description before promoting them.",
                link_route="crm:project_list", link_query="missing=1",
            )
    _resolve_stale(user, "gen:project-details", keys)

    keys = []
    if user.has_perm("realty.publish_project"):
        pending = Project.objects.filter(publication_status=Project.PENDING).count()
        if pending:
            keys.append("gen:pending-review")
            notify(
                [user], level="info", category="project_pending", generated=True, dedupe_key="gen:pending-review",
                title=f"{pending} propert{'ies are' if pending != 1 else 'y is'} waiting for approval",
                body="Review the details and publish, or send back with a note.",
                link_route="crm:project_list", link_query="status=pending",
            )
    _resolve_stale(user, "gen:pending-review", keys)


def models_q_missing_details():
    from django.db.models import Q

    return Q(rera_number="") | Q(image="") | Q(description="")


def cleanup(now=None):
    """Retention rules. Returns the number of rows removed."""
    now = now or timezone.now()
    read_days = getattr(settings, "CRM_NOTIFICATION_READ_RETENTION_DAYS", 30)
    max_days = getattr(settings, "CRM_NOTIFICATION_MAX_RETENTION_DAYS", 90)
    removed = 0
    removed += Notification.objects.filter(expires_at__lt=now).delete()[0]
    removed += Notification.objects.filter(dismissed_at__lt=now - timedelta(days=7)).delete()[0]
    removed += Notification.objects.filter(is_read=True, read_at__lt=now - timedelta(days=read_days)).delete()[0]
    removed += Notification.objects.filter(created_at__lt=now - timedelta(days=max_days)).delete()[0]
    return removed
