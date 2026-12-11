"""Turn website enquiries into CRM leads: de-duplicate, assign an owner and tell the team."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone

from realty.models import Lead

from . import audit, automation
from .access import lead_managers
from .models import LeadNote
from .notifications import notify
from .roles import SALES_AGENT


def duplicate_window():
    return timedelta(hours=getattr(settings, "CRM_DUPLICATE_WINDOW_HOURS", 24))


def find_duplicate(phone, project_id):
    """An open lead from the same phone about the same property, active within the window."""
    return (
        Lead.objects.filter(
            phone=phone, project_id=project_id, archived_at__isnull=True,
            last_activity_at__gte=timezone.now() - duplicate_window(),
        )
        .exclude(stage__in=Lead.CLOSED_STAGES)
        .order_by("-last_activity_at")
        .first()
    )


def agent_pool():
    User = get_user_model()
    return (
        User.objects.filter(is_active=True, is_staff=True, groups__name=SALES_AGENT)
        .distinct()
        .annotate(
            open_leads=Count("lead", filter=Q(lead__archived_at__isnull=True) & ~Q(lead__stage__in=Lead.CLOSED_STAGES), distinct=True),
            last_assigned=Max("lead__created_at"),
        )
    )


def pick_agent():
    """Sales agent with the fewest open leads; ties go to whoever received a lead longest ago."""
    if not getattr(settings, "CRM_AUTO_ASSIGN_LEADS", True):
        return None
    agents = [a for a in agent_pool() if a.has_perm("realty.change_lead")]
    if not agents:
        return None
    oldest = timezone.now() - timedelta(days=36500)
    agents.sort(key=lambda a: (a.open_leads, a.last_assigned or oldest, a.pk))
    return agents[0]


def _repeat_note(lead, source, interest, message):
    parts = [f"Repeat enquiry via {source}."]
    if lead.intent == "site_visit" and lead.preferred_visit_date:
        parts.append(f"Asked for a site visit on {lead.preferred_visit_date:%d %b %Y} {lead.preferred_visit_time}".rstrip() + ".")
    if interest:
        parts.append(f"Interested in {interest}.")
    if message:
        parts.append(message)
    return " ".join(parts)


def record_enquiry(lead, *, source, interest="", request=None):
    """Save ``lead`` (unsaved, from the public form) or merge it into a recent duplicate.

    Returns ``(lead, created)``. Nothing the customer typed is thrown away: a repeat
    submission is kept as a note on the existing lead.
    """
    lead.source = source
    if interest:
        lead.interested_configuration = interest
    duplicate = find_duplicate(lead.phone, lead.project_id)
    if duplicate is None:
        with transaction.atomic():
            if lead.assigned_to_id is None:
                lead.assigned_to = pick_agent()
            lead.save()
            if lead.assigned_to_id:
                audit.log("lead.assigned", f"Auto-assigned {lead.name} to {lead.assigned_to.get_full_name() or lead.assigned_to.username}",
                          target=lead, changes={"assigned_to": {"from": "", "to": str(lead.assigned_to)}})
            automation.on_lead_created(lead, auto_assigned=bool(lead.assigned_to_id))
        return lead, True

    with transaction.atomic():
        LeadNote.objects.create(lead=duplicate, kind="enquiry", body=_repeat_note(lead, source, interest, lead.message.strip()))
        fields = ["updated_at"]
        if lead.email and not duplicate.email:
            duplicate.email = lead.email
            fields.append("email")
        if interest and not duplicate.interested_configuration:
            duplicate.interested_configuration = interest
            fields.append("interested_configuration")
        if lead.intent == "site_visit" and lead.preferred_visit_date:
            duplicate.intent = "site_visit"
            duplicate.preferred_visit_date = lead.preferred_visit_date
            duplicate.preferred_visit_time = lead.preferred_visit_time
            fields += ["intent", "preferred_visit_date", "preferred_visit_time"]
        duplicate.save(update_fields=fields)
        audit.log("lead.repeat", f"Repeat enquiry from {duplicate.name} via {source}", target=duplicate)

    def tell_team():
        recipients = {u.pk: u for u in lead_managers()}
        if duplicate.assigned_to_id and duplicate.assigned_to.is_active:
            recipients[duplicate.assigned_to_id] = duplicate.assigned_to
        notify(recipients.values(), level="info", category="lead_repeat", target=duplicate,
               title=f"Repeat enquiry: {duplicate.name}",
               body=f"{lead.get_intent_display()} · {duplicate.project.name if duplicate.project else 'No project selected'} · {source}")

    transaction.on_commit(tell_team)
    return duplicate, False
