import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse

from .mfa import has_confirmed_device
from .roles import mfa_required

EXEMPT_SUFFIXES = ("login/", "logout/", "mfa/", "password-reset/", "reset/")


class DashboardSecurityMiddleware:
    """Idle timeout and MFA enforcement for staff areas (dashboard and Django admin)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self._guard(request)
        return response or self.get_response(request)

    def _guard(self, request):
        path = request.path
        dashboard_root = reverse("crm:dashboard")
        admin_root = "/admin/"
        if not (path.startswith(dashboard_root) or path.startswith(admin_root)):
            return None
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated or not user.is_staff:
            return None

        now = int(time.time())
        idle_limit = getattr(settings, "CRM_IDLE_TIMEOUT_SECONDS", 1800)
        last = request.session.get("crm_last_activity")
        if last and now - int(last) > idle_limit:
            logout(request)
            messages.warning(request, "Your session expired after a period of inactivity. Please sign in again.")
            return redirect(f"{reverse('crm:login')}?{urlencode({'next': request.get_full_path()})}")
        request.session["crm_last_activity"] = now

        relative = path[len(dashboard_root):] if path.startswith(dashboard_root) else ""
        if relative.startswith(EXEMPT_SUFFIXES):
            return None
        if mfa_required(user) and not request.session.get("crm_mfa_verified"):
            target = "crm:mfa_verify" if has_confirmed_device(user) else "crm:mfa_setup"
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                from django.http import JsonResponse

                return JsonResponse({"error": "mfa_required"}, status=403)
            return redirect(f"{reverse(target)}?{urlencode({'next': request.get_full_path()})}")
        return None
