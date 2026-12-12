from datetime import timedelta

from django.contrib import messages
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.utils.crypto import get_random_string
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from realty.models import Article, Builder, Lead, Project

from . import audit, metrics
from .access import can_access_dashboard, leads_for, sees_all_leads, visits_for
from .decorators import dashboard_view, is_ajax
from .models import AuditLog, AutomationEvent, AutomationRule, Notification
from .notifications import notify, refresh_generated_alerts, resolve_link, unread_count, visible_for
from .forms import StaffUserForm, StyledPasswordResetForm
from .roles import MANAGER, ROLE_ORDER, SUPER_ADMIN, has_role, role_names


def paginate(request, qs, per_page=20):
    paginator = Paginator(qs, per_page)
    return paginator.get_page(request.GET.get("page"))


@dashboard_view()
def dashboard(request):
    user = request.user
    refresh_generated_alerts(user)
    period = metrics.period_from_request(request)
    sources = metrics.lead_sources(user, period) if user.has_perm("realty.view_lead") else None
    status = metrics.lead_status(user, period) if user.has_perm("realty.view_lead") else None
    trend = metrics.lead_trend(user, period) if user.has_perm("realty.view_lead") else None
    alerts = list(visible_for(user).filter(is_read=False)[:3])
    return render(request, "crm/dashboard.html", {
        "period": period,
        "period_label": metrics.period_label(period),
        "prev_label": metrics.period_label(period.previous),
        "kpis": metrics.kpis(user, period),
        "trend": trend,
        "trend_total": sum(p["value"] for p in trend) if trend else 0,
        "sources": sources,
        "status": status,
        "funnel": metrics.funnel(user, period) if user.has_perm("realty.view_lead") else None,
        "recent_leads": metrics.recent_leads(user) if user.has_perm("realty.view_lead") else None,
        "upcoming_visits": metrics.upcoming_visits(user) if user.has_perm("crm.view_sitevisit") else None,
        "tasks": metrics.dashboard_tasks(user) if user.has_perm("realty.view_lead") or user.has_perm("crm.view_sitevisit") else None,
        "top_projects": metrics.top_projects(user, period),
        "activity": metrics.activity_for(user),
        "alerts": alerts,
        "today": timezone.localdate(),
    })


@dashboard_view()
def search(request):
    user = request.user
    q = request.GET.get("q", "").strip()[:80]
    groups = []
    if len(q) >= 2:
        if user.has_perm("realty.view_lead"):
            leads = leads_for(user).filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q))[:8]
            groups.append(("Leads", "users", [
                {"title": l.name, "meta": f"{l.get_stage_display()} · {l.phone}", "url_name": "crm:lead_detail", "pk": l.pk}
                for l in leads
            ]))
        if user.has_perm("realty.view_project"):
            projects = Project.objects.filter(Q(name__icontains=q) | Q(rera_number__icontains=q) | Q(location__name__icontains=q)).select_related("location")[:8]
            groups.append(("Projects", "building", [
                {"title": p.name, "meta": f"{p.location.name} · {'Archived' if p.archived_at else 'Published' if p.is_published else 'Draft'}",
                 "url_name": "crm:project_edit" if user.has_perm("realty.change_project") else None, "pk": p.slug}
                for p in projects
            ]))
        if user.has_perm("realty.view_builder"):
            builders = Builder.objects.filter(name__icontains=q)[:5]
            groups.append(("Builders", "briefcase", [
                {"title": b.name, "meta": b.website or "Builder", "url_name": "crm:builder_edit" if user.has_perm("realty.change_builder") else None, "pk": b.slug}
                for b in builders
            ]))
        if user.has_perm("realty.view_article"):
            articles = Article.objects.filter(Q(title__icontains=q) | Q(excerpt__icontains=q))[:5]
            groups.append(("Blogs", "file", [
                {"title": a.title, "meta": a.category, "url_name": "crm:article_edit" if user.has_perm("realty.change_article") else None, "pk": a.slug}
                for a in articles
            ]))
    total = sum(len(items) for _, _, items in groups)
    return render(request, "crm/search.html", {"q": q, "groups": groups, "total": total})


