"""In-process CRM automation cycle.

Not wired to any host scheduler. After approval, run it every 15 minutes with
the example commands in this module's help text. Overlapping runs are skipped
via a lock file. Does not send SMS, email or WhatsApp.
"""

import logging
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from crm.automation import run_cycle

logger = logging.getLogger("crm.automation")
LOCK_NAME = ".crm_run_automation.lock"


def _lock_path():
    folder = Path(settings.BASE_DIR) / "backups"
    folder.mkdir(exist_ok=True)
    return folder / LOCK_NAME


class _FileLock:
    def __init__(self, path):
        self.path = path
        self.fp = None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fp = open(self.path, "a+b")
        try:
            if self.fp.tell() == 0:
                self.fp.write(b"\0")
                self.fp.flush()
            self.fp.seek(0)
            if os_name() == "nt":
                import msvcrt

                msvcrt.locking(self.fp.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.fp.close()
            self.fp = None
            return False
        return True

    def release(self):
        if not self.fp:
            return
        try:
            if os_name() == "nt":
                import msvcrt

                self.fp.seek(0)
                msvcrt.locking(self.fp.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.fp.fileno(), fcntl.LOCK_UN)
        except OSError:
            logger.exception("Could not release automation lock")
        finally:
            self.fp.close()
            self.fp = None


def os_name():
    import os

    return os.name


class Command(BaseCommand):
    help = (
        "Retry failed CRM automation events, send in-app follow-up reminders, "
        "then refresh generated alerts. Overlapping runs exit 0 without work. "
        "Not scheduled by this project. After approval, Linux: "
        "*/15 * * * * /path/to/.venv/bin/python /path/to/manage.py crm_run_automation "
        ">> /path/to/backups/crm_automation.log 2>&1 "
        "Windows Task Scheduler: repeat every 15 minutes, program=.venv\\Scripts\\python.exe, "
        "arguments=manage.py crm_run_automation. Does not send SMS, email or WhatsApp."
    )

    def handle(self, *args, **options):
        lock = _FileLock(_lock_path())
        if not lock.acquire():
            self.stdout.write(self.style.WARNING("Skipped: another crm_run_automation cycle holds the lock."))
            logger.info("crm_run_automation skipped because the lock is held")
            return
        try:
            result = run_cycle()
            message = (
                f"Automation cycle: {result['retried']} retried, {result['reminders']} reminders, "
                f"{result.get('inactive', 0)} inactivity, {result.get('visits', 0)} visit reminders."
            )
            logger.info(message)
            self.stdout.write(self.style.SUCCESS(message))
            call_command("crm_refresh_alerts")
        except Exception as exc:
            logger.exception("crm_run_automation failed")
            raise CommandError(f"crm_run_automation failed: {exc}") from exc
        finally:
            lock.release()
