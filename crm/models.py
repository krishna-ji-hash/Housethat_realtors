from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone


class SiteVisit(models.Model):
    STATUS = [
        ("scheduled", "Scheduled"),
        ("confirmed", "Confirmed"),
        ("rescheduled", "Rescheduled"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("no_show", "No show"),
    ]
    OPEN_STATUSES = ("scheduled", "confirmed", "rescheduled")

    lead = models.ForeignKey("realty.Lead", on_delete=models.CASCADE, related_name="site_visits")
    project = models.ForeignKey("realty.Project", on_delete=models.SET_NULL, null=True, blank=True, related_name="site_visits")
    agent = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="site_visits"
    )
    scheduled_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=STATUS, default="scheduled")
    notes = models.TextField(blank=True)
    feedback = models.TextField(blank=True, help_text="What happened on the visit. Recorded when the visit is completed.")
    next_action = models.CharField(max_length=200, blank=True)
    previous_scheduled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["scheduled_at"]
        indexes = [models.Index(fields=["status", "scheduled_at"])]

    def __str__(self):
        return f"Visit · {self.lead.name} · {timezone.localtime(self.scheduled_at):%d %b %Y, %I:%M %p}"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES


class LeadNote(models.Model):
    KINDS = [
        ("note", "Note"),
        ("enquiry", "Repeat enquiry"),
        ("call", "Call"),
    ]

    lead = models.ForeignKey("realty.Lead", on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    kind = models.CharField(max_length=10, choices=KINDS, default="note")
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.lead_id}"


class FollowUpTask(models.Model):
    PRIORITIES = [("low", "Low"), ("normal", "Normal"), ("high", "High")]
    STATUSES = [("open", "Open"), ("done", "Done"), ("cancelled", "Cancelled")]

    lead = models.ForeignKey("realty.Lead", on_delete=models.CASCADE, related_name="followup_tasks")
    title = models.CharField(max_length=180)
    due_at = models.DateTimeField()
    priority = models.CharField(max_length=10, choices=PRIORITIES, default="normal")
    status = models.CharField(max_length=10, choices=STATUSES, default="open", db_index=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="followup_tasks"
    )
    notes = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["due_at", "pk"]
        indexes = [models.Index(fields=["status", "due_at"])]

    def __str__(self):
        return f"{self.title} · {self.lead.name}"

    @property
    def is_open(self):
        return self.status == "open"

    @property
    def is_overdue(self):
        return self.status == "open" and self.due_at < timezone.now()


class AutomationEvent(models.Model):
    STATUSES = [("ok", "Succeeded"), ("failed", "Failed"), ("retry", "Retry")]

    rule = models.CharField(max_length=40, db_index=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="ok")
    summary = models.CharField(max_length=240)
    payload = models.JSONField(default=dict, blank=True)
    attempts = models.PositiveSmallIntegerField(default=1)
    last_error = models.CharField(max_length=240, blank=True)
    target_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    target_id = models.PositiveBigIntegerField(null=True, blank=True)
    target = GenericForeignKey("target_type", "target_id")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.rule} · {self.status} · {self.summary}"


class AutomationRule(models.Model):
    """Preset CRM rules. Custom trigger/action mixes are not allowed."""

    TRIGGERS = [
        ("lead_created", "Lead created"),
        ("followup_due", "Follow-up due"),
        ("visit_scheduled", "Site visit scheduled"),
        ("inactivity", "No activity"),
        ("stage_changed", "Status changed"),
    ]
    ACTIONS = [
        ("auto_assign_notify", "Assign owner and notify"),
        ("notify_assignee", "Send in-app reminder"),
        ("notify_visit", "Notify assigned agent"),
        ("notify_manager", "Notify manager"),
        ("create_followup", "Create follow-up task"),
    ]
    SAFE_PAIRS = {
        "lead_created": ("auto_assign_notify",),
        "followup_due": ("notify_assignee",),
        "visit_scheduled": ("notify_visit",),
        "inactivity": ("notify_manager",),
        "stage_changed": ("create_followup",),
    }

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    trigger = models.CharField(max_length=20, choices=TRIGGERS)
    action = models.CharField(max_length=24, choices=ACTIONS)
    condition = models.CharField(max_length=160, blank=True)
    is_active = models.BooleanField(default=True)
    is_preset = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        from django.core.exceptions import ValidationError

        allowed = self.SAFE_PAIRS.get(self.trigger, ())
        if self.action not in allowed:
            raise ValidationError("That trigger and action combination is not allowed.")


class Notification(models.Model):
    LEVELS = [
        ("success", "Success"),
        ("warning", "Warning"),
        ("info", "Information"),
        ("error", "Error"),
    ]

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="crm_notifications")
    level = models.CharField(max_length=10, choices=LEVELS, default="info")
    category = models.CharField(max_length=40)
    title = models.CharField(max_length=180)
    body = models.CharField(max_length=300, blank=True)
    target_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    target_id = models.PositiveBigIntegerField(null=True, blank=True)
    target = GenericForeignKey("target_type", "target_id")
    link_route = models.CharField(
        max_length=80,
        blank=True,
        help_text="Named dashboard route for list-level alerts. Resolved and permission-checked on click.",
    )
    link_query = models.CharField(max_length=200, blank=True)
    dedupe_key = models.CharField(max_length=120, blank=True)
    is_generated = models.BooleanField(default=False, help_text="Condition-based alert that resolves automatically.")
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    dismissed_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "dismissed_at", "is_read"]),
            models.Index(fields=["recipient", "dedupe_key"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "dedupe_key"],
                condition=~models.Q(dedupe_key=""),
                name="crm_notification_unique_dedupe",
            )
        ]

    def __str__(self):
        return f"{self.get_level_display()}: {self.title}"

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at"])


class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    actor_label = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=60, db_index=True)
    summary = models.CharField(max_length=240)
    target_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    target_id = models.PositiveBigIntegerField(null=True, blank=True)
    target_repr = models.CharField(max_length=200, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    is_security = models.BooleanField(default=False, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["target_type", "target_id"])]
        permissions = [
            ("access_dashboard", "Can access the staff dashboard"),
            ("view_reports", "Can view dashboard reports"),
            ("view_security_log", "Can view the security audit log"),
        ]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} · {self.action} · {self.summary}"


class MFADevice(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mfa_device")
    secret = models.CharField(max_length=64)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_used_step = models.BigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"MFA · {self.user}"

    @property
    def is_confirmed(self):
        return self.confirmed_at is not None


class MFARecoveryCode(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mfa_recovery_codes")
    code_hash = models.CharField(max_length=200)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Recovery code · {self.user} · {'used' if self.used_at else 'unused'}"
