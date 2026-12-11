from calendar import Calendar
from collections import defaultdict
from datetime import date, datetime, timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import audit, automation
from .access import assignable_users, can_edit_visit, leads_for, sees_all_leads, visits_for
from .decorators import dashboard_view, staff_post_limit
from .forms import SiteVisitForm
from .models import SiteVisit
from .notifications import notify
from .views import paginate

TRACKED = ["scheduled_at", "status", "agent", "project", "notes", "feedback", "next_action"]


def _advance_lead(request, visit):
    lead = visit.lead
    if visit.status == "completed" and lead.stage in ("new", "contacted", "qualified", "visit"):
        previous = lead.stage
        lead.stage = "visit_done"
        lead.save(update_fields=["stage", "updated_at"])
        audit.log("lead.stage", f"{lead.name}: {lead.get_stage_display()}", request=request, target=lead,
                  changes={"stage": {"from": previous, "to": lead.stage}})
        automation.on_stage_change(lead, previous, actor=request.user)


def _notify_agent(request, visit, previous_agent_id=None):
    if visit.agent_id and visit.agent_id != request.user.id and visit.agent_id != previous_agent_id:
        notify(
            [visit.agent], level="info", category="visit_assigned",
            title=f"Site visit assigned: {visit.lead.name}",
            body=f"{timezone.localtime(visit.scheduled_at):%d %b, %I:%M %p}{' · ' + visit.project.name if visit.project else ''}",
            target=visit,
        )


@dashboard_view("crm.view_sitevisit")
def visit_list(request):
    user = request.user
    qs = visits_for(user)
    when = request.GET.get("when", "upcoming")
    now = timezone.now()
    if when == "upcoming":
        qs = qs.filter(scheduled_at__gte=now - timedelta(hours=2), status__in=SiteVisit.OPEN_STATUSES).order_by("scheduled_at")
    elif when == "past":
        qs = qs.filter(scheduled_at__lt=now).order_by("-scheduled_at")
    else:
        qs = qs.order_by("-scheduled_at")
    status = request.GET.get("status", "")
    if status in dict(SiteVisit.STATUS):
        qs = qs.filter(status=status)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(lead__name__icontains=q) | Q(project__name__icontains=q) | Q(lead__phone__icontains=q))
    agent = request.GET.get("agent", "")
    if agent.isdigit() and sees_all_leads(user):
        qs = qs.filter(agent_id=int(agent))
    upcoming_side = visits_for(user).filter(
        status__in=SiteVisit.OPEN_STATUSES, scheduled_at__gte=now
    ).order_by("scheduled_at")[:6]
    return render(request, "crm/visits/list.html", {
        "page": paginate(request, qs),
        "statuses": SiteVisit.STATUS,
        "filters": request.GET,
        "when": when,
        "agents": assignable_users() if sees_all_leads(user) else [],
        "upcoming_side": upcoming_side,
        "visit_view": "list",
    })


@dashboard_view("crm.add_sitevisit")
def visit_create(request):
    user = request.user
    initial = {"status": "scheduled"}
    lead_id = request.GET.get("lead", "")
    if lead_id.isdigit():
        lead = leads_for(user).filter(pk=int(lead_id)).first()
        if lead:
            initial.update({"lead": lead, "project": lead.project, "agent": lead.assigned_to or user})
    form = SiteVisitForm(request.POST or None, user=user, initial=initial)
    if request.method == "POST":
        if form.is_valid():
            visit = form.save(commit=False)
            visit.created_by = user
            visit.save()
            lead = visit.lead
            if lead.stage in ("new", "contacted", "qualified"):
                previous = lead.stage
                lead.stage = "visit"
                lead.save(update_fields=["stage", "updated_at"])
                automation.on_stage_change(lead, previous, actor=user)
            audit.log("visit.scheduled", f"Scheduled site visit for {lead.name}", request=request, target=visit,
                      changes={"scheduled_at": timezone.localtime(visit.scheduled_at).isoformat(timespec="minutes")})
            _notify_agent(request, visit)
            messages.success(request, "Site visit scheduled.")
            return redirect("crm:visit_detail", pk=visit.pk)
        messages.error(request, "The visit was not scheduled. Please fix the highlighted fields.")
    return render(request, "crm/form.html", {
        "form": form, "title": "Schedule a site visit", "back_url": "crm:visit_list", "submit": "Schedule visit",
    })


