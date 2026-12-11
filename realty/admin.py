from django.contrib import admin

from .models import (
    Article,
    Builder,
    BuilderFAQ,
    CompanyMilestone,
    CompanyPage,
    ContactFAQ,
    FloorPlan,
    HomeInsightCard,
    InsightCategory,
    Lead,
    Location,
    LocationAmenity,
    LocationFAQ,
    NewsletterSubscriber,
    PriceTrend,
    Project,
    ProjectAmenity,
    ConstructionUpdate,
    InventoryUnit,
    ProjectFAQ,
    ProjectImage,
    ProjectPlacement,
    ProjectSpecification,
    ProjectStatusChange,
    SEOIssue,
    SEORedirect,
    Tower,
    SiteSection,
    SiteSetting,
    TeamMember,
    Testimonial,
)


admin.site.site_header = "HouseThat Realtors | Control Center"
admin.site.site_title = "HouseThat Admin"
admin.site.index_title = "Manage your property platform"


class LocationAmenityInline(admin.TabularInline):
    model = LocationAmenity
    extra = 0


class LocationFAQInline(admin.StackedInline):
    model = LocationFAQ
    extra = 0


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "state", "is_featured", "display_order")
    list_editable = ("is_featured", "display_order")
    list_filter = ("country", "state", "city", "is_featured", "schema_auto")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "city", "area", "address", "postal_code")
    filter_horizontal = ("service_areas",)
    inlines = [LocationAmenityInline, LocationFAQInline]
    fieldsets = (
        (None, {"fields": ("name", "country", "state", "city", "area", "address", "postal_code", "slug")}),
        ("Contact and map", {
            "fields": (
                "latitude", "longitude", "business_phone", "google_maps_url", "google_business_url",
                "opening_hours", "service_areas",
            ),
        }),
        ("Page content", {"fields": ("eyebrow", "summary", "about", "image", "highlights", "reasons", "video_url")}),
        ("SEO", {"fields": ("seo_title", "seo_description", "schema_auto", "schema_type")}),
        ("Display", {"fields": ("display_order", "is_featured")}),
    )


class BuilderFAQInline(admin.StackedInline):
    model = BuilderFAQ
    extra = 0


@admin.register(Builder)
class BuilderAdmin(admin.ModelAdmin):
    list_display = ("name", "is_featured", "is_published", "website")
    list_filter = ("is_featured", "is_published")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}
    inlines = [BuilderFAQInline]
    fieldsets = (
        (None, {"fields": ("name", "slug", "tagline", "logo", "cover", "website", "about")}),
        ("Profile", {"fields": ("highlights", "video_url", "brochure")}),
        ("Verified statistics", {"fields": ("years_in_business", "projects_delivered", "homes_delivered", "stats_source")}),
        ("SEO", {"fields": ("seo_title", "seo_description")}),
        ("Display", {"fields": ("display_order", "is_featured", "is_published")}),
    )


class ProjectImageInline(admin.TabularInline):
    model = ProjectImage
    extra = 0
    fields = ("image", "category", "alt_text", "caption", "display_order")


class ProjectPlacementInline(admin.TabularInline):
    model = ProjectPlacement
    extra = 0
    fields = ("section", "is_enabled", "priority")


class ProjectStatusChangeInline(admin.TabularInline):
    model = ProjectStatusChange
    extra = 0
    can_delete = False
    fields = ("created_at", "from_status", "to_status", "changed_by", "note")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class FloorPlanInline(admin.TabularInline):
    model = FloorPlan
    extra = 0


class ProjectAmenityInline(admin.TabularInline):
    model = ProjectAmenity
    extra = 0


class ProjectSpecificationInline(admin.TabularInline):
    model = ProjectSpecification
    extra = 0


class ProjectFAQInline(admin.StackedInline):
    model = ProjectFAQ
    extra = 0


class TowerInline(admin.TabularInline):
    model = Tower
    extra = 0
    fields = ("name", "configurations", "total_units", "status", "is_published", "display_order")


class InventoryUnitInline(admin.TabularInline):
    model = InventoryUnit
    extra = 0
    fields = ("unit_number", "tower", "floor", "configuration", "super_area_sqft", "price", "status", "is_public")
    autocomplete_fields = ()


