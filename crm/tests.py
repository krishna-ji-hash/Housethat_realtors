from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from realty.models import Builder, Lead, Location, Project

from . import mfa
from .models import AuditLog, AutomationEvent, AutomationRule, FollowUpTask, MFADevice, Notification, SiteVisit
from .notifications import cleanup, notify, refresh_generated_alerts, resolve_link
from .roles import CONTENT_EDITOR, MANAGER, SALES_AGENT, SEO_MANAGER, ensure_roles


def make_user(username, role=None, superuser=False):
    user = User.objects.create_user(username, f"{username}@example.com", "Str0ng-pass!", is_staff=True, first_name=username.title())
    if superuser:
        user.is_superuser = True
        user.save()
    if role:
        user.groups.add(Group.objects.get(name=role))
    return User.objects.get(pk=user.pk)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class CRMTestCase(TestCase):
    def setUp(self):
        cache.clear()
        ensure_roles()
        self.admin = make_user("root", superuser=True)
        self.manager = make_user("maya", MANAGER)
        self.agent = make_user("arjun", SALES_AGENT)
        self.other_agent = make_user("bela", SALES_AGENT)
        self.editor = make_user("esha", CONTENT_EDITOR)
        self.seo = make_user("sohan", SEO_MANAGER)
        self.builder = Builder.objects.create(name="Acme Developers", slug="acme")
        self.location = Location.objects.create(name="Sector 150", slug="sector-150")
        self.project = Project.objects.create(
            name="Acme Heights", slug="acme-heights", builder=self.builder, location=self.location,
            price_from=12500000, is_published=True,
        )
        self.lead_mine = Lead.objects.create(name="Ravi Kumar", phone="9876543210", assigned_to=self.agent, project=self.project)
        self.lead_other = Lead.objects.create(name="Neha Singh", phone="9876500000", assigned_to=self.other_agent)
        self.lead_unassigned = Lead.objects.create(name="Open Lead", phone="9811111111")

    def login(self, user, mfa_verified=True):
        self.client.force_login(user)
        session = self.client.session
        session["crm_mfa_verified"] = mfa_verified
        session.save()


class RolePermissionTests(CRMTestCase):
    def test_catalog_delete_perms_on_editor_and_manager(self):
        for user, needed in (
            (self.editor, (
                "realty.delete_project",
                "realty.delete_builder",
                "realty.delete_location",
                "realty.delete_article",
                "realty.delete_testimonial",
            )),
            (self.manager, (
                "realty.delete_project",
                "realty.delete_builder",
                "realty.delete_location",
                "realty.delete_article",
                "realty.delete_testimonial",
                "crm.delete_sitevisit",
            )),
            (self.agent, ("crm.delete_sitevisit",)),
        ):
            for perm in needed:
                self.assertTrue(user.has_perm(perm), f"{user.username} missing {perm}")


