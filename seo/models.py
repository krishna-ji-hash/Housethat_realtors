"""Dedicated SEO storage tables linked by stable content_id UUIDs."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SEOContent(TimeStamped):
    """Registry row for every public page. Other seo_* tables attach here via content_id."""

    content_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")
    path = models.CharField(max_length=400, blank=True, db_index=True)
    slug = models.SlugField(max_length=120, blank=True)
    title = models.CharField(max_length=220, blank=True)
    auto_redirect_on_slug_change = models.BooleanField(
        default=True,
        help_text="When the slug/path changes, create a 301 from the old URL automatically.",
    )
    is_indexable = models.BooleanField(default=True)

    class Meta:
        db_table = "seo_content"
        unique_together = [("content_type", "object_id")]
        indexes = [
            models.Index(fields=["content_type", "object_id"]),
            models.Index(fields=["path"]),
        ]
        verbose_name = "SEO content"
        verbose_name_plural = "SEO content"

    def __str__(self):
        return f"{self.title or self.path or self.content_id}"


class SEOMeta(TimeStamped):
    content = models.OneToOneField(SEOContent, on_delete=models.CASCADE, related_name="meta")
    seo_title = models.CharField(max_length=170, blank=True)
    meta_description = models.CharField(max_length=320, blank=True)
    focus_keyword = models.CharField(max_length=120, blank=True)
    secondary_keywords = models.TextField(blank=True)
    canonical_url = models.URLField(blank=True)
    robots_index = models.CharField(max_length=16, blank=True)
    robots_follow = models.CharField(max_length=16, blank=True)
    meta_robots = models.CharField(max_length=120, blank=True)
    h1 = models.CharField(max_length=180, blank=True)
    breadcrumb_title = models.CharField(max_length=180, blank=True)
    breadcrumb_parent = models.CharField(max_length=180, blank=True)
    last_modified = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "seo_meta"
        verbose_name = "SEO meta"
        verbose_name_plural = "SEO meta"


class SEOGlobalSettings(TimeStamped):
    website_name = models.CharField(max_length=120, blank=True)
    website_url = models.URLField(blank=True)
    website_language = models.CharField(max_length=16, blank=True, default="en-IN")
    website_description = models.CharField(max_length=320, blank=True)
    business_name = models.CharField(max_length=120, blank=True)
    business_type = models.CharField(max_length=40, blank=True, default="RealEstateAgent")
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    business_address = models.CharField(max_length=240, blank=True)
    logo_url = models.URLField(blank=True)
    favicon_url = models.URLField(blank=True)
    default_canonical_base = models.URLField(blank=True)
    default_robots = models.CharField(max_length=40, blank=True, default="index, follow")
    default_og_image_url = models.URLField(blank=True)
    default_meta_description_template = models.CharField(max_length=320, blank=True)
    sitemap_enabled = models.BooleanField(default=True)
    robots_extra = models.TextField(blank=True)
    ai_crawler_rules = models.TextField(blank=True)
    https_enforcement = models.BooleanField(default=True)
    trailing_slash = models.BooleanField(default=True)
    organization_schema_enabled = models.BooleanField(default=True)
    website_schema_enabled = models.BooleanField(default=True)
    global_entity_id = models.CharField(max_length=200, blank=True)
    schema_default_language = models.CharField(max_length=16, blank=True, default="en-IN")
    facebook_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    youtube_url = models.URLField(blank=True)
    x_url = models.URLField(blank=True)
    pinterest_url = models.URLField(blank=True)
    llms_extra = models.TextField(blank=True)

    class Meta:
        db_table = "seo_global_settings"
        verbose_name = "SEO global settings"
        verbose_name_plural = "SEO global settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        return None

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return self.website_name or self.business_name or "Global SEO settings"


class SEOSchema(TimeStamped):
    content = models.OneToOneField(SEOContent, on_delete=models.CASCADE, related_name="schema")
    schema_auto = models.BooleanField(default=True)
    schema_type = models.CharField(max_length=60, blank=True)
    custom_schema_json = models.TextField(blank=True)
    entity_id = models.CharField(max_length=240, blank=True, help_text="Optional page @id override.")

    class Meta:
        db_table = "seo_schema"
        verbose_name = "SEO schema"
        verbose_name_plural = "SEO schema"


class SEORedirect(TimeStamped):
    content = models.ForeignKey(
        SEOContent, on_delete=models.SET_NULL, null=True, blank=True, related_name="redirects",
    )
    from_path = models.CharField(max_length=400, unique=True)
    to_url = models.CharField(max_length=500)
    is_permanent = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    auto_created = models.BooleanField(default=False, help_text="Created from a slug/path change.")
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "seo_redirects"
        ordering = ["from_path"]
        verbose_name = "SEO redirect"
        verbose_name_plural = "SEO redirects"

    def __str__(self):
        return f"{self.from_path} → {self.to_url}"

    def resolve_target(self, request=None):
        target = (self.to_url or "").strip()
        if target.startswith("https://") or target.startswith("/"):
            return target
        if request is not None:
            return request.build_absolute_uri("/" + target.lstrip("/"))
        return "/" + target.lstrip("/")


class SEOLocation(TimeStamped):
    content = models.OneToOneField(SEOContent, on_delete=models.CASCADE, related_name="location_seo")
    location_name = models.CharField(max_length=120, blank=True)
    country = models.CharField(max_length=80, blank=True, default="India")
    state = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=100, blank=True)
    area = models.CharField(max_length=120, blank=True)
    address = models.CharField(max_length=300, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    business_phone = models.CharField(max_length=40, blank=True)
    google_maps_url = models.URLField(blank=True)
    google_business_url = models.URLField(blank=True)
    opening_hours = models.CharField(max_length=200, blank=True)
    location_description = models.TextField(blank=True)

    class Meta:
        db_table = "seo_locations"
        verbose_name = "SEO location"
        verbose_name_plural = "SEO locations"


class SEOSocialMeta(TimeStamped):
    content = models.OneToOneField(SEOContent, on_delete=models.CASCADE, related_name="social")
    og_title = models.CharField(max_length=170, blank=True)
    og_description = models.CharField(max_length=320, blank=True)
    og_image_url = models.URLField(blank=True)
    twitter_card = models.CharField(max_length=40, blank=True, default="summary_large_image")
    twitter_title = models.CharField(max_length=170, blank=True)
    twitter_description = models.CharField(max_length=320, blank=True)

    class Meta:
        db_table = "seo_social_meta"
        verbose_name = "SEO social meta"
        verbose_name_plural = "SEO social meta"


class SEOAuditLog(TimeStamped):
    content = models.ForeignKey(
        SEOContent, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="seo_audit_logs",
    )
    action = models.CharField(max_length=60)
    field_name = models.CharField(max_length=80, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    note = models.CharField(max_length=240, blank=True)

    class Meta:
        db_table = "seo_audit_logs"
        ordering = ["-created_at"]
        verbose_name = "SEO audit log"
        verbose_name_plural = "SEO audit logs"

    def __str__(self):
        return f"{self.action} · {self.field_name or 'seo'} @ {self.created_at}"


class SEOCrawlerLog(TimeStamped):
    content = models.ForeignKey(
        SEOContent, on_delete=models.SET_NULL, null=True, blank=True, related_name="crawler_logs",
    )
    user_agent = models.CharField(max_length=240, blank=True)
    path = models.CharField(max_length=400, blank=True)
    status_code = models.PositiveSmallIntegerField(null=True, blank=True)
    bot_name = models.CharField(max_length=80, blank=True)
    notes = models.CharField(max_length=240, blank=True)

    class Meta:
        db_table = "seo_crawler_logs"
        ordering = ["-created_at"]
        verbose_name = "SEO crawler log"
        verbose_name_plural = "SEO crawler logs"


class SEOIndexingQueue(TimeStamped):
    PENDING = "pending"
    SUBMITTED = "submitted"
    INDEXED = "indexed"
    FAILED = "failed"
    STATUSES = [
        (PENDING, "Pending"),
        (SUBMITTED, "Submitted"),
        (INDEXED, "Indexed"),
        (FAILED, "Failed"),
    ]

    content = models.ForeignKey(SEOContent, on_delete=models.CASCADE, related_name="indexing_queue")
    url = models.URLField()
    status = models.CharField(max_length=20, choices=STATUSES, default=PENDING)
    provider = models.CharField(max_length=40, blank=True, default="manual")
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    response_note = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "seo_indexing_queue"
        ordering = ["-updated_at"]
        verbose_name = "SEO indexing queue"
        verbose_name_plural = "SEO indexing queue"


class SEOInternalLink(TimeStamped):
    content = models.ForeignKey(SEOContent, on_delete=models.CASCADE, related_name="internal_links")
    target_content = models.ForeignKey(
        SEOContent, on_delete=models.CASCADE, null=True, blank=True, related_name="incoming_internal_links",
    )
    target_url = models.CharField(max_length=400, blank=True)
    anchor_text = models.CharField(max_length=180, blank=True)
    reason = models.CharField(max_length=160, blank=True)
    is_suggested = models.BooleanField(default=True)
    is_accepted = models.BooleanField(default=False)

    class Meta:
        db_table = "seo_internal_links"
        ordering = ["-updated_at"]
        verbose_name = "SEO internal link"
        verbose_name_plural = "SEO internal links"