@dashboard_view()
def notification_list(request):
    user = request.user
    refresh_generated_alerts(user)
    level = request.GET.get("level", "")
    state = request.GET.get("state", "")
    qs = visible_for(user)
    if level in dict(Notification.LEVELS):
        qs = qs.filter(level=level)
    if state == "unread":
        qs = qs.filter(is_read=False)
    category = request.GET.get("category", "")
    categories = [
        ("lead_new", "New leads"),
        ("followup_overdue", "Overdue follow-ups"),
        ("visit_upcoming", "Site visits"),
        ("lead_unassigned", "Pending assignment"),
        ("task_due", "Task reminders"),
    ]
    if category:
        qs = qs.filter(category=category)
    page = paginate(request, qs, 25)
    selected_id = request.GET.get("n", "")
    selected = None
    if selected_id.isdigit():
        selected = qs.filter(pk=int(selected_id)).first()
    if selected is None and page.object_list:
        selected = page.object_list[0]
    record_url = resolve_link(selected, user) if selected else None
    return render(request, "crm/notifications.html", {
        "page": page, "level": level, "state": state, "levels": Notification.LEVELS,
        "category": category, "categories": categories,
        "selected": selected, "record_url": record_url,
    })


@dashboard_view()
def notification_panel(request):
    user = request.user
    refresh_generated_alerts(user)
    items = list(visible_for(user)[:8])
    html = render_to_string("crm/partials/notification_items.html", {"items": items, "compact": True}, request=request)
    return JsonResponse({"html": html, "unread": unread_count(user)})


