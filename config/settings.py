import os
from pathlib import Path

from .security import validate_runtime

BASE_DIR = Path(__file__).resolve().parent.parent

_runtime = validate_runtime()
SECRET_KEY = _runtime["SECRET_KEY"]
DEBUG = _runtime["DEBUG"]
ALLOWED_HOSTS = _runtime["ALLOWED_HOSTS"]
CSRF_TRUSTED_ORIGINS = _runtime["CSRF_TRUSTED_ORIGINS"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "django.contrib.sites",
    "django.contrib.humanize",
    "realty.apps.RealtyConfig",
    "crm",
    "seo.apps.SeoConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "seo.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "seo.middleware.SEORedirectMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "crm.middleware.DashboardSecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
SITE_ID = 1

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "realty.context_processors.site_chrome",
                "crm.context_processors.dashboard_chrome",
            ]
        },
    }
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

if os.getenv("DATABASE_URL", "").startswith("postgres"):
    import dj_database_url

    DATABASES = {"default": dj_database_url.config(conn_max_age=60, conn_health_checks=True)}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "crm:login"
LOGIN_REDIRECT_URL = "crm:dashboard"

AUTHENTICATION_BACKENDS = [
    "crm.backends.CaseInsensitiveModelBackend",
]

# Staff sessions: absolute lifetime, browser-close expiry and an idle timeout enforced by
# crm.middleware.DashboardSecurityMiddleware for /dashboard/ and /admin/.
SESSION_COOKIE_AGE = int(os.getenv("DJANGO_SESSION_SECONDS", str(8 * 3600)))
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SAMESITE = "Lax"
CRM_IDLE_TIMEOUT_SECONDS = int(os.getenv("CRM_IDLE_TIMEOUT_SECONDS", "1800"))
CRM_REQUIRE_MFA = os.getenv("CRM_REQUIRE_MFA", "False").lower() == "true"
PASSWORD_RESET_TIMEOUT = 60 * 60

# Notification and audit retention (applied by `manage.py crm_cleanup`).
CRM_NOTIFICATION_READ_RETENTION_DAYS = 30
CRM_NOTIFICATION_MAX_RETENTION_DAYS = 90
CRM_AUDIT_RETENTION_DAYS = int(os.getenv("CRM_AUDIT_RETENTION_DAYS", "365"))
CRM_ALERT_REFRESH_SECONDS = 120

EMAIL_BACKEND = os.getenv(
    "DJANGO_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend" if DEBUG else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.getenv("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("DJANGO_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("DJANGO_EMAIL_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("DJANGO_EMAIL_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("DJANGO_EMAIL_TLS", "1") == "1"
DEFAULT_FROM_EMAIL = os.getenv("DJANGO_DEFAULT_FROM_EMAIL", "HouseThat Realtors <no-reply@localhost>")

SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
SECURE_SSL_REDIRECT = _runtime["SECURE_SSL_REDIRECT"]
SESSION_COOKIE_SECURE = _runtime["SESSION_COOKIE_SECURE"]
CSRF_COOKIE_SECURE = _runtime["CSRF_COOKIE_SECURE"]
SECURE_HSTS_SECONDS = _runtime["SECURE_HSTS_SECONDS"]
SECURE_HSTS_INCLUDE_SUBDOMAINS = _runtime["SECURE_HSTS_INCLUDE_SUBDOMAINS"]
SECURE_HSTS_PRELOAD = _runtime["SECURE_HSTS_PRELOAD"]
# None on localhost/DEBUG so browsers do not warn about untrustworthy origins.
SECURE_CROSS_ORIGIN_OPENER_POLICY = _runtime["SECURE_CROSS_ORIGIN_OPENER_POLICY"]
if _runtime["TRUST_PROXY"]:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

GOOGLE_SITE_VERIFICATION = os.getenv("GOOGLE_SITE_VERIFICATION", "")
GA_MEASUREMENT_ID = os.getenv("GA_MEASUREMENT_ID", "")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "{levelname} {asctime} {name} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["console"], "level": "INFO" if not DEBUG else "WARNING"},
    "loggers": {
        "django.security": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "crm.automation": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}
