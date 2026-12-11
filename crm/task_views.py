from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import audit
from .access import assignable_users, can_edit_lead, can_edit_task, leads_for, sees_all_leads, tasks_for
from .decorators import dashboard_view, staff_post_limit
from .forms import FollowUpTaskForm
from .models import FollowUpTask
from .views import paginate


@dashboard_view("crm.view_followuptask")
def task_list(request):
    user = request.user
    qs = tasks_for(user)
    when = request.GET.get("when", "today")
    now = timezone.now()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    if when == "overdue":
        qs = qs.filter(status="open", due_at__lt=now).order_by("due_at")
    elif when == "upcoming":
        qs = qs.filter(status="open", due_at__gte=end).order_by("due_at")
    elif when == "done":
        qs = qs.filter(status="done").order_by("-completed_at", "-updated_at")
    elif when == "all":
        qs = qs.order_by("status", "due_at")
    else:
        when = "today"
        qs = qs.filter(status="open", due_at__gte=start, due_at__lt=end).order_by("due_at")
    priority = request.GET.get("priority", "")
    if priority in dict(FollowUpTask.PRIORITIES):
        qs = qs.filter(priority=priority)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(lead__name__icontains=q)
    owner = request.GET.get("owner", "")
    if owner == "me":
        qs = qs.filter(assigned_to=user)
    elif owner.isdigit() and sees_all_leads(user):
        qs = qs.filter(assigned_to_id=int(owner))
    counts = tasks_for(user).filter(status="open")
    return render(request, "crm/tasks/list.html", {
        "page": paginate(request, qs),
        "when": when,
        "filters": request.GET,
        "priorities": FollowUpTask.PRIORITIES,
        "agents": assignable_users() if sees_all_leads(user) else [],
        "counts": {
            "today": counts.filter(due_at__gte=start, due_at__lt=end).count(),
            "overdue": counts.filter(due_at__lt=now).count(),
            "upcoming": counts.filter(due_at__gte=end).count(),
            "done": tasks_for(user).filter(status="done", completed_at__gte=start.replace(day=1)).count(),
            "all": tasks_for(user).count(),
        },
        "now": now,
    })


@dashboard_view("crm.add_followuptask")
@require_POST
@staff_post_limit("task_create")
def task_create(request, pk):
    lead = get_object_or_404(leads_for(request.user, include_archived=False), pk=pk)
    if not can_edit_lead(request.user, lead):
        raise PermissionDenied
    form = FollowUpTaskForm(request.POST, user=request.user, lead=lead)
    if not form.is_valid():
        messages.error(request, "The follow-up was not saved. Check the title and due date.")
        return redirect("crm:lead_detail", pk=lead.pk)
    task = form.save(commit=False)
    task.lead = lead
    task.created_by = request.user
    if not request.user.has_perm("realty.assign_lead"):
        task.assigned_to = lead.assigned_to or request.user
    task.save()
    if not lead.follow_up_at or lead.follow_up_at > task.due_at:
        lead.follow_up_at = task.due_at
        lead.save(update_fields=["follow_up_at", "updated_at"])
    audit.log("task.created", f"Follow-up “{task.title}” for {lead.name}", request=request, target=lead)
    messages.success(request, "Follow-up task added.")
    return redirect("crm:lead_detail", pk=lead.pk)


@dashboard_view("crm.change_followuptask")
@require_POST
@staff_post_limit("task_status")
def task_status(request, pk):
    task = get_object_or_404(tasks_for(request.user), pk=pk)
    if not can_edit_task(request.user, task):
        raise PermissionDenied
    status = request.POST.get("status", "")
    if status not in dict(FollowUpTask.STATUSES):
        messages.error(request, "Unknown task status.")
        return redirect("crm:task_list")
    if task.status == status:
        messages.info(request, "That follow-up is already in that state.")
        nxt = request.POST.get("next", "")
        return redirect(nxt if nxt.startswith("/dashboard/") else "crm:task_list")
    previous = task.status
    task.status = status
    if status == "done":
        task.completed_at = timezone.now()
        task.completed_by = request.user
    else:
        task.completed_at = None
        task.completed_by = None
    task.save(update_fields=["status", "completed_at", "completed_by", "updated_at"])
    audit.log(
        "task.completed" if status == "done" else "task.updated",
        f"Follow-up “{task.title}” marked {task.get_status_display().lower()} for {task.lead.name}",
        request=request, target=task.lead,
        changes={"status": {"from": previous, "to": status}},
    )
    messages.success(request, f"Follow-up marked {task.get_status_display().lower()}.")
    nxt = request.POST.get("next", "")
    return redirect(nxt if nxt.startswith("/dashboard/") else "crm:task_list")