class AuthenticationTests(CRMTestCase):
    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("crm:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("crm:login"), response["Location"])

    def test_non_staff_cannot_access(self):
        public = User.objects.create_user("visitor", password="Str0ng-pass!")
        self.client.force_login(public)
        self.assertEqual(self.client.get(reverse("crm:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("crm:lead_list")).status_code, 403)

    def test_login_flow_for_agent_and_audit(self):
        response = self.client.post(reverse("crm:login"), {"username": "arjun", "password": "Str0ng-pass!"})
        self.assertRedirects(response, reverse("crm:dashboard"), fetch_redirect_response=False)
        self.assertTrue(AuditLog.objects.filter(action="auth.login", actor=self.agent).exists())

    def test_login_username_is_case_insensitive(self):
        response = self.client.post(reverse("crm:login"), {"username": "ArJuN", "password": "Str0ng-pass!"})
        self.assertRedirects(response, reverse("crm:dashboard"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.agent.pk)

    def test_login_throttle_locks_after_failures(self):
        for _ in range(5):
            self.client.post(reverse("crm:login"), {"username": "arjun", "password": "wrong"})
        response = self.client.post(reverse("crm:login"), {"username": "arjun", "password": "Str0ng-pass!"})
        self.assertContains(response, "Too many failed attempts")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.login(self.agent)
        self.assertEqual(self.client.get(reverse("crm:logout")).status_code, 405)
        self.client.post(reverse("crm:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(CRM_IDLE_TIMEOUT_SECONDS=60)
    def test_idle_timeout_logs_out(self):
        self.login(self.agent)
        session = self.client.session
        session["crm_last_activity"] = int(timezone.now().timestamp()) - 120
        session.save()
        response = self.client.get(reverse("crm:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_admin_login_redirects_to_dashboard_login(self):
        response = self.client.get("/admin/login/?next=/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith(reverse("crm:login")))

    def test_short_login_paths_redirect_to_dashboard_login(self):
        for path in ("/login/", "/accounts/login/"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response["Location"].startswith(reverse("crm:login")))

    def test_admin_home_opens_dashboard_but_model_admin_stays(self):
        self.login(self.admin)
        self.assertRedirects(self.client.get("/admin/"), reverse("crm:dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.client.get("/admin/realty/").status_code, 200)

    def test_password_reset_only_emails_staff(self):
        from django.core import mail

        User.objects.create_user("public", "public@example.com", "Str0ng-pass!")
        self.client.post(reverse("crm:password_reset"), {"email": "public@example.com"})
        self.assertEqual(len(mail.outbox), 0)
        self.client.post(reverse("crm:password_reset"), {"email": "arjun@example.com"})
        self.assertEqual(len(mail.outbox), 1)


@override_settings(CRM_REQUIRE_MFA=True)
class MFATests(CRMTestCase):
    def test_privileged_user_must_set_up_mfa(self):
        self.login(self.manager, mfa_verified=False)
        response = self.client.get(reverse("crm:lead_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("crm:mfa_setup"), response["Location"])

    def test_agent_not_forced_into_mfa(self):
        self.login(self.agent, mfa_verified=False)
        self.assertEqual(self.client.get(reverse("crm:dashboard")).status_code, 200)

    def test_full_totp_login(self):
        device = MFADevice.objects.create(user=self.manager, secret=mfa.new_secret(), confirmed_at=timezone.now())
        response = self.client.post(reverse("crm:login"), {"username": "maya", "password": "Str0ng-pass!"})
        self.assertRedirects(response, reverse("crm:mfa_verify"), fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)
        bad = self.client.post(reverse("crm:mfa_verify"), {"code": "000000" if mfa.totp(device.secret) != "000000" else "111111"})
        self.assertContains(bad, "not valid")
        ok = self.client.post(reverse("crm:mfa_verify"), {"code": mfa.totp(device.secret)})
        self.assertRedirects(ok, reverse("crm:dashboard"), fetch_redirect_response=False)
        self.assertTrue(self.client.session["crm_mfa_verified"])
        self.assertEqual(self.client.get(reverse("crm:dashboard")).status_code, 200)

    def test_totp_code_cannot_be_replayed(self):
        device = MFADevice.objects.create(user=self.manager, secret=mfa.new_secret(), confirmed_at=timezone.now())
        code = mfa.totp(device.secret)
        self.assertTrue(mfa.verify_totp(device, code))
        self.assertFalse(mfa.verify_totp(device, code))

    def test_setup_and_recovery_code(self):
        self.login(self.manager, mfa_verified=False)
        self.client.get(reverse("crm:mfa_setup"))
        device = MFADevice.objects.get(user=self.manager)
        response = self.client.post(reverse("crm:mfa_setup"), {"code": mfa.totp(device.secret)})
        self.assertContains(response, "Save your recovery codes")
        codes = mfa.issue_recovery_codes(self.manager)
        self.assertTrue(mfa.use_recovery_code(self.manager, codes[0]))
        self.assertFalse(mfa.use_recovery_code(self.manager, codes[0]))

    def test_privileged_cannot_disable_mfa(self):
        MFADevice.objects.create(user=self.manager, secret=mfa.new_secret(), confirmed_at=timezone.now())
        self.login(self.manager)
        self.client.post(reverse("crm:mfa_disable"))
        self.assertTrue(MFADevice.objects.filter(user=self.manager).exists())

    @override_settings(CRM_REQUIRE_MFA=False)
    def test_mfa_not_forced_when_disabled(self):
        self.login(self.manager, mfa_verified=False)
        self.assertEqual(self.client.get(reverse("crm:dashboard")).status_code, 200)


class LeadAccessTests(CRMTestCase):
    def test_agent_sees_only_own_leads(self):
        self.login(self.agent)
        response = self.client.get(reverse("crm:lead_list"))
        self.assertContains(response, "Ravi Kumar")
        self.assertNotContains(response, "Neha Singh")
        self.assertNotContains(response, "Open Lead")

    def test_agent_gets_404_for_other_agents_lead(self):
        self.login(self.agent)
        self.assertEqual(self.client.get(reverse("crm:lead_detail", args=[self.lead_other.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("crm:lead_stage", args=[self.lead_other.pk]), {"stage": "won"}).status_code, 404)
        self.lead_other.refresh_from_db()
        self.assertEqual(self.lead_other.stage, "new")

    def test_agent_cannot_assign(self):
        self.login(self.agent)
        response = self.client.post(reverse("crm:lead_assign", args=[self.lead_mine.pk]), {"assigned_to": self.other_agent.pk})
        self.assertEqual(response.status_code, 403)
        self.lead_mine.refresh_from_db()
        self.assertEqual(self.lead_mine.assigned_to, self.agent)
        self.assertTrue(AuditLog.objects.filter(action="security.permission_denied", actor=self.agent).exists())

    def test_manager_assigns_and_assignee_notified(self):
        self.login(self.manager)
        self.client.post(reverse("crm:lead_assign", args=[self.lead_unassigned.pk]), {"assigned_to": self.agent.pk})
        self.lead_unassigned.refresh_from_db()
        self.assertEqual(self.lead_unassigned.assigned_to, self.agent)
        self.assertTrue(Notification.objects.filter(recipient=self.agent, category="lead_assigned").exists())
        self.assertTrue(AuditLog.objects.filter(action="lead.assigned").exists())

    def test_cannot_assign_to_non_staff(self):
        outsider = User.objects.create_user("outsider", password="Str0ng-pass!")
        self.login(self.manager)
        self.client.post(reverse("crm:lead_assign", args=[self.lead_unassigned.pk]), {"assigned_to": outsider.pk})
        self.lead_unassigned.refresh_from_db()
        self.assertIsNone(self.lead_unassigned.assigned_to)

    def test_stage_change_records_history(self):
        self.login(self.agent)
        self.client.post(reverse("crm:lead_stage", args=[self.lead_mine.pk]), {"stage": "won", "follow_up_at": ""})
        self.lead_mine.refresh_from_db()
        self.assertEqual(self.lead_mine.stage, "won")
        self.assertTrue(AuditLog.objects.filter(action="lead.won", target_id=self.lead_mine.pk).exists())

    def test_kanban_ajax_stage_change(self):
        self.login(self.agent)
        response = self.client.post(
            reverse("crm:lead_stage", args=[self.lead_mine.pk]),
            {"stage": "contacted"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.lead_mine.refresh_from_db()
        self.assertEqual(self.lead_mine.stage, "contacted")

    def test_lead_export_csv(self):
        self.login(self.manager)
        response = self.client.get(reverse("crm:lead_export"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn("Ravi Kumar", response.content.decode())

    def test_agent_creates_lead_owned_by_self(self):
        self.login(self.agent)
        self.client.post(reverse("crm:lead_create"), {
            "name": "Walk In", "phone": "9822222222", "source": "Walk-in", "intent": "inquiry", "stage": "new",
        })
        lead = Lead.objects.get(name="Walk In")
        self.assertEqual(lead.assigned_to, self.agent)

    def test_archive_hides_lead(self):
        self.login(self.agent)
        self.client.post(reverse("crm:lead_archive", args=[self.lead_mine.pk]))
        self.lead_mine.refresh_from_db()
        self.assertIsNotNone(self.lead_mine.archived_at)
        self.assertNotContains(self.client.get(reverse("crm:lead_list")), "Ravi Kumar")

    def test_content_editor_has_no_lead_access(self):
        self.login(self.editor)
        self.assertEqual(self.client.get(reverse("crm:lead_list")).status_code, 403)


class SiteVisitTests(CRMTestCase):
    def test_agent_schedules_visit_for_own_lead_only(self):
        self.login(self.agent)
        when = (timezone.localtime() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("crm:visit_create"), {"lead": self.lead_other.pk, "scheduled_at": when, "status": "scheduled"})
        self.assertFalse(SiteVisit.objects.filter(lead=self.lead_other).exists())
        self.client.post(reverse("crm:visit_create"), {"lead": self.lead_mine.pk, "project": self.project.pk, "scheduled_at": when, "status": "scheduled"})
        visit = SiteVisit.objects.get(lead=self.lead_mine)
        self.assertEqual(visit.agent, self.agent)
        self.lead_mine.refresh_from_db()
        self.assertEqual(self.lead_mine.stage, "visit")

    def test_past_visit_rejected(self):
        self.login(self.agent)
        when = (timezone.localtime() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("crm:visit_create"), {"lead": self.lead_mine.pk, "scheduled_at": when, "status": "scheduled"})
        self.assertFalse(SiteVisit.objects.exists())

    def test_agent_cannot_edit_other_agents_visit(self):
        visit = SiteVisit.objects.create(lead=self.lead_other, agent=self.other_agent, scheduled_at=timezone.now() + timedelta(days=1))
        self.login(self.agent)
        self.assertEqual(self.client.post(reverse("crm:visit_status", args=[visit.pk]), {"status": "completed"}).status_code, 404)

    def test_reschedule_stores_previous_slot_and_rejects_duplicate_complete(self):
        visit = SiteVisit.objects.create(
            lead=self.lead_mine, agent=self.agent, project=self.project,
            scheduled_at=timezone.now() + timedelta(days=2),
        )
        self.login(self.agent)
        later = timezone.localtime(visit.scheduled_at + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("crm:visit_edit", args=[visit.pk]), {
            "lead": self.lead_mine.pk, "project": self.project.pk, "scheduled_at": later, "status": "scheduled",
        })
        visit.refresh_from_db()
        self.assertEqual(visit.status, "rescheduled")
        self.assertIsNotNone(visit.previous_scheduled_at)
        self.client.post(reverse("crm:visit_status", args=[visit.pk]), {
            "status": "completed", "feedback": "Liked the 3 BHK", "next_action": "Send payment plan",
        })
        visit.refresh_from_db()
        self.assertEqual(visit.status, "completed")
        self.assertEqual(visit.feedback, "Liked the 3 BHK")
        self.assertTrue(FollowUpTask.objects.filter(lead=self.lead_mine, title="Send payment plan").exists())
        self.client.post(reverse("crm:visit_status", args=[visit.pk]), {"status": "cancelled"})
        visit.refresh_from_db()
        self.assertEqual(visit.status, "completed")
        self.assertEqual(self.client.get(reverse("crm:visit_detail", args=[visit.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("crm:visit_calendar")).status_code, 200)

    def test_agent_cannot_see_other_agents_visit_detail(self):
        visit = SiteVisit.objects.create(lead=self.lead_other, agent=self.other_agent, scheduled_at=timezone.now() + timedelta(days=1))
        self.login(self.agent)
        self.assertEqual(self.client.get(reverse("crm:visit_detail", args=[visit.pk])).status_code, 404)


class FollowUpAndAutomationTests(CRMTestCase):
    def test_stage_change_creates_followup_and_agent_cannot_complete_foreign_task(self):
        self.login(self.agent)
        self.client.post(reverse("crm:lead_stage", args=[self.lead_mine.pk]), {"stage": "contacted"})
        task = FollowUpTask.objects.get(lead=self.lead_mine, status="open")
        self.assertEqual(task.title, "Qualify requirement")
        self.assertTrue(AutomationEvent.objects.filter(rule="stage_transition", target_id=self.lead_mine.pk).exists())
        self.client.post(reverse("crm:task_status", args=[task.pk]), {"status": "done"})
        task.refresh_from_db()
        self.assertEqual(task.status, "done")
        self.assertEqual(task.completed_by, self.agent)
        foreign = FollowUpTask.objects.create(
            lead=self.lead_other, title="Call Neha", due_at=timezone.now() + timedelta(hours=2),
            assigned_to=self.other_agent,
        )
        self.assertEqual(self.client.post(reverse("crm:task_status", args=[foreign.pk]), {"status": "done"}).status_code, 404)
        foreign.refresh_from_db()
        self.assertEqual(foreign.status, "open")

    def test_duplicate_task_complete_is_idempotent(self):
        task = FollowUpTask.objects.create(
            lead=self.lead_mine, title="Call Ravi", due_at=timezone.now() + timedelta(hours=1),
            assigned_to=self.agent,
        )
        self.login(self.agent)
        self.client.post(reverse("crm:task_status", args=[task.pk]), {"status": "done"})
        self.client.post(reverse("crm:task_status", args=[task.pk]), {"status": "done"})
        task.refresh_from_db()
        self.assertEqual(task.status, "done")
        self.assertEqual(FollowUpTask.objects.filter(pk=task.pk, status="done").count(), 1)

    def test_editor_cannot_open_tasks_or_automation(self):
        self.login(self.editor)
        self.assertEqual(self.client.get(reverse("crm:task_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("crm:automation_log")).status_code, 403)

    def test_won_lead_cancels_open_tasks(self):
        FollowUpTask.objects.create(
            lead=self.lead_mine, title="Call Ravi", due_at=timezone.now() + timedelta(hours=1),
            assigned_to=self.agent,
        )
        self.login(self.agent)
        self.client.post(reverse("crm:lead_stage", args=[self.lead_mine.pk]), {"stage": "won", "follow_up_at": ""})
        self.assertFalse(FollowUpTask.objects.filter(lead=self.lead_mine, status="open").exists())

    def test_automation_retry_and_reminders(self):
        from django.core.management import call_command

        from .automation import retry_failed, send_task_reminders

        lead = self.lead_mine
        event = AutomationEvent.objects.create(
            rule="followup_create", status="retry", summary="Failed", payload={"stage": "new"},
            attempts=1, target_id=lead.pk,
        )
        from django.contrib.contenttypes.models import ContentType
        event.target_type = ContentType.objects.get_for_model(Lead)
        event.save()
        retry_failed()
        event.refresh_from_db()
        self.assertEqual(event.status, "ok")
        task = FollowUpTask.objects.create(
            lead=lead, title="Call now", due_at=timezone.now() + timedelta(minutes=30),
            assigned_to=self.agent, status="open",
        )
        send_task_reminders()
        self.assertTrue(Notification.objects.filter(recipient=self.agent, category="task_due", target_id=task.pk).exists())
        reminder_logs = AutomationEvent.objects.filter(rule="followup_reminder").count()
        send_task_reminders()
        self.assertEqual(Notification.objects.filter(recipient=self.agent, category="task_due", target_id=task.pk).count(), 1)
        self.assertEqual(AutomationEvent.objects.filter(rule="followup_reminder").count(), reminder_logs)
        call_command("crm_run_automation")
        call_command("crm_run_automation")

    def test_unhandled_retry_event_is_not_marked_ok(self):
        from .automation import retry_failed

        event = AutomationEvent.objects.create(
            rule="unknown_rule", status="retry", summary="Nope", attempts=1, last_error="boom",
        )
        retry_failed()
        event.refresh_from_db()
        self.assertEqual(event.status, "retry")
        self.assertIn("No retry handler", event.last_error)
        event.attempts = 2
        event.save(update_fields=["attempts"])
        retry_failed()
        event.refresh_from_db()
        self.assertEqual(event.status, "failed")
        self.assertEqual(event.attempts, 3)

    def test_inactive_stage_rule_skips_followup(self):
        from .automation import ensure_preset_rules

        ensure_preset_rules()
        AutomationRule.objects.filter(code="stage_followup").update(is_active=False)
        self.login(self.agent)
        self.client.post(reverse("crm:lead_stage", args=[self.lead_mine.pk]), {"stage": "contacted"})
        self.assertFalse(FollowUpTask.objects.filter(lead=self.lead_mine).exists())

    def test_manager_toggles_rule_agent_cannot(self):
        from .automation import ensure_preset_rules

        ensure_preset_rules()
        rule = AutomationRule.objects.get(code="inactivity_alert")
        self.login(self.agent)
        self.assertEqual(self.client.post(reverse("crm:automation_toggle", args=[rule.pk]), {"active": "0"}).status_code, 403)
        self.login(self.manager)
        self.client.post(reverse("crm:automation_toggle", args=[rule.pk]), {"active": "0"})
        rule.refresh_from_db()
        self.assertFalse(rule.is_active)
        response = self.client.get(reverse("crm:automation_log"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Lead Auto Assignment")

    def test_nested_automation_is_skipped(self):
        from . import automation

        automation._run.depth = 1
        automation.on_stage_change(self.lead_mine, "new")
        automation._run.depth = 0
        self.assertTrue(AutomationEvent.objects.filter(rule="loop_guard").exists())
        self.assertFalse(FollowUpTask.objects.filter(lead=self.lead_mine).exists())


class NotificationTests(CRMTestCase):
    def test_link_rechecks_access(self):
        note = notify([self.agent], level="info", category="test", title="Lead", target=self.lead_mine)[0]
        self.assertEqual(resolve_link(note, self.agent), reverse("crm:lead_detail", args=[self.lead_mine.pk]))
        self.lead_mine.assigned_to = self.other_agent
        self.lead_mine.save()
        self.assertIsNone(resolve_link(note, self.agent))
        self.login(self.agent)
        response = self.client.get(reverse("crm:notification_open", args=[note.pk]))
        self.assertRedirects(response, reverse("crm:notifications"), fetch_redirect_response=False)

    def test_cannot_open_or_dismiss_someone_elses_notification(self):
        note = notify([self.other_agent], level="info", category="test", title="Theirs", target=self.lead_other)[0]
        self.login(self.agent)
        self.assertEqual(self.client.get(reverse("crm:notification_open", args=[note.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("crm:notification_dismiss", args=[note.pk])).status_code, 404)

    def test_route_link_requires_permission(self):
        note = notify([self.editor], level="warning", category="test", title="Leads", link_route="crm:lead_list")[0]
        self.assertIsNone(resolve_link(note, self.editor))

    def test_read_dismiss_and_count(self):
        note = notify([self.agent], level="success", category="test", title="Saved")[0]
        self.login(self.agent)
        response = self.client.post(reverse("crm:notification_read", args=[note.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.json()["unread"], 0)
        note.refresh_from_db()
        self.assertTrue(note.is_read)
        self.client.post(reverse("crm:notification_dismiss", args=[note.pk]))
        self.assertFalse(self.client.get(reverse("crm:notification_panel")).json()["html"].count("Saved"))

    def test_generated_alerts_reflect_real_data_and_resolve(self):
        refresh_generated_alerts(self.manager, force=True)
        alert = Notification.objects.get(recipient=self.manager, dedupe_key="gen:unassigned")
        self.assertIn("1 lead is unassigned", alert.title)
        self.lead_unassigned.assigned_to = self.agent
        self.lead_unassigned.save()
        refresh_generated_alerts(self.manager, force=True)
        self.assertFalse(Notification.objects.filter(recipient=self.manager, dedupe_key="gen:unassigned").exists())

    def test_overdue_followup_alert_for_owner(self):
        self.lead_mine.follow_up_at = timezone.now() - timedelta(hours=3)
        self.lead_mine.save()
        refresh_generated_alerts(self.agent, force=True)
        self.assertTrue(Notification.objects.filter(recipient=self.agent, category="followup_overdue").exists())
        refresh_generated_alerts(self.other_agent, force=True)
        self.assertFalse(Notification.objects.filter(recipient=self.other_agent, category="followup_overdue").exists())

    def test_no_alerts_without_data(self):
        Lead.objects.all().delete()
        Project.objects.update(rera_number="RERA1", description="Verified", image="projects/x.jpg")
        refresh_generated_alerts(self.manager, force=True)
        self.assertFalse(Notification.objects.filter(recipient=self.manager).exists())

    def test_retention_cleanup(self):
        now = timezone.now()
        old_read = Notification.objects.create(recipient=self.agent, title="old", category="t", is_read=True, read_at=now - timedelta(days=40))
        expired = Notification.objects.create(recipient=self.agent, title="exp", category="t", expires_at=now - timedelta(minutes=1))
        dismissed = Notification.objects.create(recipient=self.agent, title="dis", category="t", dismissed_at=now - timedelta(days=8))
        ancient = Notification.objects.create(recipient=self.agent, title="anc", category="t", created_at=now - timedelta(days=91))
        fresh = Notification.objects.create(recipient=self.agent, title="new", category="t")
        cleanup(now)
        remaining = set(Notification.objects.values_list("pk", flat=True))
        self.assertEqual(remaining, {fresh.pk})
        self.assertNotIn(old_read.pk, remaining)
        self.assertNotIn(expired.pk, remaining)
        self.assertNotIn(dismissed.pk, remaining)
        self.assertNotIn(ancient.pk, remaining)


class MetricsTests(CRMTestCase):
    def test_kpis_count_real_records(self):
        self.lead_mine.stage = "won"
        self.lead_mine.save()
        SiteVisit.objects.create(lead=self.lead_mine, agent=self.agent, scheduled_at=timezone.now() + timedelta(hours=5))
        self.login(self.manager)
        response = self.client.get(reverse("crm:dashboard"))
        html = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assertIn("New Leads", html)
        from .metrics import kpis, period_from_request
        from django.test import RequestFactory

        cards = {c["key"]: c for c in kpis(self.manager, period_from_request(RequestFactory().get("/")))}
        self.assertEqual(cards["leads"]["value"], 3)
        self.assertEqual(cards["deals"]["value"], 1)
        self.assertEqual(cards["conversion"]["value"], 33.3)
        self.assertEqual(cards["projects"]["value"], 1)
        self.assertEqual(cards["visits"]["value"], 1)

    def test_agent_kpis_scoped_to_own_leads(self):
        from .metrics import kpis, period_from_request
        from django.test import RequestFactory

        cards = {c["key"]: c for c in kpis(self.agent, period_from_request(RequestFactory().get("/")))}
        self.assertEqual(cards["leads"]["value"], 1)

    def test_editor_dashboard_hides_lead_widgets(self):
        self.login(self.editor)
        response = self.client.get(reverse("crm:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Recent Enquiries")
        self.assertNotContains(response, "Ravi Kumar")


class CatalogPermissionTests(CRMTestCase):
    def test_seo_manager_only_changes_seo_fields(self):
        self.login(self.seo)
        response = self.client.post(reverse("crm:project_edit", args=[self.project.slug]), {
            "seo_title": "Acme Heights | 3 BHK", "seo_description": "Homes in Sector 150", "name": "Hacked", "price_from": 1,
        })
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertEqual(self.project.seo_title, "Acme Heights | 3 BHK")
        self.assertEqual(self.project.name, "Acme Heights")

    def test_seo_manager_cannot_create_or_archive(self):
        self.login(self.seo)
        self.assertEqual(self.client.get(reverse("crm:project_create")).status_code, 403)
        self.assertEqual(self.client.post(reverse("crm:project_archive", args=[self.project.pk])).status_code, 403)

    def test_editor_archives_project_and_it_leaves_website(self):
        self.login(self.editor)
        self.client.post(reverse("crm:project_archive", args=[self.project.pk]))
        self.project.refresh_from_db()
        self.assertIsNotNone(self.project.archived_at)
        self.assertFalse(self.project.is_published)

    def test_agent_cannot_edit_projects(self):
        self.login(self.agent)
        self.assertEqual(self.client.get(reverse("crm:project_edit", args=[self.project.slug])).status_code, 403)

    def test_security_log_restricted(self):
        self.login(self.agent)
        self.assertEqual(self.client.get(reverse("crm:audit_log")).status_code, 403)
        self.login(self.admin)
        self.assertEqual(self.client.get(reverse("crm:audit_log")).status_code, 200)
        self.login(self.manager)
        self.assertEqual(self.client.get(reverse("crm:audit_log")).status_code, 200)


class PageRenderTests(CRMTestCase):
    """Every dashboard page renders for each role it is meant for, with no server errors."""

    PAGES = [
        "crm:dashboard", "crm:lead_list", "crm:lead_pipeline", "crm:customer_list", "crm:lead_create",
        "crm:visit_list", "crm:visit_create", "crm:visit_calendar", "crm:task_list", "crm:automation_log",
        "crm:project_list", "crm:project_create", "crm:builder_list",
        "crm:builder_create", "crm:location_list", "crm:location_create", "crm:article_list", "crm:article_create", "crm:story_create", "crm:media_library",
        "crm:testimonial_list", "crm:testimonial_create", "crm:seo_manager", "crm:notifications", "crm:activity",
        "crm:reports", "crm:team", "crm:audit_log", "crm:account_security", "crm:password_change", "crm:inventory",
        "crm:lead_calendar", "crm:amenity_list",
    ]

    def test_superuser_pages(self):
        SiteVisit.objects.create(lead=self.lead_mine, agent=self.agent, project=self.project, scheduled_at=timezone.now() + timedelta(days=1))
        refresh_generated_alerts(self.admin, force=True)
        self.login(self.admin)
        for name in self.PAGES:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        for url in [
            reverse("crm:lead_detail", args=[self.lead_mine.pk]), reverse("crm:lead_edit", args=[self.lead_mine.pk]),
            reverse("crm:project_edit", args=[self.project.slug]), reverse("crm:search") + "?q=Ravi",
            reverse("crm:dashboard") + "?range=custom&start=2026-01-01&end=2026-03-01",
            reverse("crm:reports") + "?tab=agents", reverse("crm:reports") + "?tab=status",
            reverse("crm:lead_list") + "?owner=unassigned&stage=new&sort=name",
            reverse("crm:lead_export"), reverse("crm:reports_export"),
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_role_dashboards_render(self):
        for user in (self.agent, self.editor, self.seo):
            with self.subTest(user=user.username):
                self.login(user)
                self.assertEqual(self.client.get(reverse("crm:dashboard")).status_code, 200)

    def test_sidebar_hides_unauthorised_sections(self):
        self.login(self.agent)
        html = self.client.get(reverse("crm:dashboard")).content.decode()
        self.assertIn("Site Visit", html)
        self.assertIn("Follow-up Tasks", html)
        self.assertIn('data-nav-group="properties"', html)
        self.assertIn('data-nav-group="crm-and-leads"', html)
        self.assertIn("d-nav__caret", html)
        self.assertIn("All Properties", html)
        self.assertIn("All Leads", html)
        self.assertNotIn("Security Log", html)
        self.assertNotIn("Team &amp; Roles", html)
        self.assertNotIn("Web Stories", html)
        self.assertIn("data-sidebar-rail", html)
        self.assertIn("d-brand__mark", html)
        self.assertIn("d-brand__text", html)
        self.assertNotIn("data-rail-label", html)

    def test_public_site_still_works(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get(reverse("listing")).status_code, 200)

    def test_robots_hides_dashboard(self):
        body = self.client.get(reverse("robots")).content.decode()
        self.assertIn("Disallow: /dashboard/", body)
        self.assertIn("Disallow: /admin/", body)

    def test_backup_command_copies_sqlite(self):
        from django.core.management import call_command
        from django.conf import settings
        from pathlib import Path

        root = Path(settings.BASE_DIR) / "backups"
        before = {p.name for p in root.iterdir()} if root.exists() else set()
        call_command("backup_database", keep=20)
        after = {p.name for p in root.iterdir()}
        created = after - before
        self.assertTrue(created)
        folder = root / created.pop()
        self.assertTrue(any(folder.glob("*.sqlite3")) or (folder / "db.sqlite3").exists() or any(folder.iterdir()))
