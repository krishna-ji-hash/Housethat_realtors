from calendar import Calendar
from datetime import date, datetime, timedelta
from collections import defaultdict

from django.contrib import messages
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from realty.models import Lead, Project

from . import audit, automation
from .access import assignable_users, can_edit_lead, leads_for, sees_all_leads, visits_for
from .decorators import dashboard_view, is_ajax, staff_post_limit
from .forms import LEAD_SOURCES, AssignLeadForm, FollowUpTaskForm, LeadForm, LeadNoteForm, LeadStageForm
from .models import AuditLog, FollowUpTask, LeadNote, SiteVisit
from .notifications import notify
from .views import paginate

TRACKED = ["name", "phone", "email", "project", "interested_configuration", "source", "intent", "stage", "follow_up_at", "message", "assigned_to"]
PRIVATE_FIELDS = ("phone", "email", "message")
KANBAN_COLUMNS = [
    ("new", "New Leads", "new"),
    ("contacted", "Contacted", "contacted"),
    ("qualified", "Qualified", "qualified"),
    ("visit", "Site Visit", "visit"),
    ("closed", "Closed", "won"),
]
KANBAN_STAGES = {
    "new": ("new",),
    "contacted": ("contacted",),
    "qualified": ("qualified", "negotiation"),
    "visit": ("visit", "visit_done"),
    "closed": ("won", "lost"),
}


def _masked(changes):
    """Audit entries say that contact details changed without copying the customer's data."""
    for name in PRIVATE_FIELDS:
        if name in changes:
            changes[name] = {"from": "previous value", "to": "updated"}
    return changes


def _lead_or_404(request, pk, include_archived=True):
    return get_object_or_404(leads_for(request.user, include_archived=include_archived), pk=pk)


def _back(request, lead):
    nxt = request.POST.get("next", "")
    if nxt.startswith("/dashboard/") and not nxt.startswith("//"):
        return redirect(nxt)
    return redirect("crm:lead_detail", pk=lead.pk)


def _notify_assignee(request, lead, previous_owner_id):
    if lead.assigned_to_id and lead.assigned_to_id != previous_owner_id and lead.assigned_to_id != request.user.id:
        notify(
            [lead.assigned_to], level="info", category="lead_assigned",
            title=f"Lead assigned to you: {lead.name}",
            body=f"Assigned by {request.user.get_full_name() or request.user.get_username()} · {lead.get_stage_display()}",
            target=lead,
        )


def _filtered_leads(request, include_archived=False):
    user = request.user
    show_archived = request.GET.get("archived") == "1"
    qs = leads_for(user, include_archived=True)
    qs = qs.filter(archived_at__isnull=not (include_archived and show_archived))
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q) | Q(project__name__icontains=q))
    stage = request.GET.get("stage", "")
    if stage in dict(Lead.STAGES):
        qs = qs.filter(stage=stage)
    source = request.GET.get("source", "")
    if source:
        qs = qs.filter(source=source)
    project = request.GET.get("project", "")
    if project.isdigit():
        qs = qs.filter(project_id=int(project))
    owner = request.GET.get("owner", "")
    if owner == "unassigned" and sees_all_leads(user):
        qs = qs.filter(assigned_to__isnull=True)
    elif owner == "me":
        qs = qs.filter(assigned_to=user)
    elif owner.isdigit() and sees_all_leads(user):
        qs = qs.filter(assigned_to_id=int(owner))
    followup = request.GET.get("followup", "")
    if followup == "overdue":
        qs = qs.filter(follow_up_at__lt=timezone.now()).exclude(stage__in=["won", "lost"])
    for key, lookup in (("from", "created_at__date__gte"), ("to", "created_at__date__lte")):
        try:
            qs = qs.filter(**{lookup: date.fromisoformat(request.GET.get(key, ""))})
        except ValueError:
            pass
    return qs, show_archived


