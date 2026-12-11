import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from . import audit, mfa
from .access import can_access_dashboard
from .decorators import dashboard_view
from .forms import (
    MFACodeForm,
    StaffLoginForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)
from .models import AuditLog, MFADevice, MFARecoveryCode
from .roles import mfa_required

LOGIN_LIMIT = 5
LOGIN_WINDOW = 15 * 60
PENDING_TTL = 5 * 60


def _safe_next(request, default=None):
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return target
    return default or reverse("crm:dashboard")


def _throttle_keys(request, username):
    ip = audit.client_ip(request) or "unknown"
    return f"crm:login-fail:{ip}:{username.lower()[:80]}", f"crm:login-fail-ip:{ip}"


def _is_locked(request, username):
    user_key, ip_key = _throttle_keys(request, username)
    return (cache.get(user_key, 0) >= LOGIN_LIMIT) or (cache.get(ip_key, 0) >= LOGIN_LIMIT * 4)


def _record_failure(request, username):
    for key in _throttle_keys(request, username):
        cache.set(key, cache.get(key, 0) + 1, LOGIN_WINDOW)


def _clear_failures(request, username):
    cache.delete_many(list(_throttle_keys(request, username)))


def _complete_login(request, user, backend, next_url, mfa_verified):
    login(request, user, backend=backend)
    request.session["crm_mfa_verified"] = mfa_verified
    request.session["crm_last_activity"] = int(time.time())
    request.session.set_expiry(getattr(settings, "SESSION_COOKIE_AGE", 8 * 3600))
    if mfa_required(user) and not mfa_verified:
        messages.info(request, "Set up two-step verification to finish securing your account.")
        return redirect(f"{reverse('crm:mfa_setup')}?{urlencode({'next': next_url})}")
    return redirect(next_url)


@sensitive_post_parameters("password")
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated and can_access_dashboard(request.user):
        return redirect(_safe_next(request))
    next_url = _safe_next(request)
    form = StaffLoginForm(request, data=request.POST or None)
    locked = False
    if request.method == "POST":
        username = request.POST.get("username", "")
        if _is_locked(request, username):
            locked = True
            audit.log("auth.locked", f"Sign-in blocked after repeated failures for “{username[:80]}”", request=request, security=True)
            form = StaffLoginForm(request)
        elif form.is_valid():
            user = form.get_user()
            if not can_access_dashboard(user):
                _record_failure(request, username)
                audit.log("auth.denied", "Sign-in refused: no dashboard access", request=request, actor=user, security=True)
                messages.error(request, "This account does not have dashboard access.")
                return redirect("crm:login")
            _clear_failures(request, username)
            backend = getattr(user, "backend", None) or settings.AUTHENTICATION_BACKENDS[0]
            if mfa.has_confirmed_device(user):
                request.session.cycle_key()
                request.session["crm_mfa_pending"] = {
                    "user": user.pk, "backend": backend, "next": next_url, "at": int(time.time()), "tries": 0,
                }
                return redirect("crm:mfa_verify")
            return _complete_login(request, user, backend, next_url, mfa_verified=False)
        else:
            _record_failure(request, username)
    return render(request, "crm/auth/login.html", {"form": form, "next": next_url, "locked": locked})


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been signed out.")
    return redirect("crm:login")


@sensitive_post_parameters("code")
@csrf_protect
@never_cache
def mfa_verify(request):
    pending = request.session.get("crm_mfa_pending")
    user = None
    step_up = False
    if pending:
        if int(time.time()) - pending.get("at", 0) > PENDING_TTL:
            request.session.pop("crm_mfa_pending", None)
            messages.warning(request, "The verification step timed out. Please sign in again.")
            return redirect("crm:login")
        user = get_user_model().objects.filter(pk=pending["user"], is_active=True).first()
    elif request.user.is_authenticated:
        user = request.user
        step_up = True
    if user is None:
        return redirect("crm:login")
    device = MFADevice.objects.filter(user=user, confirmed_at__isnull=False).first()
    if device is None:
        return redirect("crm:mfa_setup") if step_up else redirect("crm:login")

    form = MFACodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        code = form.cleaned_data["code"]
        ok = mfa.verify_totp(device, code) or ("-" in code and mfa.use_recovery_code(user, code))
        if ok:
            audit.log("auth.mfa_verified", "Two-step verification passed", request=request, actor=user, security=True)
            if step_up:
                request.session["crm_mfa_verified"] = True
                return redirect(_safe_next(request))
            request.session.pop("crm_mfa_pending", None)
            return _complete_login(request, user, pending["backend"], pending["next"], mfa_verified=True)
        audit.log("auth.mfa_failed", "Invalid two-step verification code", request=request, actor=user, security=True)
        if pending:
            pending["tries"] = pending.get("tries", 0) + 1
            request.session["crm_mfa_pending"] = pending
            if pending["tries"] >= LOGIN_LIMIT:
                request.session.pop("crm_mfa_pending", None)
                messages.error(request, "Too many incorrect codes. Please sign in again.")
                return redirect("crm:login")
        form.add_error("code", "That code is not valid. Check your authenticator app and try again.")
    return render(request, "crm/auth/mfa_verify.html", {"form": form, "step_up": step_up, "next": _safe_next(request)})


