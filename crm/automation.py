"""Rule-based CRM automation that runs in-process.

There is no Celery or Redis requirement. New-lead assignment and in-app
notifications already fire from intake and signals. This module records those
actions, creates follow-up tasks on status changes, and retries failed events
from ``crm_run_automation`` (or any cron that calls ``run_cycle``).
"""

import threading
from datetime import timedelta

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from realty.models import Lead

from .access import lead_managers
from .models import AutomationEvent, AutomationRule, FollowUpTask, Notification, SiteVisit
from .notifications import notify

_run = threading.local()

PRESETS = [
    {
        "code": "lead_assignment",
        "name": "Lead Auto Assignment",
        "trigger": "lead_created",
        "action": "auto_assign_notify",
        "condition": "New website enquiry",
    },
    {
        "code": "follow_up_reminder",
        "name": "Follow-up Reminder",
        "trigger": "followup_due",
        "action": "notify_assignee",
        "condition": "Task is pending and due",
    },
    {
        "code": "visit_confirmation",
        "name": "Site Visit Reminder",
        "trigger": "visit_scheduled",
        "action": "notify_visit",
        "condition": "Visit is in the next 24 hours",
    },
    {
        "code": "inactivity_alert",
        "name": "Inactivity Alert",
        "trigger": "inactivity",
        "action": "notify_manager",
        "condition": "No activity for 7 days",
    },
    {
        "code": "stage_followup",
        "name": "Status Follow-up",
        "trigger": "stage_changed",
        "action": "create_followup",
        "condition": "Lead is still open",
    },
]


FOLLOW_UP_HOURS = {
    "new": 4,
    "contacted": 24,
    "qualified": 48,
    "visit": 12,
    "visit_done": 24,
    "negotiation": 24,
}

STAGE_TITLES = {
    "new": "First contact",
    "contacted": "Qualify requirement",
    "qualified": "Schedule site visit",
    "visit": "Confirm site visit",
    "visit_done": "Collect visit feedback",
    "negotiation": "Follow up on offer",
}

MAX_ATTEMPTS = 3


def ensure_preset_rules(sender=None, **kwargs):
    for spec in PRESETS:
        payload = {k: v for k, v in spec.items() if k != "code"}
        AutomationRule.objects.get_or_create(code=spec["code"], defaults=payload)


def rule_is_active(code):
    row = AutomationRule.objects.filter(code=code).only("is_active").first()
    return True if row is None else row.is_active


def _enter():
    depth = getattr(_run, "depth", 0)
    if depth >= 1:
        return False
    _run.depth = depth + 1
    return True


def _exit():
    _run.depth = max(0, getattr(_run, "depth", 1) - 1)


def log_event(*, rule, summary, status="ok", target=None, payload=None, error=""):
    kwargs = {
        "rule": rule,
        "summary": summary[:240],
        "status": status,
        "payload": payload or {},
        "last_error": (error or "")[:240],
        "attempts": 1,
    }
    if target is not None:
        kwargs["target_type"] = ContentType.objects.get_for_model(target, for_concrete_model=False)
        kwargs["target_id"] = target.pk
    return AutomationEvent.objects.create(**kwargs)


def on_lead_created(lead, *, auto_assigned=False):
    """Record auto-assignment from website intake and create the first follow-up."""
    if not _enter():
        log_event(rule="loop_guard", summary=f"Skipped nested new-lead automation for {lead.name}", target=lead)
        return
    try:
        if auto_assigned and lead.assigned_to_id and rule_is_active("lead_assignment"):
            log_event(
                rule="auto_assign",
                summary=f"Assigned {lead.name} to {lead.assigned_to.get_full_name() or lead.assigned_to.get_username()}",
                target=lead,
                payload={"assigned_to": lead.assigned_to_id, "source": lead.source},
            )
        if rule_is_active("stage_followup"):
            ensure_stage_followup(lead, source="new_lead")
    finally:
        _exit()


def on_stage_change(lead, previous_stage, actor=None):
    if not _enter():
        log_event(rule="loop_guard", summary=f"Skipped nested stage automation for {lead.name}", target=lead)
        return
    try:
        log_event(
            rule="stage_transition",
            summary=f"{lead.name}: {previous_stage} → {lead.stage}",
            target=lead,
            payload={"from": previous_stage, "to": lead.stage, "actor": getattr(actor, "pk", None)},
        )
        if lead.stage in Lead.CLOSED_STAGES:
            FollowUpTask.objects.filter(lead=lead, status="open").update(status="cancelled", updated_at=timezone.now())
            return
        if rule_is_active("stage_followup"):
            ensure_stage_followup(lead, actor=actor, source="stage")
    finally:
        _exit()


def ensure_stage_followup(lead, *, actor=None, source="stage"):
    hours = FOLLOW_UP_HOURS.get(lead.stage)
    title = STAGE_TITLES.get(lead.stage)
    if not hours or not title:
        return None
    due = timezone.now() + timedelta(hours=hours)
    existing = FollowUpTask.objects.filter(lead=lead, status="open", title=title).first()
    if existing:
        return existing
    try:
        task = FollowUpTask.objects.create(
            lead=lead,
            title=title,
            due_at=due,
            priority="high" if lead.stage in ("new", "visit_done") else "normal",
            assigned_to=lead.assigned_to,
            created_by=actor,
            notes=f"Created by {source} automation.",
        )
        if not lead.follow_up_at:
            lead.follow_up_at = due
            lead.save(update_fields=["follow_up_at", "updated_at"])
        log_event(
            rule="followup_create",
            summary=f"Follow-up “{title}” for {lead.name}",
            target=lead,
            payload={"task_id": task.pk, "due_at": due.isoformat(), "source": source},
        )
        return task
    except Exception as exc:
        log_event(
            rule="followup_create",
            summary=f"Failed to create follow-up for {lead.name}",
            status="retry",
            target=lead,
            payload={"stage": lead.stage, "source": source},
            error=str(exc),
        )
        return None


