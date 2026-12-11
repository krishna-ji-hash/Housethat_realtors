from django.db.utils import OperationalError, ProgrammingError
from django.http import HttpResponsePermanentRedirect, HttpResponseRedirect


class SecurityHeadersMiddleware:
    """Best-practice response headers that are safe on HTTP and HTTPS."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()",
        )
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", "same-origin")
        return response


class SEORedirectMiddleware:
    """Apply active seo_redirects (and legacy realty redirects) before views."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if path.startswith(("/dashboard", "/admin", "/static", "/media", "/__")):
            return self.get_response(request)
        normalized = path.rstrip("/") or "/"
        candidates = {path, normalized, normalized + "/"}
        rule = None
        try:
            from .models import SEORedirect

            rule = (
                SEORedirect.objects.filter(is_active=True, from_path__in=candidates)
                .only("to_url", "is_permanent")
                .first()
            )
        except (OperationalError, ProgrammingError):
            rule = None
        if rule is None:
            try:
                from realty.models import SEORedirect as LegacyRedirect

                rule = (
                    LegacyRedirect.objects.filter(is_active=True, from_path__in=candidates)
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