class ConstructionUpdateInline(admin.TabularInline):
    model = ConstructionUpdate
    extra = 0
    fields = ("happened_on", "title", "body", "image", "is_published")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "location",
        "builder",
        "category",
        "property_type",
        "status",
        "price_from",
        "featured",
        "publication_status",
        "verified_at",
    )
    list_filter = ("publication_status", "category", "status", "property_type", "featured", "location")
    search_fields = ("name", "project_name", "builder__name", "location__name", "rera_number")
    list_editable = ("featured",)
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = (
        "publication_status", "is_published", "archived_at", "status_changed_at", "status_changed_by",
        "created_at", "updated_at",
    )
    fieldsets = (
        (None, {"fields": ("name", "project_name", "slug", "builder", "location", "image", "image_alt")}),
        ("Listing", {"fields": (
            "category", "property_type", "status", "bhk",
            "carpet_area_sqft", "carpet_area_max_sqft", "area_sqft", "area_max_sqft",
            "land_area", "total_units", "price_from", "pre_launch_price", "rate_basis", "price_per_sqft",
            "floor", "facing", "availability",
            "possession_date", "possession_note",
        )}),
        ("Compliance", {"fields": ("rera_number", "rera_verified_at", "verified_at")}),
        ("Content", {"fields": ("short_description", "description", "highlights")}),
        ("Media and map", {"fields": ("video_url", "brochure", "master_plan", "master_plan_alt", "maps_embed_url", "latitude", "longitude")}),
        ("Site", {"fields": ("open_space_note", "clubhouse_note")}),
        ("SEO search", {"fields": (
            "featured", "seo_title", "seo_description", "focus_keyword", "secondary_keywords",
            "seo_keywords", "seo_excerpt", "seo_h1",
        )}),
        ("SEO indexing (blank = automatic)", {"fields": (
            "canonical_url", "robots_index", "robots_follow", "max_image_preview", "max_snippet", "max_video_preview",
            "schema_type", "redirect_url", "seo_last_modified",
        )}),
        ("SEO meta & breadcrumbs (blank = automatic)", {"fields": (
            "meta_author", "meta_publisher", "meta_language", "breadcrumb_title", "breadcrumb_parent",
        )}),
        ("SEO social", {"fields": ("og_title", "og_description", "og_image", "twitter_card")}),
        ("SEO advanced", {"fields": ("custom_schema_json", "custom_head_scripts"), "classes": ("collapse",)}),
        ("Publication (change it from the dashboard workflow)", {"fields": (
            "publication_status", "is_published", "archived_at", "status_changed_at", "status_changed_by",
            "created_at", "updated_at",
        )}),
    )
    inlines = [
        ProjectPlacementInline, ProjectImageInline, FloorPlanInline, TowerInline, InventoryUnitInline,
        ConstructionUpdateInline, ProjectAmenityInline, ProjectSpecificationInline, ProjectFAQInline,
        ProjectStatusChangeInline,
    ]

    def save_model(self, request, obj, form, change):
        from .placement import bust_placement_cache, ensure_placements

        if not change:
            obj.publication_status = Project.DRAFT
        super().save_model(request, obj, form, change)
        ensure_placements(obj)
        if "featured" in form.changed_data:
            ProjectPlacement.objects.update_or_create(
                project=obj,
                section="home_featured",
                defaults={"is_enabled": bool(obj.featured), "priority": 10 if obj.featured else 100},
            )
        bust_placement_cache()

    def save_related(self, request, form, formsets, change):
        from .placement import bust_placement_cache

        super().save_related(request, form, formsets, change)
        project = form.instance
        featured_row = project.placements.filter(section="home_featured").first()
        if featured_row is not None and project.featured != featured_row.is_enabled:
            Project.objects.filter(pk=project.pk).update(featured=featured_row.is_enabled)
            project.featured = featured_row.is_enabled
        bust_placement_cache()


@admin.register(InsightCategory)
class InsightCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "kind", "nav_icon", "display_order", "show_in_nav", "is_enabled")
    list_editable = ("display_order", "show_in_nav", "is_enabled")
    list_filter = ("kind", "is_enabled", "show_in_nav")
    search_fields = ("name", "slug", "hero_title")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("display_order", "name")
    fieldsets = (
        (None, {
            "fields": (
                "name", "slug", "kind", "nav_icon", "display_order", "is_enabled", "show_in_nav", "legacy_names",
            ),
        }),
        ("Category page", {"fields": ("hero_title", "hero_subtitle", "hero_image")}),
        ("Empty state", {"fields": ("empty_title", "empty_body", "cta_label", "cta_url")}),
        ("SEO", {"fields": ("seo_title", "seo_description")}),
    )