@dashboard_view()
def notification_open(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notification.mark_read()
    url = resolve_link(notification, request.user)
    if url is None:
        messages.info(request, "That record is no longer available to your account.")
        return redirect("crm:notifications")
    return redirect(url)


def _notification_action_response(request, message):
    if is_ajax(request):
        return JsonResponse({"ok": True, "unread": unread_count(request.user)})
    messages.success(request, message)
    nxt = request.POST.get("next", "")
    return redirect(nxt if nxt.startswith("/dashboard/") else "crm:notifications")


@dashboard_view()
@require_POST
def notification_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notification.mark_read()
    return _notification_action_response(request, "Notification marked as read.")


@dashboard_view()
@require_POST
def notification_dismiss(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notification.dismissed_at = timezone.now()
    notification.is_read = True
    notification.read_at = notification.read_at or timezone.now()
    notification.save(update_fields=["dismissed_at", "is_read", "read_at"])
    return _notification_action_response(request, "Notification dismissed.")


@dashboard_view()
@require_POST
def notification_read_all(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True, read_at=timezone.now())
    return _notification_action_response(request, "All notifications marked as read.")


@dashboard_view()
def activity(request):
    user = request.user
    qs = AuditLog.objects.filter(is_security=False).select_related("actor")
    if not (sees_all_leads(user) or user.is_superuser):
        from django.contrib.contenttypes.models import ContentType

        from .models import SiteVisit

        lead_ids = list(leads_for(user, include_archived=True).values_list("pk", flat=True)[:1000])
        visit_ids = list(visits_for(user).values_list("pk", flat=True)[:1000])
        qs = qs.filter(
            Q(actor=user)
            | Q(target_type=ContentType.objects.get_for_model(Lead), target_id__in=lead_ids)
            | Q(target_type=ContentType.objects.get_for_model(SiteVisit), target_id__in=visit_ids)
        )
    action = request.GET.get("action", "")
    if action:
        qs = qs.filter(action__startswith=action)
    return render(request, "crm/activity.html", {"page": paginate(request, qs, 30), "action": action})


@dashboard_view("crm.view_security_log")
def audit_log(request):
    qs = AuditLog.objects.select_related("actor")
    scope = request.GET.get("scope", "security")
    if scope == "security":
        qs = qs.filter(is_security=True)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(summary__icontains=q) | Q(actor_label__icontains=q) | Q(action__icontains=q) | Q(ip_address__icontains=q))
    return render(request, "crm/audit_log.html", {"page": paginate(request, qs, 40), "scope": scope, "q": q})


def _report_context(request):
    user = request.user
    period = metrics.period_from_request(request)
    leads = leads_for(user).filter(created_at__gte=period.start_dt, created_at__lt=period.end_dt)
    User = get_user_model()
    agents = (
        User.objects.filter(is_active=True, is_staff=True, pk__in=leads_for(user).exclude(assigned_to__isnull=True).values("assigned_to"))
        .annotate(
            total=Count("lead", filter=Q(lead__created_at__gte=period.start_dt, lead__created_at__lt=period.end_dt, lead__archived_at__isnull=True)),
            won=Count("lead", filter=Q(lead__stage="won", lead__stage_changed_at__gte=period.start_dt, lead__stage_changed_at__lt=period.end_dt)),
            open=Count("lead", filter=Q(lead__archived_at__isnull=True) & ~Q(lead__stage__in=["won", "lost"])),
            overdue=Count("lead", filter=Q(lead__follow_up_at__lt=timezone.now(), lead__archived_at__isnull=True) & ~Q(lead__stage__in=["won", "lost"])),
        )
        .order_by("-total")
    )
    visit_counts = dict(
        visits_for(user).filter(scheduled_at__gte=period.start_dt, scheduled_at__lt=period.end_dt, status="completed")
        .values_list("agent").annotate(total=Count("id"))
    )
    agent_rows = [
        {"user": a, "total": a.total, "won": a.won, "open": a.open, "overdue": a.overdue,
         "visits": visit_counts.get(a.pk, 0), "conversion": round(a.won / a.total * 100, 1) if a.total else None}
        for a in agents
    ]
    lead_total = leads.count()
    visit_total = visits_for(user).filter(scheduled_at__gte=period.start_dt, scheduled_at__lt=period.end_dt).exclude(status="cancelled").count()
    conversions = leads_for(user).filter(stage="won", stage_changed_at__gte=period.start_dt, stage_changed_at__lt=period.end_dt).count()
    tab = request.GET.get("tab", "overview")
    if tab not in {"overview", "leads", "visits", "conversions", "properties", "projects", "team", "sources", "status", "agents"}:
        tab = "overview"
    return {
        "period": period,
        "period_label": metrics.period_label(period),
        "sources": metrics.lead_sources(user, period),
        "status": metrics.lead_status(user, period),
        "trend": metrics.lead_trend(user, period),
        "lead_total": lead_total,
        "visit_total": visit_total,
        "conversion_total": conversions,
        "conversion_rate": round(conversions / lead_total * 100, 1) if lead_total else None,
        "unassigned": leads.filter(assigned_to__isnull=True).count(),
        "agent_rows": agent_rows,
        "top_projects": metrics.top_projects(user, period),
        "interest": metrics.property_interest(user, period),
        "tab": tab,
    }


@dashboard_view("crm.view_automationevent")
def automation_log(request):
    from .automation import ensure_preset_rules

    ensure_preset_rules()
    tab = request.GET.get("tab", "active")
    rules = AutomationRule.objects.all()
    qs = AutomationEvent.objects.all()
    status = request.GET.get("status", "")
    if status in dict(AutomationEvent.STATUSES):
        qs = qs.filter(status=status)
    rule = request.GET.get("rule", "").strip()
    if rule:
        qs = qs.filter(rule=rule)
    return render(request, "crm/automation.html", {
        "page": paginate(request, qs, 40),
        "filters": request.GET,
        "statuses": AutomationEvent.STATUSES,
        "event_rules": sorted(set(AutomationEvent.objects.values_list("rule", flat=True))),
        "rules": rules,
        "active_rules": rules.filter(is_active=True),
        "templates": rules.filter(is_preset=True),
        "tab": tab if tab in {"active", "templates", "history"} else "active",
        "can_toggle": request.user.has_perm("crm.change_automationrule"),
    })


@dashboard_view("crm.change_automationrule")
@require_POST
def automation_toggle(request, pk):
    rule = get_object_or_404(AutomationRule, pk=pk)
    wanted = request.POST.get("active")
    if wanted in ("1", "0"):
        rule.is_active = wanted == "1"
    else:
        rule.is_active = not rule.is_active
    allowed = AutomationRule.SAFE_PAIRS.get(rule.trigger, ())
    if rule.action not in allowed:
        messages.error(request, "That rule combination is blocked to prevent automation loops.")
        return redirect("crm:automation_log")
    rule.save(update_fields=["is_active", "updated_at"])
    audit.log(
        "automation.toggle",
        f"{'Enabled' if rule.is_active else 'Disabled'} rule {rule.name}",
        request=request, target=rule,
    )
    messages.success(request, f"Rule “{rule.name}” is now {'active' if rule.is_active else 'inactive'}.")
    nxt = request.POST.get("next", "")
    return redirect(nxt if nxt.startswith("/dashboard/") else "crm:automation_log")


@dashboard_view("crm.change_automationrule")
@require_POST
def automation_activate_template(request):
    from .automation import ensure_preset_rules

    ensure_preset_rules()
    code = request.POST.get("code", "")
    rule = AutomationRule.objects.filter(code=code, is_preset=True).first()
    if not rule:
        messages.error(request, "Unknown rule template.")
        return redirect(reverse("crm:automation_log") + "?tab=templates")
    rule.is_active = True
    rule.save(update_fields=["is_active", "updated_at"])
    audit.log("automation.toggle", f"Activated template {rule.name}", request=request, target=rule)
    messages.success(request, f"Rule “{rule.name}” is active.")
    return redirect("crm:automation_log")


@dashboard_view("crm.view_reports")
def reports(request):
    return render(request, "crm/reports.html", _report_context(request))


@dashboard_view("crm.view_reports")
def reports_export(request):
    ctx = _report_context(request)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="housethat-report.csv"'
    response.write("Agent,Leads,Open,Overdue,Visits done,Won,Conversion\n")
    for row in ctx["agent_rows"]:
        name = row["user"].get_full_name() or row["user"].get_username()
        conv = "" if row["conversion"] is None else f"{row['conversion']}%"
        response.write(
            f"\"{name}\",{row['total']},{row['open']},{row['overdue']},{row['visits']},{row['won']},{conv}\n"
        )
    return response


@dashboard_view("auth.view_user")
def team(request):
    User = get_user_model()
    users = User.objects.filter(is_staff=True).prefetch_related("groups").order_by("-is_active", "first_name", "username")
    rows = []
    from .models import MFADevice

    mfa_users = set(MFADevice.objects.filter(confirmed_at__isnull=False).values_list("user_id", flat=True))
    for member in users:
        rows.append({"user": member, "roles": role_names(member), "mfa": member.pk in mfa_users})
    can_manage = request.user.is_superuser or has_role(request.user, MANAGER)
    return render(request, "crm/team.html", {
        "rows": rows,
        "roles": ROLE_ORDER,
        "can_manage": can_manage,
    })


def _can_manage_team(user):
    return user.has_perm("auth.view_user") and (user.is_superuser or has_role(user, MANAGER))


def _save_staff_role(user, role):
    from .roles import ensure_roles

    ensure_roles()
    crm_groups = Group.objects.filter(name__in=[name for name in ROLE_ORDER if name != SUPER_ADMIN])
    user.groups.remove(*crm_groups)
    if role:
        user.groups.add(Group.objects.get(name=role))


def _issue_staff_access(request, user):
    """Send a reset link through configured SMTP, otherwise return a one-time password."""
    temporary_password = get_random_string(18)
    user.set_password(temporary_password)
    user.save(update_fields=["password"])
    backend = getattr(settings, "EMAIL_BACKEND", "")
    smtp_ready = (
        backend.endswith("smtp.EmailBackend")
        and bool(getattr(settings, "EMAIL_HOST", ""))
        and (
            bool(getattr(settings, "EMAIL_HOST_PASSWORD", ""))
            or getattr(settings, "EMAIL_HOST", "") not in ("localhost", "127.0.0.1")
        )
    )
    if smtp_ready and user.email:
        form = StyledPasswordResetForm({"email": user.email})
        if form.is_valid():
            form.save(
                request=request,
                use_https=request.is_secure(),
                email_template_name="crm/auth/password_reset_email.txt",
                subject_template_name="crm/auth/password_reset_subject.txt",
            )
            return None
    return temporary_password


def _team_editor(request, member=None):
    if not _can_manage_team(request.user):
        raise PermissionDenied
    User = get_user_model()
    member = member or User(is_staff=True, is_active=True)
    is_new = member.pk is None
    form = StaffUserForm(request.POST or None, instance=member, actor=request.user)
    if request.method == "POST" and form.is_valid():
        member = form.save(commit=False)
        member.is_staff = True
        member.save()
        _save_staff_role(member, form.cleaned_data.get("role"))
        temporary_password = _issue_staff_access(request, member) if is_new else None
        audit.log(
            "team.created" if is_new else "team.updated",
            f"{'Created' if is_new else 'Updated'} staff account {member.username}",
            request=request,
            target=member,
        )
        if temporary_password:
            messages.warning(
                request,
                f"Staff account saved. SMTP is not configured; share this temporary password securely: {temporary_password}",
            )
        else:
            messages.success(
                request,
                "Staff account saved." + (" A password reset email was sent." if is_new else ""),
            )
        return redirect("crm:team")
    if request.method == "POST":
        messages.error(request, "Staff account was not saved. Please fix the highlighted fields.")
    return render(request, "crm/form.html", {
        "form": form,
        "title": "Create staff account" if is_new else f"Edit staff · {member.get_username()}",
        "back_url": "crm:team",
        "submit": "Create staff" if is_new else "Save staff",
        "object": None,
    })


@dashboard_view("auth.view_user")
def team_create(request):
    return _team_editor(request)


@dashboard_view("auth.view_user")
def team_edit(request, pk):
    member = get_object_or_404(get_user_model(), pk=pk, is_staff=True)
    return _team_editor(request, member)


@dashboard_view("auth.view_user")
@require_POST
def team_reset_password(request, pk):
    if not _can_manage_team(request.user):
        raise PermissionDenied
    member = get_object_or_404(get_user_model(), pk=pk, is_staff=True, is_active=True)
    temporary_password = _issue_staff_access(request, member)
    audit.log("team.password_reset", f"Reset password for {member.username}", request=request, target=member, security=True)
    if temporary_password:
        messages.warning(
            request,
            f"SMTP is not configured; share this temporary password securely: {temporary_password}",
        )
    else:
        messages.success(request, "Password reset email sent.")
    return redirect("crm:team")


def permission_denied(request, exception=None):
    user = getattr(request, "user", None)
    on_dashboard = request.path.startswith("/dashboard/")
    if user is not None and user.is_authenticated:
        audit.log("security.permission_denied", f"Permission denied: {request.path[:160]}", request=request, security=True)
        if on_dashboard and can_access_dashboard(user):
            notify(
                [user], level="error", category="permission_denied",
                title="An action was blocked by permissions",
                body=f"You don't have access to {request.path[:120]}. Ask a Super Admin if you need it.",
                dedupe_key=f"denied:{timezone.localdate().isoformat()}:{request.path[:60]}",
                expires_in=timedelta(days=7),
            )
    if is_ajax(request):
        return JsonResponse({"error": "permission_denied"}, status=403)
    template = "crm/403.html" if on_dashboard and user is not None and user.is_authenticated and user.is_staff else "403.html"
    try:
        return render(request, template, {"reason": str(exception or "")}, status=403)
    except Exception:
        from django.views.defaults import permission_denied as default_denied

        return default_denied(request, exception)