@dashboard_view("crm.change_sitevisit")
def visit_edit(request, pk):
    user = request.user
    visit = get_object_or_404(visits_for(user), pk=pk)
    if not can_edit_visit(user, visit):
        raise PermissionDenied
    before = audit.snapshot(visit, TRACKED)
    previous_agent = visit.agent_id
    previous_when = visit.scheduled_at
    form = SiteVisitForm(request.POST or None, instance=visit, user=user)
    if request.method == "POST":
        if form.is_valid():
            visit = form.save(commit=False)
            if previous_when and visit.scheduled_at != previous_when:
                visit.previous_scheduled_at = previous_when
                if visit.status in SiteVisit.OPEN_STATUSES:
                    visit.status = "rescheduled"
            visit.save()
            changes = audit.diff(visit, before, TRACKED)
            if changes:
                action = "visit.completed" if visit.status == "completed" and "status" in changes else "visit.updated"
                audit.log(action, f"Updated site visit for {visit.lead.name}", request=request, target=visit, changes=changes)
                if "status" in changes:
                    _advance_lead(request, visit)
            _notify_agent(request, visit, previous_agent)
            messages.success(request, "Site visit updated.")
            return redirect("crm:visit_detail", pk=visit.pk)
        messages.error(request, "Changes were not saved. Please fix the highlighted fields.")
    return render(request, "crm/form.html", {
        "form": form, "title": f"Site visit · {visit.lead.name}", "back_url": "crm:visit_list", "submit": "Save visit",
        "aside_lead": visit.lead,
        "object": visit,
        "can_delete": request.user.has_perm("crm.delete_sitevisit") and can_edit_visit(request.user, visit),
        "delete_url": "crm:visit_delete",
        "delete_confirm": f'Delete site visit for “{visit.lead.name}”? This cannot be undone.',
    })


@dashboard_view("crm.view_sitevisit")
def visit_detail(request, pk):
    visit = get_object_or_404(visits_for(request.user), pk=pk)
    return render(request, "crm/visits/detail.html", {
        "visit": visit,
        "editable": can_edit_visit(request.user, visit),
        "can_delete": request.user.has_perm("crm.delete_sitevisit") and can_edit_visit(request.user, visit),
        "now": timezone.now(),
    })


@dashboard_view("crm.delete_sitevisit")
@require_POST
def visit_delete(request, pk):
    visit = get_object_or_404(visits_for(request.user), pk=pk)
    if not can_edit_visit(request.user, visit):
        raise PermissionDenied
    label = visit.lead.name
    when = timezone.localtime(visit.scheduled_at).strftime("%d %b %Y, %H:%M")
    visit.delete()
    audit.log("visit.deleted", f"Deleted site visit for {label} ({when})", request=request)
    messages.success(request, f"Site visit for {label} deleted.")
    nxt = (request.POST.get("next") or "").strip()
    if nxt.startswith("/dashboard/") and not nxt.startswith("//"):
        return redirect(nxt)
    return redirect("crm:visit_list")


