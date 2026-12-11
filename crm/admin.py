from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied

from .models import AuditLog, AutomationEvent, AutomationRule, FollowUpTask, MFADevice, Notification, SiteVisit


def _other_active_superuser_exists(exclude_pk):
    return User.objects.filter(is_superuser=True, is_active=True).exclude(pk=exclude_pk).exists()


class StaffUserAdmin(DjangoUserAdmin):
    """Keep Django's User admin, but refuse stripping the last Super Admin."""

    def save_model(self, request, obj, form, change):
        if change:
            previous = User.objects.filter(pk=obj.pk).values("is_superuser", "is_active").first()
            if previous and previous["is_superuser"] and previous["is_active"]:
                losing = (not obj.is_superuser) or (not obj.is_active)
                if losing and not _other_active_superuser_exists(obj.pk):
                    raise PermissionDenied("The last active Super Admin cannot be disabled or stripped of privileges.")
            if obj.pk == request.user.pk and not request.user.is_superuser:
                if obj.is_superuser or obj.is_staff is False:
                    raise PermissionDenied("Staff cannot grant themselves Super Admin access or disable their own staff flag.")
        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj):
        if obj.is_superuser and obj.is_active and not _other_active_superuser_exists(obj.pk):
            raise PermissionDenied("The last active Super Admin cannot be deleted.")
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            self.delete_model(request, obj)


admin.site.unregister(User)
admin.site.register(User, StaffUserAdmin)


@admin.register(SiteVisit)
class SiteVisitAdmin(admin.ModelAdmin):
    list_display = ("lead", "project", "agent", "scheduled_at", "status")
    list_filter = ("status", "scheduled_at")
    search_fields = ("lead__name", "lead__phone", "project__name")
    raw_id_fields = ("lead",)


@admin.register(FollowUpTask)
class FollowUpTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "lead", "assigned_to", "due_at", "priority", "status")
    list_filter = ("status", "priority")
    search_fields = ("title", "lead__name", "lead__phone")
    raw_id_fields = ("lead",)


@admin.register(AutomationEvent)
class AutomationEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "rule", "status", "summary", "attempts")
    list_filter = ("rule", "status")
    search_fields = ("summary", "last_error")
    readonly_fields = [f.name for f in AutomationEvent._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(AutomationRule)
class AutomationRuleAdmin(admin.ModelAdmin):
    list_display = ("name", "trigger", "action", "is_active", "is_preset")
    list_filter = ("is_active", "trigger")
    readonly_fields = ("code", "is_preset")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "recipient", "level", "category", "is_read", "created_at")
    list_filter = ("level", "category", "is_read")
    search_fields = ("title", "recipient__username")
    readonly_fields = [f.name for f in Notification._meta.fields]

    def has_add_permission(self, request):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor_label", "action", "summary", "ip_address")
    list_filter = ("is_security", "action")
    search_fields = ("summary", "actor_label", "target_repr", "ip_address")
    readonly_fields = [f.name for f in AuditLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser or request.user.has_perm("crm.view_security_log")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MFADevice)
class MFADeviceAdmin(admin.ModelAdmin):
    list_display = ("user", "confirmed_at", "created_at")
    exclude = ("secret", "last_used_step")
    readonly_fields = ("user", "confirmed_at", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
