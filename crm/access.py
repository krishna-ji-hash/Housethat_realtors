"""Object-level access rules. Every dashboard query goes through these helpers."""

from django.contrib.auth import get_user_model
from django.db.models import Q

from realty.models import Lead

from .models import FollowUpTask, SiteVisit
from .roles import MANAGER, SALES_AGENT


def can_access_dashboard(user):
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and user.is_staff
        and (user.is_superuser or user.has_perm("crm.access_dashboard"))
    )


def sees_all_leads(user):
    return user.has_perm("realty.view_all_leads")


def leads_for(user, include_archived=False):
    if not user.has_perm("realty.view_lead"):
        return Lead.objects.none()
    qs = Lead.objects.select_related("project", "assigned_to")
    if not sees_all_leads(user):
        qs = qs.filter(assigned_to=user)
    if not include_archived:
        qs = qs.filter(archived_at__isnull=True)
    return qs


def can_edit_lead(user, lead):
    if not user.has_perm("realty.change_lead"):
        return False
    return sees_all_leads(user) or lead.assigned_to_id == user.id


def visits_for(user):
    if not user.has_perm("crm.view_sitevisit"):
        return SiteVisit.objects.none()
    qs = SiteVisit.objects.select_related("lead", "project", "agent")
    if not sees_all_leads(user):
        qs = qs.filter(Q(agent=user) | Q(lead__assigned_to=user))
    return qs.filter(lead__archived_at__isnull=True)


def can_edit_visit(user, visit):
    if not user.has_perm("crm.change_sitevisit"):
        return False
    return sees_all_leads(user) or visit.agent_id == user.id or visit.lead.assigned_to_id == user.id


def tasks_for(user):
    if not user.has_perm("crm.view_followuptask"):
        return FollowUpTask.objects.none()
    qs = FollowUpTask.objects.select_related("lead", "assigned_to", "lead__project")
    if not sees_all_leads(user):
        qs = qs.filter(Q(assigned_to=user) | Q(lead__assigned_to=user))
    return qs.filter(lead__archived_at__isnull=True)


def can_edit_task(user, task):
    if not user.has_perm("crm.change_followuptask"):
        return False
    return sees_all_leads(user) or task.assigned_to_id == user.id or task.lead.assigned_to_id == user.id


def assignable_users():
    User = get_user_model()
    return (
        User.objects.filter(is_active=True, is_staff=True)
        .filter(Q(is_superuser=True) | Q(groups__name__in=[MANAGER, SALES_AGENT]))
        .distinct()
        .order_by("first_name", "username")
    )


def lead_managers():
    """Users who should hear about every new lead."""
    User = get_user_model()
    return [
        user
        for user in User.objects.filter(is_active=True, is_staff=True)
        .filter(Q(is_superuser=True) | Q(groups__name=MANAGER))
        .distinct()
    ]


def users_with_perm(perm):
    User = get_user_model()
    app_label, codename = perm.split(".", 1)
    return list(
        User.objects.filter(is_active=True, is_staff=True)
        .filter(
            Q(is_superuser=True)
            | Q(groups__permissions__codename=codename, groups__permissions__content_type__app_label=app_label)
            | Q(user_permissions__codename=codename, user_permissions__content_type__app_label=app_label)
        )
        .distinct()
    )
