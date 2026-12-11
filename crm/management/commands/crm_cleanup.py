from datetime import timedelta

from django.conf import settings
from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand
from django.utils import timezone

from crm.models import AuditLog
from crm.notifications import cleanup


class Command(BaseCommand):
    help = "Apply retention rules to notifications, audit logs and expired sessions. Schedule daily."

    def handle(self, *args, **options):
        now = timezone.now()
        removed_notifications = cleanup(now)
        audit_days = getattr(settings, "CRM_AUDIT_RETENTION_DAYS", 365)
        removed_audit = AuditLog.objects.filter(created_at__lt=now - timedelta(days=audit_days)).delete()[0]
        removed_sessions = Session.objects.filter(expire_date__lt=now).delete()[0]
        self.stdout.write(self.style.SUCCESS(
            f"Removed {removed_notifications} notifications, {removed_audit} audit entries older than "
            f"{audit_days} days and {removed_sessions} expired sessions."
        ))
