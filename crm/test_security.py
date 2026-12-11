from datetime import timedelta

from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import Permission, User
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.test import RequestFactory, SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from config.security import INSECURE_SECRET, debug_lan_hosts, validate_runtime
from crm.admin import StaffUserAdmin
from crm.automation import retry_failed, run_cycle, send_visit_reminders
from crm.models import AutomationEvent, Notification, SiteVisit
from crm.tests import CRMTestCase


class ProductionSettingsTests(SimpleTestCase):
    def test_local_debug_allows_insecure_fallback(self):
        runtime = validate_runtime({"DJANGO_ENV": "development"})
        self.assertTrue(runtime["DEBUG"])
        self.assertEqual(runtime["SECRET_KEY"], INSECURE_SECRET)
        self.assertFalse(runtime["SECURE_SSL_REDIRECT"])
        self.assertFalse(runtime["SESSION_COOKIE_SECURE"])
        self.assertFalse(runtime["SECURE_HSTS_INCLUDE_SUBDOMAINS"])
        self.assertFalse(runtime["SECURE_HSTS_PRELOAD"])
        self.assertIsNone(runtime["SECURE_CROSS_ORIGIN_OPENER_POLICY"])
        self.assertIn("127.0.0.1", runtime["ALLOWED_HOSTS"])
        self.assertIn("localhost", runtime["ALLOWED_HOSTS"])
        for host in debug_lan_hosts():
            self.assertIn(host, runtime["ALLOWED_HOSTS"])

    def test_local_debug_keeps_lan_hosts_when_env_lists_an_old_ip(self):
        runtime = validate_runtime({
            "DJANGO_ENV": "development",
            "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost,192.168.68.70",
        })
        self.assertIn("192.168.68.70", runtime["ALLOWED_HOSTS"])
        for host in debug_lan_hosts():
            self.assertIn(host, runtime["ALLOWED_HOSTS"])

    def test_production_requires_secret_and_hosts(self):
        with self.assertRaises(ImproperlyConfigured):
            validate_runtime({"DJANGO_ENV": "production"})
        with self.assertRaises(ImproperlyConfigured):
            validate_runtime({
                "DJANGO_DEBUG": "0",
                "DJANGO_SECRET_KEY": INSECURE_SECRET,
                "DJANGO_ALLOWED_HOSTS": "example.com",
            })
        with self.assertRaises(ImproperlyConfigured):
            validate_runtime({
                "DJANGO_DEBUG": "0",
                "DJANGO_SECRET_KEY": "a" * 50,
            })

    def test_https_requires_csrf_origins_and_does_not_preload_hsts(self):
        with self.assertRaises(ImproperlyConfigured):
            validate_runtime({
                "DJANGO_DEBUG": "0",
                "DJANGO_SECRET_KEY": "a" * 50,
                "DJANGO_ALLOWED_HOSTS": "example.com",
                "DJANGO_SSL_REDIRECT": "1",
            })
        runtime = validate_runtime({
            "DJANGO_DEBUG": "0",
            "DJANGO_SECRET_KEY": "a" * 50,
            "DJANGO_ALLOWED_HOSTS": "example.com",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://example.com",
            "DJANGO_SSL_REDIRECT": "1",
            "DJANGO_HSTS_SECONDS": "86400",
        })
        self.assertTrue(runtime["SECURE_SSL_REDIRECT"])
        self.assertTrue(runtime["SESSION_COOKIE_SECURE"])
        self.assertTrue(runtime["CSRF_COOKIE_SECURE"])
        self.assertEqual(runtime["SECURE_HSTS_SECONDS"], 86400)
        self.assertFalse(runtime["SECURE_HSTS_INCLUDE_SUBDOMAINS"])
        self.assertFalse(runtime["SECURE_HSTS_PRELOAD"])
        self.assertEqual(runtime["SECURE_CROSS_ORIGIN_OPENER_POLICY"], "same-origin-allow-popups")
        self.assertFalse(runtime["TRUST_PROXY"])