def _lead_filter_context(request, extra=None):
    user = request.user
    sources = sorted(set(leads_for(user, include_archived=True).values_list("source", flat=True)) | {s for s, _ in LEAD_SOURCES})
    ctx = {
        "stages": Lead.STAGES,
        "sources": sources,
        "owners": assignable_users() if sees_all_leads(user) else [],
        "filters": request.GET,
        "can_assign": user.has_perm("realty.assign_lead"),
        "assign_form": AssignLeadForm() if user.has_perm("realty.assign_lead") else None,
        "now": timezone.now(),
        "projects": Project.objects.exclude(publication_status=Project.ARCHIVED).order_by("name")[:200],
    }
    if extra:
        ctx.update(extra)
    return ctx


@dashboard_view("realty.view_lead")
def lead_list(request):
    qs, show_archived = _filtered_leads(request, include_archived=True)
    sort = request.GET.get("sort", "-created_at")
    if sort not in {"-created_at", "created_at", "name", "follow_up_at", "-updated_at"}:
        sort = "-created_at"
    qs = qs.order_by(sort)
    project = request.GET.get("project", "")
    return render(request, "crm/leads/list.html", _lead_filter_context(request, {
        "page": paginate(request, qs),
        "show_archived": show_archived,
        "lead_view": "table",
        "project_filter": Project.objects.filter(pk=int(project)).only("name").first() if project.isdigit() else None,
    }))


@dashboard_view("realty.view_lead")
def lead_pipeline(request):
    base, _archived = _filtered_leads(request)
    columns = []
    for key, label, drop_stage in KANBAN_COLUMNS:
        stage_qs = base.filter(stage__in=KANBAN_STAGES[key]).order_by("-updated_at")
        columns.append({
            "key": key, "label": label, "drop_stage": drop_stage,
            "count": stage_qs.count(), "leads": list(stage_qs[:25]),
        })
    return render(request, "crm/leads/pipeline.html", _lead_filter_context(request, {
        "columns": columns, "q": request.GET.get("q", "").strip(), "lead_view": "kanban",
        "can_move": request.user.has_perm("realty.change_lead"),
        "page": paginate(request, base.order_by("-created_at")),
        "lead_total": base.count(),
    }))


@dashboard_view("realty.view_lead")
def lead_calendar(request):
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
    for visit in visits_for(request.user).filter(scheduled_at__gte=month_start, scheduled_at__lt=month_end).select_related("lead", "project"):
        day = timezone.localtime(visit.scheduled_at).date()
        items[day].append({
            "title": visit.lead.name, "kind": "Site visit", "tone": "blue",
            "when": timezone.localtime(visit.scheduled_at).strftime("%H:%M"),
            "url": reverse("crm:visit_detail", args=[visit.pk]),
        })
    for lead in leads_for(request.user).filter(follow_up_at__gte=month_start, follow_up_at__lt=month_end):
        day = timezone.localtime(lead.follow_up_at).date()
        items[day].append({
            "title": lead.name, "kind": "Follow-up", "tone": "amber",
            "when": timezone.localtime(lead.follow_up_at).strftime("%H:%M"),
            "url": reverse("crm:lead_detail", args=[lead.pk]),
        })
    weeks = Calendar(firstweekday=6).monthdatescalendar(year, month)
    days = []
    for week in weeks:
        for day in week:
            days.append({
                "date": day, "in_month": day.month == month, "is_today": day == today,
                "items": items.get(day, []),
            })
    return render(request, "crm/leads/calendar.html", {
        "days": days, "month_label": focus.strftime("%B %Y"), "prev": prev, "next": nxt,
        "weekday_names": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        "lead_view": "calendar",
    })


@dashboard_view("realty.view_lead")
def lead_export(request):
    qs, _archived = _filtered_leads(request, include_archived=True)
    qs = qs.select_related("project", "assigned_to").order_by("-created_at")[:5000]
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="housethat-leads.csv"'
    response.write("Name,Phone,Email,Source,Interest,Assigned,Status,Created\n")
    for lead in qs:
        owner = lead.assigned_to.get_full_name() or lead.assigned_to.get_username() if lead.assigned_to else ""
        row = [
            lead.name, lead.phone, lead.email, lead.source,
            lead.project.name if lead.project else "", owner,
            lead.get_stage_display(), timezone.localtime(lead.created_at).strftime("%Y-%m-%d"),
        ]
        response.write(",".join('"%s"' % str(v).replace('"', '""') for v in row) + "\n")
    return response


