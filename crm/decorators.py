from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse

from .access import can_access_dashboard


def dashboard_view(*perms, any_of=False):
    """Require an authenticated staff user with dashboard access and the given permissions."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return redirect_to_login(request.get_full_path(), reverse("crm:login"))
            if not can_access_dashboard(user):
                raise PermissionDenied("Dashboard access is not enabled for this account.")
            if perms:
                checks = [user.has_perm(perm) for perm in perms]
                allowed = any(checks) if any_of else all(checks)
                if not allowed:
                    raise PermissionDenied("You do not have permission for this action.")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def is_ajax(request):
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def staff_post_limit(action, limit=40, seconds=60):
    """Cap repeated CRM writes per staff account. Login throttling stays in auth_views."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method == "POST" and request.user.is_authenticated:
                key = f"crm:rl:{action}:{request.user.pk}"
                count = cache.get(key, 0)
                if count >= limit:
                    messages.error(request, "Too many actions in a short time. Wait a minute and try again.")
                    nxt = request.POST.get("next", "")
                    if nxt.startswith("/dashboard/") and not nxt.startswith("//"):
                        return redirect(nxt)
                    return redirect("crm:dashboard")
                cache.set(key, count + 1, seconds)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
