from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect
from django.db.utils import OperationalError, ProgrammingError


class SEORedirectMiddleware:
    """Apply active SEORedirect rows before view resolution."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if path.startswith(("/dashboard", "/admin", "/static", "/media", "/__")):
            return self.get_response(request)
        normalized = path.rstrip("/") or "/"
        try:
            from .models import SEORedirect

            rule = (
                SEORedirect.objects.filter(is_active=True, from_path__in={path, normalized, normalized + "/"})
                .only("to_url", "is_permanent")
                .first()
            )
        except (OperationalError, ProgrammingError):
            rule = None
        if rule:
            target = rule.resolve_target(request)
            if rule.is_permanent:
                return HttpResponsePermanentRedirect(target)
            return HttpResponseRedirect(target)
        return self.get_response(request)