@dashboard_view("realty.view_lead")
def customer_list(request):
    qs = leads_for(request.user).filter(stage="won")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q))
    return render(request, "crm/leads/customers.html", {"page": paginate(request, qs.order_by("-stage_changed_at")), "q": q})


@dashboard_view("realty.add_lead")
def lead_create(request):
    user = request.user
    form = LeadForm(request.POST or None, user=user, initial={"source": "Phone call", "intent": "inquiry", "stage": "new"})
    if request.method == "POST":
        if form.is_valid():
            with transaction.atomic():
                lead = form.save(commit=False)
                lead.consent = True
                if "assigned_to" in form.fields:
                    lead.assigned_to = form.cleaned_data.get("assigned_to")
                else:
                    lead.assigned_to = user
                lead._created_by = user
                lead.save()
            automation.on_lead_created(lead)
            _notify_assignee(request, lead, None)
            messages.success(request, f"Lead “{lead.name}” created.")
            return redirect("crm:lead_detail", pk=lead.pk)
        messages.error(request, "The lead was not saved. Please fix the highlighted fields.")
    return render(request, "crm/form.html", {
        "form": form, "title": "Add lead", "subtitle": "Record a phone, walk-in or referral inquiry. Staff-entered leads are marked as consented contact.",
        "back_url": "crm:lead_list", "submit": "Create lead",
    })


@dashboard_view("realty.view_lead")
def lead_detail(request, pk):
    user = request.user
    lead = _lead_or_404(request, pk)
    editable = can_edit_lead(user, lead)
    lead_ct = ContentType.objects.get_for_model(Lead)
    visit_ids = list(lead.site_visits.values_list("pk", flat=True))
    history = AuditLog.objects.filter(
        Q(target_type=lead_ct, target_id=lead.pk)
        | Q(target_type=ContentType.objects.get_for_model(SiteVisit), target_id__in=visit_ids)
    ).select_related("actor")[:40]
    section = request.GET.get("section", "overview")
    if section not in {"overview", "property", "followups", "visits", "documents", "timeline"}:
        section = "overview"
    tasks = list(FollowUpTask.objects.filter(lead=lead).select_related("assigned_to")[:20]) if user.has_perm("crm.view_followuptask") else []
    next_task = next((t for t in tasks if t.is_open), None)
    return render(request, "crm/leads/detail.html", {
        "lead": lead,
        "editable": editable,
        "notes": lead.notes.select_related("author")[:30],
        "note_form": LeadNoteForm() if editable and not lead.archived_at else None,
        "stage_form": LeadStageForm(initial={"stage": lead.stage, "follow_up_at": lead.follow_up_at}) if editable else None,
        "assign_form": AssignLeadForm(initial={"assigned_to": lead.assigned_to_id}) if user.has_perm("realty.assign_lead") else None,
        "visits": visits_for(user).filter(lead=lead).order_by("-scheduled_at"),
        "history": history,
        "now": timezone.now(),
        "tasks": tasks,
        "next_task": next_task,
        "section": section,
        "task_form": FollowUpTaskForm(user=user, lead=lead) if editable and not lead.archived_at and user.has_perm("crm.add_followuptask") else None,
    })


@dashboard_view("realty.change_lead")
def lead_edit(request, pk):
    user = request.user
    lead = _lead_or_404(request, pk)
    if not can_edit_lead(user, lead):
        raise PermissionDenied
    before = audit.snapshot(lead, TRACKED)
    previous_owner = lead.assigned_to_id
    form = LeadForm(request.POST or None, instance=lead, user=user)
    if request.method == "POST":
        if form.is_valid():
            lead = form.save(commit=False)
            if "assigned_to" in form.fields:
                lead.assigned_to = form.cleaned_data.get("assigned_to")
            lead.save()
            changes = _masked(audit.diff(lead, before, TRACKED))
            if changes:
                audit.log("lead.updated", f"Updated lead {lead.name}", request=request, target=lead, changes=changes)
            _notify_assignee(request, lead, previous_owner)
            messages.success(request, "Lead details saved.")
            return redirect("crm:lead_detail", pk=lead.pk)
        messages.error(request, "Changes were not saved. Please fix the highlighted fields.")
    return render(request, "crm/form.html", {
        "form": form, "title": f"Edit lead · {lead.name}", "back_url": "crm:lead_detail", "back_pk": lead.pk, "submit": "Save changes",
    })