def send_task_reminders(now=None):
    """In-app reminders for open tasks due soon. No SMS, email or WhatsApp."""
    if not rule_is_active("follow_up_reminder"):
        return 0
    now = now or timezone.now()
    window = now + timedelta(hours=getattr(settings, "CRM_TASK_REMINDER_HOURS", 4))
    sent = 0
    tasks = FollowUpTask.objects.filter(
        status="open", due_at__lte=window, due_at__gte=now - timedelta(hours=1)
    ).select_related("lead", "assigned_to")
    for task in tasks:
        if not task.assigned_to_id:
            continue
        key = f"task-due:{task.pk}"
        existed = Notification.objects.filter(recipient=task.assigned_to, dedupe_key=key).exists()
        created = notify(
            [task.assigned_to],
            level="warning" if task.due_at < now else "info",
            category="task_due",
            title=f"Follow-up {'overdue' if task.due_at < now else 'due'}: {task.lead.name}",
            body=f"{task.title} · {timezone.localtime(task.due_at):%d %b, %I:%M %p}",
            target=task,
            dedupe_key=key,
            generated=True,
        )
        if created and not existed:
            sent += 1
            log_event(
                rule="followup_reminder",
                summary=f"Reminded {task.assigned_to.get_username()} about {task.lead.name}",
                target=task.lead,
                payload={"task_id": task.pk},
            )
    return sent


def retry_failed(limit=25):
    qs = AutomationEvent.objects.filter(status__in=("failed", "retry"), attempts__lt=MAX_ATTEMPTS).order_by("created_at")[:limit]
    retried = 0
    handled = {"followup_create"}
    for event in qs:
        retried += 1
        try:
            if event.rule == "followup_create" and event.target_id:
                lead = Lead.objects.filter(pk=event.target_id).first()
                if lead:
                    ensure_stage_followup(lead, source="retry")
                event.status = "ok"
                event.last_error = ""
            elif event.rule not in handled:
                event.status = "failed" if event.attempts + 1 >= MAX_ATTEMPTS else "retry"
                event.last_error = "No retry handler for this rule."
            else:
                event.status = "ok"
                event.last_error = ""
        except Exception as exc:
            event.status = "retry" if event.attempts + 1 < MAX_ATTEMPTS else "failed"
            event.last_error = str(exc)[:240]
        event.attempts += 1
        event.save(update_fields=["status", "last_error", "attempts", "updated_at"])
    return retried


def send_inactivity_alerts(now=None):
    if not rule_is_active("inactivity_alert"):
        return 0
    now = now or timezone.now()
    cutoff = now - timedelta(days=7)
    sent = 0
    leads = Lead.objects.filter(
        archived_at__isnull=True, last_activity_at__lt=cutoff
    ).exclude(stage__in=Lead.CLOSED_STAGES).select_related("assigned_to")[:20]
    managers = lead_managers()
    for lead in leads:
        recipients = {u.pk: u for u in managers}
        if lead.assigned_to_id and lead.assigned_to.is_active:
            recipients[lead.assigned_to_id] = lead.assigned_to
        key = f"gen:inactive:{lead.pk}"
        existed = Notification.objects.filter(dedupe_key=key).exists()
        notify(
            recipients.values(),
            level="warning",
            category="lead_inactive",
            title=f"No activity: {lead.name}",
            body="No CRM activity recorded for 7 days.",
            target=lead,
            dedupe_key=key,
            generated=True,
        )
        if not existed:
            sent += 1
            log_event(rule="inactivity_alert", summary=f"Inactivity alert for {lead.name}", target=lead)
    return sent


def send_visit_reminders(now=None):
    if not rule_is_active("visit_confirmation"):
        return 0
    now = now or timezone.now()
    visits = SiteVisit.objects.filter(
        status__in=SiteVisit.OPEN_STATUSES,
        scheduled_at__gte=now,
        scheduled_at__lte=now + timedelta(hours=24),
    ).select_related("lead", "agent", "project")[:20]
    sent = 0
    for visit in visits:
        if not visit.agent_id:
            continue
        key = f"gen:visit:{visit.pk}"
        existed = Notification.objects.filter(recipient=visit.agent, dedupe_key=key).exists()
        created = notify(
            [visit.agent],
            level="info",
            category="visit_upcoming",
            title=f"Site visit reminder: {visit.lead.name}",
            body=f"{timezone.localtime(visit.scheduled_at):%d %b, %I:%M %p}",
            target=visit,
            dedupe_key=key,
            generated=True,
        )
        if created and not existed:
            sent += 1
    return sent


def run_cycle():
    """One pass for cron / management command: retries then reminders."""
    return {
        "retried": retry_failed(),
        "reminders": send_task_reminders(),
        "inactive": send_inactivity_alerts(),
        "visits": send_visit_reminders(),
    }