@sensitive_post_parameters("code")
@csrf_protect
@never_cache
def mfa_setup(request):
    if not request.user.is_authenticated:
        return redirect("crm:login")
    user = request.user
    device, _ = MFADevice.objects.get_or_create(user=user, defaults={"secret": mfa.new_secret()})
    if device.is_confirmed and request.session.get("crm_mfa_verified"):
        return redirect("crm:account_security")
    if device.is_confirmed:
        return redirect(f"{reverse('crm:mfa_verify')}?{urlencode({'next': _safe_next(request)})}")

    form = MFACodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if mfa.verify_totp(device, form.cleaned_data["code"]):
            device.confirmed_at = timezone.now()
            device.save(update_fields=["confirmed_at"])
            codes = mfa.issue_recovery_codes(user)
            request.session["crm_mfa_verified"] = True
            audit.log("security.mfa_enabled", "Enabled two-step verification", request=request, target=user, security=True)
            messages.success(request, "Two-step verification is on. Save your recovery codes now.")
            return render(request, "crm/auth/mfa_codes.html", {"codes": codes, "next": _safe_next(request)})
        form.add_error("code", "That code did not match. Make sure your phone's time is correct and try again.")
    return render(request, "crm/auth/mfa_setup.html", {
        "form": form,
        "secret": mfa.grouped_secret(device.secret),
        "uri": mfa.provisioning_uri(device),
        "required": mfa_required(user),
        "next": _safe_next(request),
    })


@dashboard_view()
@require_POST
def mfa_disable(request):
    user = request.user
    if mfa_required(user):
        messages.error(request, "Two-step verification is mandatory for Super Admin and Manager accounts.")
        return redirect("crm:account_security")
    MFADevice.objects.filter(user=user).delete()
    MFARecoveryCode.objects.filter(user=user).delete()
    request.session["crm_mfa_verified"] = False
    audit.log("security.mfa_disabled", "Disabled two-step verification", request=request, target=user, security=True)
    messages.success(request, "Two-step verification has been turned off.")
    return redirect("crm:account_security")


@dashboard_view()
@require_POST
def mfa_regenerate(request):
    if not mfa.has_confirmed_device(request.user):
        return redirect("crm:account_security")
    codes = mfa.issue_recovery_codes(request.user)
    audit.log("security.mfa_codes", "Regenerated recovery codes", request=request, target=request.user, security=True)
    messages.success(request, "New recovery codes generated. Previous codes no longer work.")
    return render(request, "crm/auth/mfa_codes.html", {"codes": codes, "next": reverse("crm:account_security")})


@dashboard_view()
def account_security(request):
    user = request.user
    return render(request, "crm/account/security.html", {
        "has_mfa": mfa.has_confirmed_device(user),
        "mfa_required": mfa_required(user),
        "recovery_left": MFARecoveryCode.objects.filter(user=user, used_at__isnull=True).count(),
        "recent_security": AuditLog.objects.filter(actor=user, is_security=True)[:8],
        "session_expires": request.session.get_expiry_date(),
        "idle_minutes": getattr(settings, "CRM_IDLE_TIMEOUT_SECONDS", 1800) // 60,
    })


@dashboard_view()
@sensitive_post_parameters()
@csrf_protect
def password_change(request):
    form = StyledPasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            audit.log("security.password_changed", "Changed password", request=request, target=user, security=True)
            messages.success(request, "Your password has been updated.")
            return redirect("crm:account_security")
        messages.error(request, "Your password was not changed. Please fix the highlighted fields.")
    return render(request, "crm/account/password_change.html", {"form": form})


class PasswordResetView(auth_views.PasswordResetView):
    template_name = "crm/auth/password_reset.html"
    email_template_name = "crm/auth/password_reset_email.txt"
    subject_template_name = "crm/auth/password_reset_subject.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("crm:password_reset_done")

    def form_valid(self, form):
        audit.log("security.password_reset_requested", "Password reset requested", request=self.request, security=True,
                  changes={"email": form.cleaned_data.get("email", "")})
        return super().form_valid(form)


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "crm/auth/password_reset_done.html"


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "crm/auth/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("crm:password_reset_complete")

    def form_valid(self, form):
        response = super().form_valid(form)
        audit.log("security.password_reset", "Password reset completed", request=self.request, actor=form.user, security=True)
        return response


class PasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    template_name = "crm/auth/password_reset_complete.html"