@dashboard_view("realty.assign_lead")
@require_POST
def lead_assign(request, pk):
    lead = _lead_or_404(request, pk, include_archived=False)
    form = AssignLeadForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose an active team member who can own leads.")
        return _back(request, lead)
    previous = lead.assigned_to
    lead.assigned_to = form.cleaned_data["assigned_to"]
    lead.save(update_fields=["assigned_to", "updated_at"])
    audit.log(
        "lead.assigned",
        f"Assigned {lead.name} to {lead.assigned_to.get_full_name() or lead.assigned_to.username}" if lead.assigned_to else f"Unassigned {lead.name}",
        request=request, target=lead,
        changes={"assigned_to": {"from": str(previous or ""), "to": str(lead.assigned_to or "")}},
    )
    _notify_assignee(request, lead, previous.pk if previous else None)
    messages.success(request, "Lead owner updated.")
    return _back(request, lead)


@dashboard_view("realty.change_lead")
@require_POST
def lead_stage(request, pk):
    lead = _lead_or_404(request, pk, include_archived=False)
    if not can_edit_lead(request.user, lead):
        raise PermissionDenied
    form = LeadStageForm(request.POST)
    if not form.is_valid():
        if is_ajax(request):
            return JsonResponse({"ok": False, "error": "Stage was not updated."}, status=400)
        messages.error(request, "Stage was not updated. Check the follow-up date and try again.")
        return redirect("crm:lead_detail", pk=lead.pk)
    before = audit.snapshot(lead, ["stage", "follow_up_at"])
    lead.stage = form.cleaned_data["stage"]
    if "follow_up_at" in request.POST:
        lead.follow_up_at = form.cleaned_data["follow_up_at"]
    previous_stage = before.get("stage")
    lead.save()
    changes = audit.diff(lead, before, ["stage", "follow_up_at"])
    if changes:
        action = "lead.won" if lead.stage == "won" and "stage" in changes else "lead.stage"
        audit.log(action, f"{lead.name}: {lead.get_stage_display()}", request=request, target=lead, changes=changes)
        if "stage" in changes:
            automation.on_stage_change(lead, previous_stage, actor=request.user)
    if is_ajax(request):
        return JsonResponse({"ok": True, "stage": lead.stage, "label": lead.get_stage_display()})
    messages.success(request, "Lead progress saved.")
    return redirect("crm:lead_detail", pk=lead.pk)


@dashboard_view("realty.change_lead")
@require_POST
@staff_post_limit("lead_note")
def lead_note(request, pk):
    lead = _lead_or_404(request, pk, include_archived=False)
    if not can_edit_lead(request.user, lead):
        raise PermissionDenied
    form = LeadNoteForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Write a note before saving.")
        return redirect("crm:lead_detail", pk=lead.pk)
    LeadNote.objects.create(lead=lead, author=request.user, kind=form.cleaned_data["kind"], body=form.cleaned_data["body"].strip())
    lead.save(update_fields=["updated_at"])
    audit.log("lead.note", f"Added a {form.cleaned_data['kind']} note to {lead.name}", request=request, target=lead)
    messages.success(request, "Note added.")
    return redirect(reverse("crm:lead_detail", args=[lead.pk]) + "#notes")


@dashboard_view("realty.change_lead")
@require_POST
def lead_archive(request, pk):
    lead = _lead_or_404(request, pk)
    if not can_edit_lead(request.user, lead):
        raise PermissionDenied
    restoring = lead.archived_at is not None
    lead.archived_at = None if restoring else timezone.now()
    lead.save(update_fields=["archived_at", "updated_at"])
    audit.log("lead.restored" if restoring else "lead.archived", f"{'Restored' if restoring else 'Archived'} lead {lead.name}", request=request, target=lead)
    messages.success(request, f"Lead {'restored' if restoring else 'archived'}.")
    return redirect("crm:lead_detail", pk=lead.pk) if restoring else redirect("crm:lead_list")
