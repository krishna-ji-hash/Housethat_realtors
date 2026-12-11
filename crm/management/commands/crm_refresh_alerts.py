from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from crm.access import can_access_dashboard
from crm.notifications import refresh_generated_alerts


class Command(BaseCommand):
    help = "Recompute condition-based alerts (unassigned leads, overdue follow-ups, upcoming visits). Schedule every 15 minutes."

    def handle(self, *args, **options):
        count = 0
        for user in get_user_model().objects.filter(is_active=True, is_staff=True):
            if can_access_dashboard(user):
                refresh_generated_alerts(user, force=True)
                count += 1
        self.stdout.write(self.style.SUCCESS(f"Refreshed alerts for {count} staff accounts."))
