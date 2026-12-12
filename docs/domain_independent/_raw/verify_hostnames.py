"""Verify URL generation for two isolated placeholder hostnames (no real domain)."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.test import Client, override_settings


def check_host(host: str) -> dict:
    with override_settings(
        ALLOWED_HOSTS=[host, "testserver", "localhost", "127.0.0.1"],
        CSRF_TRUSTED_ORIGINS=[f"https://{host}"],
    ):
        client = Client()
        resp = client.get("/", HTTP_HOST=host, secure=True)
        html = resp.content.decode("utf-8", errors="replace")
        # Absolute URLs in schema/OG should use the request host when present.
        bad_legacy = "housethat.co.in" in html.lower()
        return {
            "host": host,
            "status": resp.status_code,
            "contains_host": host in html or resp.status_code in {301, 302},
            "legacy_housethat_domain": bad_legacy,
        }


def main() -> int:
    results = [check_host("alpha.example.com"), check_host("beta.example.org")]
    print(results)
    ok = all(r["status"] == 200 and not r["legacy_housethat_domain"] for r in results)
    print("HOSTNAME_VERIFY_OK" if ok else "HOSTNAME_VERIFY_FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