@admin.register(HomeInsightCard)
class HomeInsightCardAdmin(admin.ModelAdmin):
    list_display = ("title", "label", "category", "display_order", "is_enabled")
    list_editable = ("display_order", "is_enabled")
    list_filter = ("is_enabled", "category")
    search_fields = ("title", "label", "description")
    ordering = ("display_order", "pk")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "insight_category", "category", "format", "status", "published", "ai_content_reviewed", "published_at")
    list_filter = ("published", "format", "status", "insight_category", "category", "ai_content_reviewed")
    search_fields = ("title", "excerpt", "ai_summary", "short_answer")
    prepopulated_fields = {"slug": ("title",)}
    readonly_fields = ("ai_content_reviewed_at", "last_reviewed_at", "updated_at")
    autocomplete_fields = ("insight_category",)
    fieldsets = (
        (None, {"fields": ("title", "slug", "insight_category", "category", "format", "status", "excerpt", "body", "tags")}),
        ("Media", {"fields": ("image", "image_alt", "og_image")}),
        ("Author / reviewer", {"fields": ("author", "author_name", "author_role", "author_bio", "reviewer_name", "reviewer_role")}),
        ("AI content", {"fields": (
            "ai_summary", "short_answer", "key_takeaways", "important_questions", "content_faqs",
            "internal_references", "ai_visibility_notes", "ai_content_reviewed", "ai_content_reviewed_at",
            "ai_content_reviewed_by", "last_reviewed_at",
        )}),
        ("Sources & SEO", {"fields": (
            "source_references", "verified_at", "related_project", "related_projects", "related_locations",
            "related_builders", "seo_title", "seo_description", "focus_keyword", "secondary_keywords", "seo_h1",
            "og_title", "og_description", "canonical_url", "robots_index", "cta_kind",
        )}),
        ("Publish", {"fields": ("featured", "show_on_homepage", "allow_comments", "published", "published_at", "scheduled_at", "updated_at")}),
    )


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "intent", "project", "source", "stage", "assigned_to", "created_at")
    list_filter = ("stage", "intent", "source", "created_at")
    search_fields = ("name", "phone", "email")
    list_editable = ("stage", "assigned_to")
    readonly_fields = ("consent", "created_at", "updated_at")


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("name", "role", "rating", "is_approved", "project", "created_at")
    list_filter = ("is_approved", "rating")
    list_editable = ("is_approved",)
    search_fields = ("name", "quote")


@admin.register(PriceTrend)
class PriceTrendAdmin(admin.ModelAdmin):
    list_display = ("location", "period_label", "year", "price_per_sqft", "change_percent", "is_published", "source_note")
    list_filter = ("is_published", "location")
    list_editable = ("is_published",)


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "consent", "is_active", "created_at")
    list_filter = ("is_active", "consent")
    search_fields = ("email",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(SEORedirect)
class SEORedirectAdmin(admin.ModelAdmin):
    list_display = ("from_path", "to_url", "is_permanent", "is_active", "updated_at")
    list_filter = ("is_active", "is_permanent")
    search_fields = ("from_path", "to_url", "note")
    list_editable = ("is_active",)


@admin.register(SEOIssue)
class SEOIssueAdmin(admin.ModelAdmin):
    list_display = ("kind", "source_url", "target_url", "score", "is_resolved", "updated_at")
    list_filter = ("kind", "is_resolved")
    search_fields = ("source_url", "target_url", "detail")
    list_editable = ("is_resolved",)


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    fieldsets = (
        (None, {"fields": ("company_name", "tagline", "phone", "email", "address", "whatsapp_number")}),
        ("Website SEO identity", {"fields": (
            "website_name", "website_url", "logo", "favicon", "website_language", "website_description",
            "business_name", "business_type",
        )}),
        ("Social", {"fields": ("instagram_url", "youtube_url", "facebook_url", "linkedin_url", "x_url", "pinterest_url")}),
        ("Homepage", {"fields": ("hero_image", "hero_eyebrow", "hero_title", "hero_subtitle")}),
        ("Technical SEO", {"fields": (
            "seo_title", "seo_description", "default_canonical_base", "default_robots", "default_og_image",
            "default_meta_description_template", "sitemap_enabled", "https_enforcement", "trailing_slash",
            "robots_extra", "ai_crawler_rules", "llms_extra", "maps_embed_url",
        )}),
        ("Schema", {"fields": (
            "organization_schema_enabled", "website_schema_enabled", "global_entity_id", "schema_logo_url",
            "schema_default_language",
        )}),
        ("Metrics", {"fields": ("years_experience", "families_guided", "projects_covered", "sectors_covered", "metrics_disclaimer")}),
    )

    def has_add_permission(self, request):
        return not SiteSetting.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SiteSection)
class SiteSectionAdmin(admin.ModelAdmin):
    list_display = ("key", "title", "is_enabled", "display_order")
    list_editable = ("is_enabled", "display_order")
    readonly_fields = ("key",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class CompanyMilestoneInline(admin.TabularInline):
    model = CompanyMilestone
    extra = 0


class TeamMemberInline(admin.StackedInline):
    model = TeamMember
    extra = 0


class ContactFAQInline(admin.StackedInline):
    model = ContactFAQ
    extra = 0


@admin.register(CompanyPage)
class CompanyPageAdmin(admin.ModelAdmin):
    inlines = [CompanyMilestoneInline, TeamMemberInline, ContactFAQInline]

    def has_add_permission(self, request):
        return not CompanyPage.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
