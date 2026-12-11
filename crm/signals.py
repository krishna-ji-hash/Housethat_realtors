from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from realty.models import Lead

from . import audit, automation
from .access import lead_managers
from .notifications import notify


@receiver(post_save, sender=Lead)
def lead_created(sender, instance, created, raw=False, **kwargs):
    if not created or raw:
        return

    def _after_commit():
        audit.log(
            "lead.created",
            f"New {instance.get_intent_display().lower()} from {instance.name}",
            actor=getattr(instance, "_created_by", None),
            target=instance,
            changes={"source": instance.source},
        )
        recipients = {user.pk: user for user in lead_managers()}
        if instance.assigned_to_id and instance.assigned_to.is_active:
            recipients[instance.assigned_to_id] = instance.assigned_to
        notify(
            recipients.values(),
            level="info",
            category="lead_new",
            title=f"New inquiry: {instance.name}",
            body=f"{instance.get_intent_display()} · {instance.project.name if instance.project else 'No project selected'} · {instance.source}",
            target=instance,
        )
        automation.log_event(
            rule="notify_new_lead",
            summary=f"Notified {len(recipients)} staff about {instance.name}",
            target=instance,
            payload={"recipients": list(recipients)},
        )

    transaction.on_commit(_after_commit)


@receiver(user_logged_in)
def on_login(sender, request, user, **kwargs):
    if user.is_staff:
        audit.log("auth.login", "Signed in", request=request, actor=user, security=True)


@receiver(user_logged_out)
def on_logout(sender, request, user, **kwargs):
    if user is not None and user.is_staff:
        audit.log("auth.logout", "Signed out", request=request, actor=user, security=True)


@receiver(user_login_failed)
def on_login_failed(sender, credentials, request=None, **kwargs):
    username = str(credentials.get("username", ""))[:80]
    audit.log("auth.login_failed", f"Failed sign-in for “{username}”", request=request, security=True)
