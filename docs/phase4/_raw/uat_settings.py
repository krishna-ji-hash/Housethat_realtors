"""Temporary settings for Phase 4 UAT against isolated SQLite clone only."""
from config.settings import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": r"D:\Housethat-Realtors\docs\phase4\_raw\uat_isolated.sqlite3",
    }
}
# Keep MFA off for local UAT unless a case explicitly overrides.
CRM_REQUIRE_MFA = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
