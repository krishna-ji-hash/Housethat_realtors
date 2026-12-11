from django.contrib import admin

from .models import (
    SEOAuditLog,
    SEOContent,
    SEOCrawlerLog,
    SEOGlobalSettings,
    SEOIndexingQueue,
    SEOInternalLink,
    SEOLocation,
    SEOMeta,
    SEORedirect,
    SEOSchema,
    SEOSocialMeta,
)


class SEOMetaInline(admin.StackedInline):
    model = SEOMeta
    extra = 0


class SEOSchemaInline(admin.StackedInline):
    model = SEOSchema
    extra = 0


class SEOSocialInline(admin.StackedInline):
    model = SEOSocialMeta
    extra = 0


class SEOLocationInline(admin.StackedInline):
    model = SEOLocation
    extra = 0


@admin.register(SEOContent)
class SEOContentAdmin(admin.ModelAdmin):
    list_display = ("content_id", "title", "slug", "path", "auto_redirect_on_slug_change", "updated_at")
    search_fields = ("content_id", "title", "slug", "path")
    list_filter = ("auto_redirect_on_slug_change", "is_indexable")
    readonly_fields = ("content_id", "created_at", "updated_at")
    inlines = [SEOMetaInline, SEOSchemaInline, SEOSocialInline, SEOLocationInline]


@admin.register(SEOGlobalSettings)
class SEOGlobalSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not SEOGlobalSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SEORedirect)
class SEORedirectAdmin(admin.ModelAdmin):
    list_display = ("from_path", "to_url", "is_permanent", "is_active", "auto_created", "updated_at")
    list_filter = ("is_active", "is_permanent", "auto_created")
    search_fields = ("from_path", "to_url", "note")
    list_editable = ("is_active",)


@admin.register(SEOAuditLog)
class SEOAuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "field_name", "content", "actor", "created_at")
    list_filter = ("action",)
    search_fields = ("note", "old_value", "new_value")
    readonly_fields = ("created_at", "updated_at")


@admin.register(SEOCrawlerLog)
class SEOCrawlerLogAdmin(admin.ModelAdmin):
    list_display = ("bot_name", "path", "status_code", "created_at")
    search_fields = ("path", "user_agent", "bot_name")


@admin.register(SEOIndexingQueue)
class SEOIndexingQueueAdmin(admin.ModelAdmin):
    list_display = ("url", "status", "provider", "updated_at")
    list_filter = ("status", "provider")
    search_fields = ("url", "response_note")


@admin.register(SEOInternalLink)
class SEOInternalLinkAdmin(admin.ModelAdmin):
    list_display = ("content", "anchor_text", "target_url", "is_suggested", "is_accepted", "updated_at")
    list_filter = ("is_suggested", "is_accepted")