@dashboard_view("crm.view_sitevisit")
def visit_calendar(request):
    today = timezone.localdate()
    try:
        year = int(request.GET.get("year") or today.year)
        month = int(request.GET.get("month") or today.month)
        focus = date(year, month, 1)
    except ValueError:
        focus = today.replace(day=1)
        year, month = focus.year, focus.month
    month_start = timezone.make_aware(datetime(year, month, 1))
    if month == 12:
        month_end = timezone.make_aware(datetime(year + 1, 1, 1))
        nxt = date(year + 1, 1, 1)
    else:
        month_end = timezone.make_aware(datetime(year, month + 1, 1))
        nxt = date(year, month + 1, 1)
    prev = (focus - timedelta(days=1)).replace(day=1)
    items = defaultdict(list)
    for visit in visits_for(request.user).filter(scheduled_at__gte=month_start, scheduled_at__lt=month_end):
        day = timezone.localtime(visit.scheduled_at).date()
        items[day].append({
            "title": visit.lead.name,
            "kind": visit.get_status_display(),
            "tone": "amber" if visit.status in SiteVisit.OPEN_STATUSES else "slate",
            "when": timezone.localtime(visit.scheduled_at).strftime("%H:%M"),
            "url": reverse("crm:visit_detail", args=[visit.pk]),
        })
    weeks = Calendar(firstweekday=6).monthdatescalendar(year, month)
    days = []
    for week in weeks:
        for day in week:
            days.append({
                "date": day, "in_month": day.month == month, "is_today": day == today,
                "items": items.get(day, []),
            })
    upcoming_side = visits_for(request.user).filter(
        status__in=SiteVisit.OPEN_STATUSES, scheduled_at__gte=timezone.now()
    ).order_by("scheduled_at")[:6]
    return render(request, "crm/visits/calendar.html", {
        "days": days, "month_label": focus.strftime("%B %Y"), "prev": prev, "next": nxt,
        "weekday_names": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        "visit_view": "calendar",
        "upcoming_side": upcoming_side,
    })


@dashboard_view("crm.change_sitevisit")
@require_POST
@staff_post_limit("visit_status")
def visit_status(request, pk):
    visit = get_object_or_404(visits_for(request.user), pk=pk)
    if not can_edit_visit(request.user, visit):
        raise PermissionDenied
    status = request.POST.get("status", "")
    if status not in dict(SiteVisit.STATUS):
        messages.error(request, "Unknown visit status.")
        return redirect("crm:visit_detail", pk=visit.pk)
    if visit.status == status:
        messages.info(request, "This visit is already in that state.")
        nxt = request.POST.get("next", "")
        if nxt.startswith("/dashboard/") and not nxt.startswith("//"):
            return redirect(nxt)
        return redirect("crm:visit_detail", pk=visit.pk)
    if visit.status not in SiteVisit.OPEN_STATUSES:
        messages.error(request, "This visit is already closed. Edit the visit if a correction is required.")
        return redirect("crm:visit_detail", pk=visit.pk)
    previous = visit.status
    visit.status = status
    fields = ["status", "updated_at"]
    feedback = (request.POST.get("feedback") or "").strip()[:4000]
    next_action = (request.POST.get("next_action") or "").strip()[:200]
    if feedback:
        visit.feedback = feedback
        fields.append("feedback")
    if next_action:
        visit.next_action = next_action
        fields.append("next_action")
    visit.save(update_fields=fields)
    audit.log("visit.completed" if status == "completed" else "visit.updated",
              f"Visit for {visit.lead.name} marked {visit.get_status_display().lower()}", request=request, target=visit,
              changes={"status": {"from": previous, "to": status}})
    _advance_lead(request, visit)
    if next_action and visit.lead_id and status == "completed":
        from .models import FollowUpTask

        FollowUpTask.objects.create(
            lead=visit.lead,
            title=next_action[:180],
            due_at=timezone.now() + timedelta(hours=24),
            priority="high",
            assigned_to=visit.agent or visit.lead.assigned_to,
            created_by=request.user,
            notes="Created from completed site visit.",
        )
    messages.success(request, f"Visit marked {visit.get_status_display().lower()}.")
    nxt = request.POST.get("next", "")
    return redirect(nxt if nxt.startswith("/dashboard/") else reverse("crm:visit_detail", args=[visit.pk]))