class RolePermissionGapTests(CRMTestCase):
    def test_manager_can_open_security_log_and_team(self):
        self.login(self.manager)
        self.assertEqual(self.client.get(reverse("crm:audit_log")).status_code, 200)
        self.assertEqual(self.client.get(reverse("crm:team")).status_code, 200)
        self.assertTrue(self.manager.has_perm("crm.view_security_log"))
        self.assertTrue(self.manager.has_perm("auth.view_user"))

    def test_sales_agent_and_editor_cannot_open_security_or_team(self):
        for user in (self.agent, self.editor, self.seo):
            with self.subTest(user=user.username):
                self.login(user)
                self.assertEqual(self.client.get(reverse("crm:audit_log")).status_code, 403)
                self.assertEqual(self.client.get(reverse("crm:team")).status_code, 403)
                self.assertFalse(user.has_perm("crm.view_security_log"))
                self.assertFalse(user.has_perm("auth.view_user"))
                self.assertFalse(user.has_perm("auth.change_user"))
                self.assertFalse(user.has_perm("auth.add_user"))

    def test_agent_cannot_escalate_via_user_admin(self):
        self.login(self.agent)
        url = reverse("admin:auth_user_change", args=[self.agent.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        perm = Permission.objects.get(codename="view_security_log", content_type__app_label="crm")
        self.client.post(url, {
            "username": self.agent.username,
            "user_permissions": [perm.pk],
            "is_staff": "on",
            "is_active": "on",
        })
        self.assertFalse(self.agent.user_permissions.filter(pk=perm.pk).exists())

    def test_last_superuser_cannot_be_disabled(self):
        factory = RequestFactory()
        request = factory.post("/admin/")
        request.user = self.admin
        model_admin = StaffUserAdmin(User, AdminSite())
        obj = User.objects.get(pk=self.admin.pk)
        obj.is_active = False
        with self.assertRaises(PermissionDenied):
            model_admin.save_model(request, obj, form=None, change=True)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertTrue(self.admin.is_superuser)

    def test_second_superuser_can_be_deactivated(self):
        spare = User.objects.create_superuser("spare-root", "spare@example.com", "Str0ng-pass!")
        factory = RequestFactory()
        request = factory.post("/admin/")
        request.user = self.admin
        model_admin = StaffUserAdmin(User, AdminSite())
        spare.is_active = False
        model_admin.save_model(request, spare, form=None, change=True)
        spare.refresh_from_db()
        self.assertFalse(spare.is_active)


class OpenRedirectTests(CRMTestCase):
    def test_enquiry_rejects_offsite_next(self):
        response = self.client.post(reverse("inquiry"), {
            "name": "Meera Shah",
            "phone": "9876500001",
            "consent": "on",
            "intent": "callback",
            "next": "https://evil.example/phish",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("home"))


class AutomationSafetyTests(CRMTestCase):
    def test_unknown_rule_is_not_marked_successful(self):
        event = AutomationEvent.objects.create(
            rule="not_a_handler", summary="Unhandled", status="retry", attempts=1,
        )
        retry_failed()
        event.refresh_from_db()
        self.assertEqual(event.status, "retry")
        self.assertIn("No retry handler", event.last_error)
        self.assertEqual(event.attempts, 2)

    def test_visit_reminder_is_idempotent(self):
        visit = SiteVisit.objects.create(
            lead=self.lead_mine, agent=self.agent, project=self.project,
            scheduled_at=timezone.now() + timedelta(hours=2),
        )
        first = send_visit_reminders()
        second = send_visit_reminders()
        self.assertEqual(first, 1)
        self.assertEqual(second, 0)
        self.assertEqual(Notification.objects.filter(dedupe_key=f"gen:visit:{visit.pk}").count(), 1)

    def test_run_cycle_returns_counts_without_outbound_channels(self):
        result = run_cycle()
        self.assertEqual(set(result), {"retried", "reminders", "inactive", "visits"})
        for key in result:
            self.assertGreaterEqual(result[key], 0)
