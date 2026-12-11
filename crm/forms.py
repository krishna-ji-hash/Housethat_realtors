from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlparse

from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import slugify

from realty.cms_sync import SECTION_GUIDE
from realty.editorial import unique_slug

from realty.forms import PHONE_RE, normalize_phone
from realty.models import (
    AmenityCatalog, Article, Builder, CompanyMilestone, CompanyPage, ConstructionUpdate, ContactFAQ, FloorPlan, HomeInsightCard,
    InsightCategory, InventoryUnit, Lead, ListingPageChrome, Location, LocationAmenity, Project, ProjectFAQ,
    ProjectImage, ProjectSpecification, SiteSection, SiteSetting, StorySlide, TeamMember, Testimonial, Tower,
)

from .access import assignable_users, leads_for
from .image_slots import slot_for
from .models import FollowUpTask, SiteVisit
from .uploads import MultipleImageField, validate_image, validate_pdf, validate_webp

DATETIME_LOCAL = "%Y-%m-%dT%H:%M"

LEAD_SOURCES = [
    ("Website", "Website"),
    ("Google Search", "Google Search"),
    ("Meta Ads", "Meta Ads"),
    ("WhatsApp", "WhatsApp"),
    ("Phone call", "Phone call"),
    ("Walk-in", "Walk-in"),
    ("Referral", "Referral"),
    ("Direct", "Direct"),
    ("Other", "Other"),
]


class PhotoInput(forms.ClearableFileInput):
    template_name = "crm/widgets/photo.html"

    def __init__(self, attrs=None):
        extra = {"accept": "image/jpeg,image/png,image/webp,image/gif"}
        if attrs:
            extra.update(attrs)
        super().__init__(extra)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        widget_attrs = context["widget"]["attrs"]
        context["widget"]["slot_label"] = widget_attrs.get("data-slot-label", "")
        context["widget"]["slot_where"] = widget_attrs.get("data-slot-where", "")
        return context


class StyledMixin:
    """Apply CRM input styles and category/where chips on every ImageField."""

    image_slots = None  # optional form-level overrides: {field: (label, where)}

    def style(self):
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(field, forms.ImageField):
                slot = None
                custom = getattr(self, "image_slots", None) or {}
                if name in custom:
                    slot = custom[name]
                else:
                    slot = slot_for(self, name)
                attrs = {}
                if slot:
                    label, where = slot
                    attrs["data-slot-label"] = label
                    attrs["data-slot-where"] = where
                    tip = f"<strong>{label}</strong> — {where}"
                    if field.help_text and tip not in str(field.help_text):
                        field.help_text = f"{tip}. {field.help_text}"
                    elif not field.help_text:
                        field.help_text = tip
                field.widget = PhotoInput(attrs=attrs)
                continue
            if isinstance(widget, forms.FileInput):
                widget.attrs.setdefault("accept", "image/jpeg,image/png,image/webp,image/gif")
                continue
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "d-check")
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault("class", "d-input d-select")
            else:
                widget.attrs.setdefault("class", "d-input")
            if field.required:
                widget.attrs.setdefault("required", "required")


class LimitFieldsMixin:
    """Keep only the named fields so one page-part can be saved without the rest."""

    def __init__(self, *args, only_fields=None, **kwargs):
        super().__init__(*args, **kwargs)
        if only_fields is not None:
            keep = set(only_fields)
            for name in list(self.fields):
                if name not in keep:
                    del self.fields[name]


class FieldGroupsMixin:
    """Split a ModelForm into labelled cards: title, hint, field names."""

    field_group_defs = ()

    def field_groups(self):
        groups = []
        for title, hint, names in self.field_group_defs:
            fields = [self[name] for name in names if name in self.fields]
            if fields:
                groups.append({"title": title, "hint": hint, "fields": fields})
        return groups


class DateTimeLocalField(forms.DateTimeField):
    widget = forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_LOCAL)

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("input_formats", [DATETIME_LOCAL, "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"])
        super().__init__(*args, **kwargs)


class StaffLoginForm(StyledMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update({"autocomplete": "username", "autofocus": True})
        self.fields["password"].widget.attrs.update({"autocomplete": "current-password"})
        self.style()


class MFACodeForm(StyledMixin, forms.Form):
    code = forms.CharField(
        label="Authentication code",
        max_length=16,
        widget=forms.TextInput(attrs={"autocomplete": "one-time-code", "inputmode": "numeric", "autofocus": True}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()


class StyledPasswordChangeForm(StyledMixin, PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()


class StyledPasswordResetForm(StyledMixin, PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()

    def get_users(self, email):
        return (user for user in super().get_users(email) if user.is_staff)


class StyledSetPasswordForm(StyledMixin, SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()


class StaffUserForm(StyledMixin, forms.ModelForm):
    role = forms.ChoiceField(label="CRM role", required=False)

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "is_active"]

    def __init__(self, *args, actor=None, **kwargs):
        from .roles import ROLE_ORDER, SUPER_ADMIN, primary_role

        self.actor = actor
        super().__init__(*args, **kwargs)
        self.fields["role"].choices = [("", "No CRM role")] + [
            (name, name) for name in ROLE_ORDER if name != SUPER_ADMIN
        ]
        if self.instance and self.instance.pk:
            role = primary_role(self.instance)
            self.initial["role"] = "" if role in ("Staff", SUPER_ADMIN) else role
        if self.instance and self.instance.pk == getattr(actor, "pk", None):
            self.fields["role"].disabled = True
            self.fields["is_active"].disabled = True
            self.fields["role"].help_text = "You cannot change your own role."
            self.fields["is_active"].help_text = "You cannot deactivate your own account."
        self.fields["email"].required = True
        self.style()

    def clean_is_active(self):
        active = self.cleaned_data["is_active"]
        user = self.instance
        if user.pk and user.is_superuser and user.is_active and not active:
            if not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=user.pk).exists():
                raise forms.ValidationError("The last active superuser cannot be deactivated.")
        return active

    def save(self, commit=True):
        from django.contrib.auth.models import Group

        from .roles import ROLE_ORDER, SUPER_ADMIN

        user = super().save(commit=False)
        user.is_staff = True
        if commit:
            user.save()
            if not self.fields["role"].disabled:
                role = (self.cleaned_data.get("role") or "").strip()
                crm_groups = Group.objects.filter(name__in=[n for n in ROLE_ORDER if n != SUPER_ADMIN])
                user.groups.remove(*crm_groups)
                if role and role != SUPER_ADMIN:
                    group = Group.objects.filter(name=role).first()
                    if group:
                        user.groups.add(group)
        return user


class AmenityCatalogForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = AmenityCatalog
        fields = ["name", "kind", "description", "icon", "display_order", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        duplicate = AmenityCatalog.objects.filter(name__iexact=name)
        if self.instance.pk:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise forms.ValidationError("An amenity with this name already exists.")
        return name


class LeadForm(StyledMixin, forms.ModelForm):
    follow_up_at = DateTimeLocalField(required=False, label="Next follow-up")
    source = forms.ChoiceField(choices=LEAD_SOURCES)

    class Meta:
        model = Lead
        fields = ["name", "phone", "email", "project", "interested_configuration", "source", "intent", "stage", "follow_up_at", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = Project.objects.filter(archived_at__isnull=True).order_by("name")
        self.fields["project"].required = False
        self.fields["email"].required = False
        self.fields["message"].required = False
        self.fields["message"].label = "Requirements / notes"
        current = self.instance.source if self.instance and self.instance.pk else None
        if current and current not in dict(LEAD_SOURCES):
            self.fields["source"].choices = [(current, current)] + LEAD_SOURCES
        if user is not None and user.has_perm("realty.assign_lead"):
            self.fields["assigned_to"] = forms.ModelChoiceField(
                queryset=assignable_users(), required=False, label="Owner", empty_label="Unassigned"
            )
            self.fields["assigned_to"].initial = self.instance.assigned_to_id if self.instance.pk else None
        self.style()

    def clean_phone(self):
        value = normalize_phone(self.cleaned_data["phone"])
        if not PHONE_RE.fullmatch(value):
            raise forms.ValidationError("Enter a valid Indian mobile number.")
        return value


class AssignLeadForm(StyledMixin, forms.Form):
    assigned_to = forms.ModelChoiceField(queryset=None, required=False, label="Owner", empty_label="Unassigned")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = assignable_users()
        self.style()


class LeadStageForm(StyledMixin, forms.Form):
    stage = forms.ChoiceField(choices=Lead.STAGES)
    follow_up_at = DateTimeLocalField(required=False, label="Next follow-up")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()


class SiteVisitForm(StyledMixin, forms.ModelForm):
    scheduled_at = DateTimeLocalField(label="Date and time")

    class Meta:
        model = SiteVisit
        fields = ["lead", "project", "agent", "scheduled_at", "status", "notes", "feedback", "next_action"]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 3}),
            "feedback": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["lead"].queryset = leads_for(user).exclude(stage__in=["won", "lost"]) if not self.instance.pk else leads_for(user)
        self.fields["project"].queryset = Project.objects.filter(archived_at__isnull=True).order_by("name")
        self.fields["project"].required = False
        if user.has_perm("realty.assign_lead"):
            self.fields["agent"].queryset = assignable_users()
            self.fields["agent"].required = True
        else:
            del self.fields["agent"]
        if not self.instance.pk:
            self.fields["status"].choices = [c for c in SiteVisit.STATUS if c[0] in SiteVisit.OPEN_STATUSES]
        self.style()

    def clean_scheduled_at(self):
        value = self.cleaned_data["scheduled_at"]
        changed = not self.instance.pk or "scheduled_at" in self.changed_data
        if value and changed and value < timezone.now():
            raise forms.ValidationError("Choose a future date and time.")
        return value

    def clean(self):
        cleaned = super().clean()
        when = cleaned.get("scheduled_at")
        status = cleaned.get("status") or SiteVisit.STATUS[0][0]
        if not when or status not in SiteVisit.OPEN_STATUSES:
            return cleaned
        agent = cleaned.get("agent") if "agent" in self.fields else self.user
        lead = cleaned.get("lead")
        window = timedelta(minutes=60)
        existing = SiteVisit.objects.filter(
            status__in=SiteVisit.OPEN_STATUSES,
            scheduled_at__gt=when - window,
            scheduled_at__lt=when + window,
        )
        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)
        if agent:
            clash = existing.filter(agent=agent).select_related("lead").first()
            if clash:
                who = agent.get_full_name() or agent.get_username()
                self.add_error(
                    "scheduled_at",
                    f"{who} already has a visit with {clash.lead.name} at "
                    f"{timezone.localtime(clash.scheduled_at):%d %b, %I:%M %p}. Leave at least one hour between visits.",
                )
        if lead:
            clash = existing.filter(lead=lead).first()
            if clash:
                self.add_error("scheduled_at", "This customer already has a visit within an hour of that time.")
        return cleaned

    def save(self, commit=True):
        visit = super().save(commit=False)
        if "agent" not in self.fields and not visit.agent_id:
            visit.agent = self.user
        if commit:
            visit.save()
        return visit


class FollowUpTaskForm(StyledMixin, forms.ModelForm):
    due_at = DateTimeLocalField(label="Due")

    class Meta:
        model = FollowUpTask
        fields = ["title", "due_at", "priority", "assigned_to", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2, "placeholder": "What should happen?"})}

    def __init__(self, *args, user=None, lead=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["notes"].required = False
        self.fields["title"].widget.attrs.setdefault("placeholder", "Call back, send brochure, confirm visit…")
        if user is not None and user.has_perm("realty.assign_lead"):
            self.fields["assigned_to"].queryset = assignable_users()
            self.fields["assigned_to"].required = False
            if lead and lead.assigned_to_id:
                self.fields["assigned_to"].initial = lead.assigned_to_id
        else:
            del self.fields["assigned_to"]
        self.style()


class ImageValidationMixin:
    image_fields = ("image",)

    def _clean_image(self, name):
        upload = self.cleaned_data.get(name)
        if upload and hasattr(upload, "content_type"):
            validate_image(upload)
        return upload

    def clean_image(self):
        return self._clean_image("image")

    def clean_logo(self):
        return self._clean_image("logo")

    def clean_photo(self):
        return self._clean_image("photo")


class SlugMixin:
    slug_source = "name"
    slug_fallback = "item"

    def clean_slug(self):
        from realty.slugs import is_reserved_slug, make_unique_slug, normalize_slug

        raw = self.cleaned_data.get("slug") or self.data.get(self.slug_source, "")
        slug = normalize_slug(raw, fallback=self.slug_fallback)
        if not slug:
            raise forms.ValidationError("Enter a URL slug.")
        if is_reserved_slug(slug):
            raise forms.ValidationError(
                f"“{slug}” is reserved for system URLs. Choose a different slug."
            )
        model = self._meta.model
        clash = model.objects.filter(slug=slug)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            # Blank/auto path: uniquify. Manual typed slug: error.
            typed = (self.data.get("slug") or "").strip()
            if typed:
                raise forms.ValidationError("Another record already uses this slug.")
            slug = make_unique_slug(
                model,
                slug,
                exclude_pk=self.instance.pk,
                fallback=self.slug_fallback,
            )
        return slug


PROJECT_SEO_FIELDS = [
    "seo_title", "seo_description", "focus_keyword", "secondary_keywords", "seo_keywords", "seo_excerpt", "slug",
    "canonical_url", "robots_index", "robots_follow", "max_image_preview", "max_snippet", "max_video_preview",
    "meta_author", "meta_publisher", "meta_language", "breadcrumb_title", "breadcrumb_parent",
    "seo_h1", "image_alt", "og_title", "og_description", "og_image",
    "twitter_card", "twitter_title", "twitter_description", "twitter_image", "schema_type",
    "custom_schema_json", "redirect_url", "seo_last_modified", "custom_head_scripts",
]
PROJECT_SEO_ADVANCED_FIELDS = ("custom_head_scripts",)
PROJECT_FIELDS = [
    "name", "project_name", "builder", "location", "property_type", "category", "status", "bhk",
    "carpet_area_sqft", "carpet_area_max_sqft", "area_sqft", "area_max_sqft",
    "land_area", "total_units", "price_from", "pre_launch_price", "price_per_sqft", "rate_basis",
    "floor", "facing", "availability", "possession_date", "possession_note", "rera_number", "rera_verified_at", "verified_at",
    "short_description", "description", "highlights", "latitude", "longitude", "maps_embed_url", "video_url", "brochure",
    "image_alt", "featured", "slug", "seo_title", "seo_description",
    "focus_keyword", "secondary_keywords", "seo_keywords", "seo_excerpt",
    "canonical_url", "meta_robots", "robots_index", "robots_follow",
    "max_image_preview", "max_snippet", "max_video_preview",
    "meta_author", "meta_publisher", "meta_language", "breadcrumb_title", "breadcrumb_parent",
    "seo_h1", "og_title", "og_description", "og_image",
    "twitter_card", "twitter_title", "twitter_description", "twitter_image", "schema_type",
    "custom_schema_json", "redirect_url", "seo_last_modified", "custom_head_scripts",
]
VERIFICATION_FIELDS = ("rera_verified_at", "verified_at")
DECIMAL_DISPLAY_FIELDS = (
    "carpet_area_sqft", "carpet_area_max_sqft", "area_sqft", "area_max_sqft",
    "price_from", "pre_launch_price", "price_per_sqft", "latitude", "longitude",
)
LABELS = {
    "name": "Property Title",
    "project_name": "Project",
    "category": "Transaction Type",
    "status": "Construction Status",
    "bhk": "Configuration",
    "carpet_area_sqft": "Carpet From (Sq.Ft.)",
    "carpet_area_max_sqft": "Carpet To (Sq.Ft.)",
    "area_sqft": "Total Size From (Sq.Ft.)",
    "area_max_sqft": "Total Size To (Sq.Ft.)",
    "land_area": "Total Land Area",
    "total_units": "Total Units",
    "pre_launch_price": "Pre-Launch Price",
    "price_from": "Starting Price",
    "price_per_sqft": "Price Per Sq.Ft.",
    "possession_note": "Possession Window",
    "rera_number": "RERA Number",
    "rera_verified_at": "RERA checked on",
    "verified_at": "Details verified on",
    "short_description": "Short line under title",
    "description": "Project Overview (full text)",
    "highlights": "Highlights (one per line)",
    "image": "Cover image",
    "image_alt": "Image Alt Text",
    "slug": "SEO Slug",
    "seo_title": "SEO Title",
    "seo_description": "Meta Description",
    "focus_keyword": "Focus Keyword",
    "secondary_keywords": "Secondary Keywords",
    "canonical_url": "Canonical URL",
    "meta_robots": "Meta Robots",
    "seo_keywords": "SEO Keywords",
    "seo_excerpt": "SEO Excerpt",
    "meta_author": "Meta Author",
    "meta_publisher": "Meta Publisher",
    "meta_language": "Meta Language",
    "breadcrumb_title": "Breadcrumb Title",
    "breadcrumb_parent": "Breadcrumb Parent",
    "robots_index": "Robots Index",
    "robots_follow": "Link Following",
    "max_image_preview": "Max Image Preview",
    "max_snippet": "Max Snippet",
    "max_video_preview": "Max Video Preview",
    "custom_head_scripts": "Custom Head Scripts",
    "custom_schema_json": "Custom Schema JSON-LD",
    "redirect_url": "Redirect URL",
    "seo_last_modified": "Last Modified Date",
    "seo_h1": "H1 Heading",
    "og_title": "Open Graph Title",
    "og_description": "Open Graph Description",
    "og_image": "OG Image",
    "twitter_card": "Twitter Card Type",
    "twitter_title": "Twitter Title",
    "twitter_description": "Twitter Description",
    "twitter_image": "Twitter Image",
    "schema_type": "Schema Type",
    "featured": "Feature on the homepage",
    "maps_embed_url": "Google Maps embed",
    "latitude": "Latitude",
    "longitude": "Longitude",
}


def plain_decimal(value):
    if value is None:
        return value
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def attach_auto_redirect_field(form):
    """Optional CRM control for SEOContent.auto_redirect_on_slug_change."""
    if "slug" not in form.fields:
        return
    initial = True
    instance = getattr(form, "instance", None)
    if instance is not None and instance.pk:
        try:
            from django.contrib.contenttypes.models import ContentType
            from seo.models import SEOContent

            ct = ContentType.objects.get_for_model(instance)
            row = (
                SEOContent.objects.filter(content_type=ct, object_id=instance.pk)
                .only("auto_redirect_on_slug_change")
                .first()
            )
            if row is not None:
                initial = row.auto_redirect_on_slug_change
        except Exception:
            initial = True
    form.fields["auto_redirect_on_slug_change"] = forms.BooleanField(
        required=False,
        initial=initial,
        label="Auto-create 301 when slug changes",
        help_text="ON = create a permanent redirect from the old URL to the new path.",
    )


def apply_auto_redirect_preference(form, obj):
    if "auto_redirect_on_slug_change" not in getattr(form, "fields", {}):
        return
    if "auto_redirect_on_slug_change" not in form.cleaned_data:
        return
    from seo.services import ensure_content

    ensure_content(obj, auto_redirect_on_slug_change=bool(form.cleaned_data["auto_redirect_on_slug_change"]))


def sync_auto_redirect_before_save(form):
    """Push the checkbox value onto SEOContent before model save triggers SEO sync."""
    if "auto_redirect_on_slug_change" not in getattr(form, "fields", {}):
        return
    if "auto_redirect_on_slug_change" not in form.cleaned_data:
        return
    instance = getattr(form, "instance", None)
    if instance is None or not instance.pk:
        return
    try:
        from django.contrib.contenttypes.models import ContentType
        from seo.models import SEOContent

        ct = ContentType.objects.get_for_model(instance)
        SEOContent.objects.filter(content_type=ct, object_id=instance.pk).update(
            auto_redirect_on_slug_change=bool(form.cleaned_data["auto_redirect_on_slug_change"]),
        )
    except Exception:
        return


def resolve_choice(raw, choices, *, blank_ok=False, field_label="value"):
    """Map typed text to a choices key (accepts key or label, case-insensitive)."""
    text = (raw or "").strip()
    if not text:
        if blank_ok:
            return ""
        raise forms.ValidationError(f"Enter the {field_label}.")
    by_key = {str(key).casefold(): key for key, _label in choices}
    by_label = {str(label).casefold(): key for key, label in choices}
    if text.casefold() in by_key:
        return by_key[text.casefold()]
    if text.casefold() in by_label:
        return by_label[text.casefold()]
    options = ", ".join(label for _key, label in choices)
    raise forms.ValidationError(f"Enter a valid {field_label} (e.g. {options}).")


def text_choice_field(*, label, choices, required, initial="", help_text="", placeholder="", list_id=""):
    attrs = {"autocomplete": "off"}
    if placeholder:
        attrs["placeholder"] = placeholder
    if list_id:
        attrs["list"] = list_id
    return forms.CharField(
        label=label,
        required=required,
        initial=initial or "",
        help_text=help_text,
        widget=forms.TextInput(attrs=attrs),
    )


class ProjectForm(LimitFieldsMixin, StyledMixin, ImageValidationMixin, SlugMixin, forms.ModelForm):
    image_fields = ("image", "og_image", "twitter_image")

    class Meta:
        model = Project
        fields = PROJECT_FIELDS
        widgets = {
            "short_description": forms.Textarea(attrs={"rows": 3, "maxlength": 300, "data-count": "300"}),
            "description": forms.Textarea(attrs={"rows": 7}),
            "highlights": forms.Textarea(attrs={"rows": 4, "placeholder": "One highlight per line"}),
            "possession_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "rera_verified_at": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "verified_at": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "seo_title": forms.TextInput(attrs={"maxlength": 170, "data-count": "60"}),
            "seo_description": forms.Textarea(attrs={"rows": 3, "maxlength": 300, "data-count": "160"}),
            "focus_keyword": forms.TextInput(attrs={"placeholder": "e.g. 3 BHK flat in Sector 150"}),
            "secondary_keywords": forms.Textarea(attrs={"rows": 3, "placeholder": "One keyword per line"}),
            "seo_keywords": forms.Textarea(attrs={"rows": 2, "placeholder": "Blank = focus + secondary keywords"}),
            "seo_excerpt": forms.Textarea(attrs={
                "rows": 2, "maxlength": 600, "data-count-words": "60",
                "placeholder": "Blank = meta description",
            }),
            "seo_h1": forms.TextInput(attrs={"placeholder": "Leave blank to use the property title"}),
            "og_title": forms.TextInput(attrs={"maxlength": 170, "data-count": "60", "placeholder": "Blank = SEO title"}),
            "og_description": forms.Textarea(attrs={"rows": 3, "maxlength": 300, "data-count": "160", "placeholder": "Blank = meta description"}),
            "twitter_title": forms.TextInput(attrs={"maxlength": 170, "data-count": "60", "placeholder": "Blank = Open Graph / SEO title"}),
            "twitter_description": forms.Textarea(attrs={
                "rows": 3, "maxlength": 300, "data-count": "160",
                "placeholder": "Blank = Open Graph / meta description",
            }),
            "canonical_url": forms.URLInput(attrs={"placeholder": "https://"}),
            "redirect_url": forms.URLInput(attrs={"placeholder": "https://"}),
            "meta_author": forms.TextInput(attrs={"placeholder": "Blank = company name"}),
            "meta_publisher": forms.TextInput(attrs={"placeholder": "Blank = company name"}),
            "meta_language": forms.TextInput(attrs={"placeholder": "Blank = en-IN"}),
            "breadcrumb_title": forms.TextInput(attrs={"placeholder": "Blank = H1 / title"}),
            "breadcrumb_parent": forms.TextInput(attrs={"placeholder": "Blank = location"}),
            "custom_schema_json": forms.Textarea(attrs={"rows": 6, "placeholder": '{"@context":"https://schema.org","@type":"Apartment"}'}),
            "custom_head_scripts": forms.Textarea(attrs={"rows": 4, "placeholder": "<!-- trusted head HTML only -->"}),
            "seo_last_modified": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "brochure": forms.ClearableFileInput(attrs={"accept": "application/pdf"}),
            "maps_embed_url": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": '<iframe src="https://www.google.com/maps/embed?pb=..." ...></iframe>',
            }),
        }

    def __init__(self, *args, seo_only=False, can_verify=False, only_fields=None, **kwargs):
        if seo_only:
            only_fields = list(PROJECT_SEO_FIELDS)
        super().__init__(*args, only_fields=only_fields, **kwargs)
        for name, label in LABELS.items():
            if name in self.fields:
                self.fields[name].label = label
        if "slug" in self.fields:
            self.fields["slug"].required = False
            self.fields["slug"].help_text = "Leave blank to create it from the title. Changing it breaks old links unless auto-redirect is on."
        attach_auto_redirect_field(self)
        if "seo_title" in self.fields:
            self.fields["seo_title"].help_text = ""
        if "seo_description" in self.fields:
            self.fields["seo_description"].help_text = ""
        if "focus_keyword" in self.fields:
            self.fields["focus_keyword"].help_text = ""
        if "secondary_keywords" in self.fields:
            self.fields["secondary_keywords"].help_text = "One keyword per line."
        if "canonical_url" in self.fields:
            self.fields["canonical_url"].required = False
            self.fields["canonical_url"].help_text = "Leave blank to use this page’s public URL."
        if "meta_robots" in self.fields:
            # Prefer Index/Follow + max-* fields; keep legacy column but hide from editor UI.
            self.fields.pop("meta_robots", None)
        for name, help_text in (
            ("seo_keywords", "Auto from focus + secondary keywords. Override only if you need a custom list."),
            ("seo_excerpt", "Auto from meta description. Max 60 words — short summary for feeds/snippets."),
            ("twitter_card", "Card layout on X/Twitter. Default = summary large image."),
            ("twitter_title", "Blank falls back to Open Graph title, then SEO title."),
            ("twitter_description", "Blank falls back to Open Graph description, then meta description."),
            ("twitter_image", "Blank falls back to OG image, then cover photo."),
            ("meta_author", "Auto = company name from Site settings."),
            ("meta_publisher", "Auto = company name from Site settings."),
            ("meta_language", "Auto = en-IN."),
            ("breadcrumb_title", "Auto = H1 / property title."),
            ("breadcrumb_parent", "Auto = location name."),
            ("robots_index", "Auto = index when published, noindex for drafts."),
            ("robots_follow", "Auto = follow."),
            ("max_image_preview", "Auto = large."),
            ("max_snippet", "Auto = −1 (unlimited). Enter a number to cap characters."),
            ("max_video_preview", "Auto = −1 (unlimited). Enter seconds to cap video preview."),
            ("custom_schema_json", "Optional JSON-LD override. Blank keeps auto schema."),
            ("redirect_url", "Optional https destination. When set, Current URL 301-redirects here."),
            ("seo_last_modified", "Auto = last saved time. Override only if needed for SEO lastmod."),
            ("custom_head_scripts", "Restricted to publishers. Raw head HTML — use carefully."),
        ):
            if name in self.fields:
                self.fields[name].required = False
                self.fields[name].help_text = help_text
        if "seo_last_modified" in self.fields:
            self.fields["seo_last_modified"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"]
        if not can_verify:
            for name in PROJECT_SEO_ADVANCED_FIELDS:
                self.fields.pop(name, None)
        if "seo_h1" in self.fields:
            self.fields["seo_h1"].help_text = "Manual override. Blank uses the property title. H2/H3 come from Overview."
        if "image_alt" in self.fields:
            self.fields["image_alt"].help_text = "Manual. Describes the featured / cover image."
        if "og_title" in self.fields:
            self.fields["og_title"].help_text = "Blank falls back to SEO title, then property title."
        if "og_description" in self.fields:
            self.fields["og_description"].help_text = "Blank falls back to meta description."
        if "og_image" in self.fields:
            self.fields["og_image"].required = False
            self.fields["og_image"].help_text = "Blank falls back to the cover / gallery image. JPG, PNG or WebP up to 5 MB."
        if "twitter_card" in self.fields:
            self.fields["twitter_card"].help_text = "Automatic default is Summary large image."
        if "schema_type" in self.fields:
            self.fields["schema_type"].required = False
            self.fields["schema_type"].help_text = "Used when automatic schema is off."
            self.fields["schema_auto"] = forms.BooleanField(
                required=False,
                initial=not bool((getattr(self.instance, "schema_type", "") or "").strip()),
                label="Enable automatic schema",
                help_text="ON = schema type is chosen from the property type.",
            )
        if "seo_title" in self.fields:
            self.fields["seo_title"].widget.attrs["data-count-label"] = "Recommended: around 50–60 characters"
        if "seo_description" in self.fields:
            self.fields["seo_description"].widget.attrs["data-count-label"] = "Suggested editorial target: 150–160 characters"
        if "robots_index" in self.fields:
            self.fields["robots_index"].help_text = "Automatic when blank (index if published). Override only if needed."
        if "robots_follow" in self.fields:
            self.fields["robots_follow"].help_text = "Automatic when blank (follow). Override only if needed."
        if "canonical_url" in self.fields:
            self.fields["canonical_url"].help_text = "Automatic from the public URL. Fill only to override."
        if "maps_embed_url" in self.fields:
            self.fields["maps_embed_url"].required = False
            self.fields["maps_embed_url"].help_text = (
                "Google Maps → Share → Embed a map → copy the iframe (or just the embed URL). "
                "The website Location tab shows this Google map; if blank, lat/long uses OpenStreetMap."
            )
        self.builder_suggestions = list(Builder.objects.order_by("name").values_list("name", flat=True))
        self.location_suggestions = [
            f"{loc.name}, {loc.city}" for loc in Location.objects.order_by("city", "name")
        ]
        if "builder" in self.fields:
            initial_builder = ""
            if getattr(self.instance, "builder_id", None):
                initial_builder = self.instance.builder.name
            elif self.initial.get("builder"):
                value = self.initial["builder"]
                initial_builder = value.name if isinstance(value, Builder) else str(value)
            self.fields["builder"] = forms.CharField(
                label="Builder",
                max_length=150,
                required=True,
                initial=initial_builder,
                help_text="Type the developer name. Existing builders are matched; a new name is added automatically.",
                widget=forms.TextInput(attrs={
                    "list": "builder-suggestions",
                    "autocomplete": "off",
                    "placeholder": "e.g. Godrej Properties",
                }),
            )
        if "location" in self.fields:
            initial_location = ""
            if getattr(self.instance, "location_id", None):
                loc = self.instance.location
                initial_location = f"{loc.name}, {loc.city}"
            elif self.initial.get("location"):
                value = self.initial["location"]
                if isinstance(value, Location):
                    initial_location = f"{value.name}, {value.city}"
                else:
                    initial_location = str(value)
            self.fields["location"] = forms.CharField(
                label="Location",
                max_length=220,
                required=True,
                initial=initial_location,
                help_text="Type sector/area, optionally with city (e.g. Sector 150, Noida). New locations are added automatically.",
                widget=forms.TextInput(attrs={
                    "list": "location-suggestions",
                    "autocomplete": "off",
                    "placeholder": "e.g. Sector 150, Noida",
                }),
            )
        # Property type: free text (no allowed-list check). Datalist = suggestions only.
        if "property_type" in self.fields:
            current = (getattr(self.instance, "property_type", "") if self.instance.pk else "") or ""
            if not current:
                current = self.initial.get("property_type") or getattr(self.fields["property_type"], "initial", "") or ""
            # Show known labels for old stored keys (apartment → Apartment).
            current = dict(Project.PROPERTY_TYPES).get(current, current)
            self.fields["property_type"] = text_choice_field(
                label="Property type",
                choices=Project.PROPERTY_TYPES,
                required=True,
                initial=current,
                help_text="Type anything you want. Suggestions appear as you type.",
                placeholder="e.g. Residential apartment, Villa, Plot…",
                list_id="property_type-suggestions",
            )
            self.property_type_suggestions = [lbl for _k, lbl in Project.PROPERTY_TYPES]
        choice_specs = (
            ("category", LABELS.get("category", "Transaction Type"), Project.TYPES, True, "e.g. Buy, Rent, Commercial"),
            ("status", LABELS.get("status", "Construction Status"), Project.STATUS, True, "e.g. Under Construction, New Launch"),
            ("rate_basis", "Rate calculated on", Project.RATE_BASIS, False, "e.g. Super area or Carpet area"),
            ("facing", "Facing", Project.FACING, False, "e.g. North, East"),
            ("availability", "Availability status", Project.AVAILABILITY, False, "e.g. Available, Sold out"),
        )
        for name, label, choices, required, placeholder in choice_specs:
            if name not in self.fields:
                continue
            current = ""
            if self.instance.pk:
                key = getattr(self.instance, name, "") or ""
                current = dict(choices).get(key, key)
            elif self.initial.get(name) not in (None, ""):
                key = self.initial[name]
                current = dict(choices).get(key, key)
            elif getattr(self.fields[name], "initial", None) not in (None, ""):
                key = self.fields[name].initial
                current = dict(choices).get(key, key)
            help_bits = ", ".join(lbl for _k, lbl in choices)
            self.fields[name] = text_choice_field(
                label=label,
                choices=choices,
                required=required,
                initial=current,
                help_text=f"Type freely. Accepted values: {help_bits}.",
                placeholder=placeholder,
                list_id=f"{name}-suggestions",
            )
            setattr(self, f"{name}_suggestions", [lbl for _k, lbl in choices])
        if "area_sqft" in self.fields:
            self.fields["area_sqft"].required = False
        if "price_from" in self.fields:
            self.fields["price_from"].widget.attrs.update({"inputmode": "decimal", "step": "1", "min": "0"})
        for name in ("carpet_area_sqft", "carpet_area_max_sqft", "area_sqft", "area_max_sqft", "price_per_sqft", "pre_launch_price"):
            if name in self.fields:
                self.fields[name].widget.attrs.update({"inputmode": "decimal", "step": "0.01", "min": "0"})
        if "carpet_area_sqft" in self.fields:
            self.fields["carpet_area_sqft"].help_text = "Optional carpet range start. Leave blank if unused."
        if "carpet_area_max_sqft" in self.fields:
            self.fields["carpet_area_max_sqft"].help_text = "Optional carpet range end."
        if "area_sqft" in self.fields:
            self.fields["area_sqft"].help_text = "Total size from, e.g. 1500. Leave 0 if unknown."
        if "area_max_sqft" in self.fields:
            self.fields["area_max_sqft"].help_text = "Total size to, e.g. 1599. Blank = single size."
        if "land_area" in self.fields:
            self.fields["land_area"].help_text = "e.g. 12 acres. Website Property Details → Total Land Area."
            self.fields["land_area"].widget.attrs["placeholder"] = "e.g. 12 acres"
        if "total_units" in self.fields:
            self.fields["total_units"].help_text = "Website Property Details → Total Units."
            self.fields["total_units"].widget.attrs.update({"inputmode": "numeric", "min": "0", "step": "1"})
        if "pre_launch_price" in self.fields:
            self.fields["pre_launch_price"].required = False
            self.fields["pre_launch_price"].help_text = (
                "Website Property Details → Pre-launch price. Amount in INR (e.g. 25000000). Blank = On request."
            )
            self.fields["pre_launch_price"].widget.attrs["placeholder"] = "e.g. 25000000"
        if "price_from" in self.fields:
            self.fields["price_from"].help_text = "Current starting / launch price in INR."
        if "rera_number" in self.fields:
            self.fields["rera_number"].help_text = "Shown on the website instead of builder name. Example: UPRERAPRJ123456."
            self.fields["rera_number"].widget.attrs["placeholder"] = "e.g. UPRERAPRJ123456"
        if self.instance.pk:
            for name in DECIMAL_DISPLAY_FIELDS:
                if name in self.fields:
                    self.initial[name] = plain_decimal(getattr(self.instance, name))
        if not can_verify:
            for name in VERIFICATION_FIELDS:
                self.fields.pop(name, None)
        self.style()

    def clean_slug(self):
        if "slug" not in self.fields:
            return self.instance.slug
        return super().clean_slug()

    def clean_builder(self):
        raw = (self.cleaned_data.get("builder") or "").strip()
        if not raw:
            raise forms.ValidationError("Enter the builder name.")
        if raw.isdigit():
            found = Builder.objects.filter(pk=int(raw)).first()
            if found:
                return found
        found = Builder.objects.filter(name__iexact=raw).first()
        if found:
            return found
        return Builder.objects.create(
            name=raw[:150],
            slug=unique_slug(Builder, raw),
            is_published=False,
        )

    def clean_location(self):
        raw = (self.cleaned_data.get("location") or "").strip()
        if not raw:
            raise forms.ValidationError("Enter the location.")
        if raw.isdigit():
            found = Location.objects.filter(pk=int(raw)).first()
            if found:
                return found
        name, city = raw, "Noida"
        if "," in raw:
            left, right = raw.split(",", 1)
            name, city = left.strip(), right.strip() or "Noida"
        found = Location.objects.filter(name__iexact=name, city__iexact=city).first()
        if found:
            return found
        found = Location.objects.filter(name__iexact=name).first()
        if found:
            return found
        return Location.objects.create(
            name=name[:120],
            city=city[:100],
            slug=unique_slug(Location, f"{name}-{city}"),
        )

    def clean_property_type(self):
        text = (self.cleaned_data.get("property_type") or "").strip()
        if not text:
            raise forms.ValidationError("Enter the property type.")
        return text[:80]

    def clean_category(self):
        return resolve_choice(self.cleaned_data.get("category"), Project.TYPES, field_label="transaction type")

    def clean_status(self):
        return resolve_choice(self.cleaned_data.get("status"), Project.STATUS, field_label="construction status")

    def clean_rate_basis(self):
        return resolve_choice(
            self.cleaned_data.get("rate_basis"), Project.RATE_BASIS, blank_ok=True, field_label="rate basis"
        )

    def clean_facing(self):
        return resolve_choice(self.cleaned_data.get("facing"), Project.FACING, blank_ok=True, field_label="facing")

    def clean_availability(self):
        return resolve_choice(
            self.cleaned_data.get("availability"), Project.AVAILABILITY, blank_ok=True, field_label="availability"
        )

    def clean_brochure(self):
        upload = self.cleaned_data.get("brochure")
        if upload and hasattr(upload, "content_type"):
            validate_pdf(upload)
        return upload

    def clean_og_image(self):
        return self._clean_image("og_image")

    def clean_twitter_image(self):
        return self._clean_image("twitter_image")

    def clean_seo_excerpt(self):
        text = (self.cleaned_data.get("seo_excerpt") or "").strip()
        if not text:
            return ""
        words = [w for w in text.split() if w]
        if len(words) > 60:
            raise forms.ValidationError("SEO Excerpt must be 60 words or fewer.")
        return text

    def clean_canonical_url(self):
        url = (self.cleaned_data.get("canonical_url") or "").strip()
        if not url:
            return ""
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise forms.ValidationError("Canonical URL must be an https:// address.")
        return url

    def clean_redirect_url(self):
        url = (self.cleaned_data.get("redirect_url") or "").strip()
        if not url:
            return ""
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise forms.ValidationError("Redirect URL must be an https:// address.")
        return url

    def clean_meta_robots(self):
        return resolve_choice(
            self.cleaned_data.get("meta_robots"), Project.META_ROBOTS, blank_ok=True, field_label="meta robots"
        )

    def clean_robots_index(self):
        return resolve_choice(
            self.cleaned_data.get("robots_index"), Project.ROBOTS_INDEX, blank_ok=True, field_label="index setting"
        )

    def clean_robots_follow(self):
        return resolve_choice(
            self.cleaned_data.get("robots_follow"), Project.ROBOTS_FOLLOW, blank_ok=True, field_label="follow setting"
        )

    def clean_max_image_preview(self):
        return resolve_choice(
            self.cleaned_data.get("max_image_preview"),
            Project.MAX_IMAGE_PREVIEW,
            blank_ok=True,
            field_label="max image preview",
        )

    def clean_twitter_card(self):
        return resolve_choice(
            self.cleaned_data.get("twitter_card") or "summary_large_image",
            Project.TWITTER_CARDS,
            field_label="Twitter card",
        )

    def clean_schema_type(self):
        return resolve_choice(
            self.cleaned_data.get("schema_type"), Project.SCHEMA_TYPES, blank_ok=True, field_label="schema type"
        )

    def clean_custom_schema_json(self):
        raw = (self.cleaned_data.get("custom_schema_json") or "").strip()
        if not raw:
            return ""
        import json
        try:
            parsed = json.loads(raw)
        except ValueError as exc:
            raise forms.ValidationError("Enter valid JSON for the schema override.") from exc
        if not isinstance(parsed, (dict, list)):
            raise forms.ValidationError("Schema JSON must be an object or an array.")
        return json.dumps(parsed, ensure_ascii=False)

    def clean_area_sqft(self):
        return self.cleaned_data.get("area_sqft") or Decimal("0")

    def clean_maps_embed_url(self):
        from realty.models import normalize_maps_embed_url

        raw = self.cleaned_data.get("maps_embed_url") or ""
        try:
            return normalize_maps_embed_url(raw)
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("schema_auto") and "schema_type" in self.fields:
            cleaned["schema_type"] = ""
        if "maps_embed_url" in cleaned and cleaned.get("maps_embed_url"):
            from realty.models import coords_from_maps_embed

            embed_lat, embed_lon = coords_from_maps_embed(cleaned["maps_embed_url"])
            if cleaned.get("latitude") is None and embed_lat is not None:
                cleaned["latitude"] = embed_lat
            if cleaned.get("longitude") is None and embed_lon is not None:
                cleaned["longitude"] = embed_lon
        if "price_from" not in self.fields and "latitude" not in self.fields and "maps_embed_url" not in self.fields:
            return cleaned
        if "price_from" in self.fields:
            price = cleaned.get("price_from")
            super_area = cleaned.get("area_sqft") or Decimal("0")
            carpet = cleaned.get("carpet_area_sqft")
            carpet_max = cleaned.get("carpet_area_max_sqft")
            largest = cleaned.get("area_max_sqft")
            if price is not None and price <= 0:
                self.add_error("price_from", "Enter the starting price in rupees.")
            if carpet is not None and carpet < 0:
                self.add_error("carpet_area_sqft", "Carpet area cannot be negative.")
            if carpet and super_area and carpet > super_area:
                self.add_error("carpet_area_sqft", "Carpet area cannot be larger than the super area.")
            if carpet_max and carpet and carpet_max < carpet:
                self.add_error("carpet_area_max_sqft", "Carpet To must be at least Carpet From.")
            if carpet_max and not carpet:
                self.add_error("carpet_area_sqft", "Enter Carpet From before Carpet To.")
            if largest and super_area and largest < super_area:
                self.add_error("area_max_sqft", "Super To must be at least Super From.")
            if largest and not super_area:
                self.add_error("area_sqft", "Enter Super From before Super To.")
            # Auto rate only when area is present — never block draft save for a missing area.
            basis = cleaned.get("rate_basis")
            if basis and price:
                area = super_area if basis == "super" else carpet
                if area:
                    cleaned["price_per_sqft"] = (price / area).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if "latitude" in self.fields or "longitude" in self.fields:
            lat, lon = cleaned.get("latitude"), cleaned.get("longitude")
            if (lat is None) != (lon is None):
                self.add_error("longitude" if lon is None else "latitude", "Enter both latitude and longitude, or neither.")
        return cleaned

    def save(self, commit=True):
        sync_auto_redirect_before_save(self)
        obj = super().save(commit=commit)
        if commit:
            apply_auto_redirect_preference(self, obj)
        return obj


class GalleryUploadForm(forms.Form):
    gallery_category = forms.ChoiceField(
        label="Image type",
        choices=list(ProjectImage.CATEGORIES),
        required=False,
        widget=forms.HiddenInput(attrs={"data-gallery-category": "1"}),
    )
    gallery_images = MultipleImageField(label="Upload more images", required=False)

    def clean(self):
        cleaned = super().clean()
        files = cleaned.get("gallery_images") or []
        raw = (cleaned.get("gallery_category") or "").strip()
        if files and not raw:
            self.add_error(
                "gallery_category",
                "Choose a page section first (Overview, Price & Plans, Gallery…), then upload.",
            )
        elif raw:
            cleaned["gallery_category"] = ProjectImage.normalize_category(raw)
        return cleaned


class FloorPlanForm(StyledMixin, ImageValidationMixin, forms.ModelForm):
    class Meta:
        model = FloorPlan
        fields = ["configuration", "title", "super_area_sqft", "carpet_area_sqft", "price", "image"]
        labels = {
            "super_area_sqft": "Super area (sq.ft.)",
            "carpet_area_sqft": "Carpet area (sq.ft.)",
            "price": "Starting price (₹)",
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["configuration"].widget.attrs["placeholder"] = "e.g. 3 BHK"
        self.style()

    def clean(self):
        cleaned = super().clean()
        super_area, carpet = cleaned.get("super_area_sqft"), cleaned.get("carpet_area_sqft")
        if super_area and carpet and carpet > super_area:
            self.add_error("carpet_area_sqft", "Carpet area cannot be larger than the super area.")
        return cleaned


class SpecificationForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = ProjectSpecification
        fields = ["title", "detail"]
        widgets = {"detail": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].widget.attrs["placeholder"] = "e.g. Flooring"
        self.fields["detail"].widget.attrs["placeholder"] = "e.g. Vitrified tiles in living and bedrooms"
        self.style()
        self.fields["title"].widget.attrs.pop("required", None)
        self.fields["detail"].widget.attrs.pop("required", None)


SpecificationFormSet = forms.inlineformset_factory(
    Project, ProjectSpecification, form=SpecificationForm, extra=1, can_delete=True, max_num=30, validate_max=True
)


class StatusActionForm(forms.Form):
    ACTIONS = ["submit", "publish", "reject", "unpublish", "archive", "restore"]
    action = forms.ChoiceField(choices=[(a, a) for a in ACTIONS])
    note = forms.CharField(max_length=240, required=False)


class LeadNoteForm(StyledMixin, forms.Form):
    kind = forms.ChoiceField(choices=[("note", "Note"), ("call", "Call")], initial="note")
    body = forms.CharField(label="Add a note", max_length=2000, widget=forms.Textarea(attrs={"rows": 3, "placeholder": "What was discussed? Next step?"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()


class BuilderForm(StyledMixin, ImageValidationMixin, SlugMixin, forms.ModelForm):
    image_fields = ("logo", "cover")

    class Meta:
        model = Builder
        fields = [
            "name", "slug", "tagline", "website", "logo", "cover", "about", "highlights",
            "video_url", "brochure", "years_in_business", "projects_delivered", "homes_delivered",
            "stats_source", "seo_title", "seo_description", "display_order", "is_featured", "is_published",
        ]
        widgets = {
            "about": forms.Textarea(attrs={"rows": 4}),
            "highlights": forms.Textarea(attrs={"rows": 4}),
            "seo_description": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        attach_auto_redirect_field(self)
        self.style()

    def clean_cover(self):
        return self._clean_image("cover")

    def save(self, commit=True):
        sync_auto_redirect_before_save(self)
        obj = super().save(commit=commit)
        if commit:
            apply_auto_redirect_preference(self, obj)
        return obj


class LocationForm(FieldGroupsMixin, StyledMixin, ImageValidationMixin, SlugMixin, forms.ModelForm):
    field_group_defs = (
        (
            "Homepage · Explore by Location",
            "Tick Featured to show this sector on the homepage (up to four). Lower order = earlier.",
            ["is_featured", "display_order"],
        ),
        (
            "Location details",
            "Manual address fields used for the public sector page and LocalBusiness schema.",
            ["name", "country", "state", "city", "area", "address", "postal_code"],
        ),
        (
            "Map and contact",
            "Pin, phone and Google profile links.",
            ["latitude", "longitude", "business_phone", "google_maps_url", "google_business_url"],
        ),
        (
            "Coverage and media",
            "Service areas (multi-select), hero image, hours and overview.",
            ["service_areas", "image", "opening_hours", "about"],
        ),
        (
            "Sector page hero & copy",
            "Hero heading, summary, advantages, infrastructure and landmarks for /locations/<slug>/.",
            [
                "hero_title", "eyebrow", "summary", "highlights", "reasons",
                "infrastructure", "landmarks", "video_url",
            ],
        ),
        (
            "Sector section visibility",
            "Hide a section even when content exists. Empty sections stay hidden automatically.",
            [
                "show_overview", "show_projects", "show_faqs", "show_prices", "show_connectivity",
                "show_map", "show_advantages", "show_launches", "show_gallery",
                "show_infrastructure", "show_landmarks", "show_nearby", "sections_order",
            ],
        ),
        (
            "Location SEO",
            "Manual title, meta description and optional canonical for search results.",
            ["seo_title", "seo_description", "canonical_url"],
        ),
        (
            "Location schema",
            "Automatic LocalBusiness / subtype from location data. Turn OFF to pick a type manually.",
            ["schema_auto", "schema_type"],
        ),
        (
            "URL",
            "Slug for the public sector page.",
            ["slug"],
        ),
    )

    class Meta:
        model = Location
        fields = [
            "name", "country", "state", "city", "area", "address", "postal_code", "slug",
            "eyebrow", "hero_title", "summary", "about", "highlights", "reasons",
            "infrastructure", "landmarks", "video_url", "image",
            "latitude", "longitude", "business_phone", "google_maps_url", "google_business_url",
            "service_areas", "opening_hours", "seo_title", "seo_description", "canonical_url",
            "schema_auto", "schema_type", "display_order", "is_featured",
            "show_overview", "show_advantages", "show_connectivity", "show_infrastructure",
            "show_landmarks", "show_projects", "show_gallery", "show_faqs", "show_prices",
            "show_nearby", "show_launches", "show_map", "sections_order",
        ]
        labels = {
            "name": "Location Name",
            "area": "Area / Locality",
            "address": "Complete Address",
            "postal_code": "Postal Code",
            "business_phone": "Business Phone",
            "google_maps_url": "Google Maps URL",
            "google_business_url": "Google Business Profile URL",
            "service_areas": "Service Areas",
            "image": "Hero / cover image",
            "opening_hours": "Opening Hours",
            "about": "Sector overview",
            "hero_title": "Hero heading (H1)",
            "summary": "Hero description",
            "highlights": "Hero highlight points",
            "reasons": "Location advantages",
            "infrastructure": "Infrastructure developments",
            "landmarks": "Nearby landmarks",
            "seo_title": "Location SEO Title",
            "seo_description": "Location Meta Description",
            "canonical_url": "Canonical URL",
            "schema_auto": "Enable automatic schema",
            "schema_type": "Schema Type",
            "is_featured": "Show on homepage Explore by Location",
            "display_order": "Homepage / list order",
            "sections_order": "Section order",
            "show_overview": "Show overview",
            "show_advantages": "Show advantages",
            "show_connectivity": "Show connectivity",
            "show_infrastructure": "Show infrastructure",
            "show_landmarks": "Show landmarks",
            "show_projects": "Show projects",
            "show_gallery": "Show gallery",
            "show_faqs": "Show FAQs",
            "show_prices": "Show price trends",
            "show_nearby": "Show nearby sectors",
            "show_launches": "Show launches",
            "show_map": "Show map block",
        }
        widgets = {
            "about": forms.Textarea(attrs={"rows": 4}),
            "highlights": forms.Textarea(attrs={"rows": 4}),
            "reasons": forms.Textarea(attrs={"rows": 4}),
            "infrastructure": forms.Textarea(attrs={"rows": 4, "placeholder": "One development per line"}),
            "landmarks": forms.Textarea(attrs={"rows": 3, "placeholder": "One landmark per line"}),
            "sections_order": forms.TextInput(attrs={
                "placeholder": "overview,projects,faqs,prices,connectivity,map,advantages,launches,gallery,infrastructure,landmarks",
            }),
            "seo_title": forms.TextInput(attrs={"maxlength": 170, "data-count": "60"}),
            "seo_description": forms.Textarea(attrs={"rows": 3, "maxlength": 300, "data-count": "160"}),
            "canonical_url": forms.URLInput(attrs={"placeholder": "https://… leave blank for automatic"}),
            "hero_title": forms.TextInput(attrs={"placeholder": "Blank = city + sector name"}),
            "service_areas": forms.SelectMultiple(attrs={"size": 6}),
            "address": forms.TextInput(attrs={"placeholder": "Plot / street / landmark"}),
            "opening_hours": forms.TextInput(attrs={"placeholder": "Mo-Sa 10:00-19:00"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        attach_auto_redirect_field(self)
        if "seo_title" in self.fields:
            self.fields["seo_title"].widget.attrs["data-count-label"] = "Recommended: around 50–60 characters"
        if "seo_description" in self.fields:
            self.fields["seo_description"].widget.attrs["data-count-label"] = (
                "Suggested editorial target: 150–160 characters"
            )
        if "service_areas" in self.fields:
            qs = Location.objects.order_by("city", "name")
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            self.fields["service_areas"].queryset = qs
            self.fields["service_areas"].help_text = "Hold Ctrl/Cmd to select multiple covered areas."
        if "schema_auto" in self.fields:
            self.fields["schema_auto"].help_text = (
                "ON = LocalBusiness or RealEstateAgent from phone / GBP / hours. OFF = choose Schema Type."
            )
        if "is_featured" in self.fields:
            self.fields["is_featured"].help_text = (
                "Checked locations appear first in homepage Explore by Location (up to four)."
            )
        if "display_order" in self.fields:
            self.fields["display_order"].help_text = "Lower numbers appear earlier among featured locations."
            self.fields["display_order"].widget.attrs.update({"min": "0", "step": "1"})
        lat, lon = self.fields.get("latitude"), self.fields.get("longitude")
        if lat and lon:
            self.fields["latitude"].help_text = "Manual map pin latitude."
            self.fields["longitude"].help_text = "Manual map pin longitude."
        self.style()

    def clean(self):
        cleaned = super().clean()
        lat, lon = cleaned.get("latitude"), cleaned.get("longitude")
        if (lat is None) ^ (lon is None):
            self.add_error(
                "longitude" if lon is None else "latitude",
                "Enter both latitude and longitude, or neither.",
            )
        if cleaned.get("schema_auto"):
            cleaned["schema_type"] = ""
        order = (cleaned.get("sections_order") or "").strip()
        if order:
            parts = [part.strip().lower() for part in order.split(",") if part.strip()]
            unknown = [part for part in parts if part not in Location.SECTOR_SECTION_KEYS]
            if unknown:
                self.add_error(
                    "sections_order",
                    "Unknown section key(s): " + ", ".join(unknown) + ". Use known keys only.",
                )
            else:
                cleaned["sections_order"] = ",".join(parts)
        return cleaned

    def save(self, commit=True):
        sync_auto_redirect_before_save(self)
        obj = super().save(commit=commit)
        if commit:
            apply_auto_redirect_preference(self, obj)
        return obj


ARTICLE_SEO_FIELDS = [
    "seo_title", "seo_description", "focus_keyword", "secondary_keywords", "slug", "seo_h1", "image_alt",
    "og_title", "og_description", "og_image", "canonical_url", "robots_index",
    "short_answer", "content_faqs",
]
ARTICLE_AI_FIELDS = [
    "ai_summary", "short_answer", "key_takeaways", "important_questions", "content_faqs",
    "reviewer_role", "internal_references", "ai_visibility_notes", "ai_content_reviewed",
]


class ArticleForm(StyledMixin, ImageValidationMixin, SlugMixin, forms.ModelForm):
    slug_source = "title"
    image_fields = ("banner_image", "image", "og_image")

    class Meta:
        model = Article
        fields = [
            "title", "slug", "insight_category", "category", "format", "tags", "excerpt", "body",
            "banner_image", "image", "image_alt",
            "og_image", "og_title", "og_description",
            "author", "author_name", "author_role", "author_bio", "reviewer_name", "reviewer_role",
            "featured", "show_on_homepage", "allow_comments",
            "status", "published_at", "scheduled_at", "language", "content_type", "related_project",
            "related_projects", "related_locations", "related_builders", "source_references", "verified_at",
            "cta_kind",
            "ai_summary", "short_answer", "key_takeaways", "important_questions", "content_faqs",
            "internal_references", "ai_visibility_notes", "ai_content_reviewed",
            "seo_title", "seo_description", "focus_keyword", "secondary_keywords", "seo_h1",
            "canonical_url", "robots_index",
        ]
        labels = {
            "ai_summary": "AI Summary",
            "short_answer": "Short Answer",
            "key_takeaways": "Key Takeaways",
            "important_questions": "Important Questions",
            "content_faqs": "FAQs",
            "reviewer_name": "Expert Reviewer",
            "reviewer_role": "Reviewer role",
            "internal_references": "Internal Content References",
            "ai_visibility_notes": "AI Visibility Tracking",
            "ai_content_reviewed": "Human reviewed AI answers (required before public)",
            "focus_keyword": "Focus Keyword",
            "secondary_keywords": "Secondary Keywords",
            "seo_h1": "H1 Heading",
            "banner_image": "Banner image (WebP)",
            "image": "Article image",
            "og_title": "Open Graph Title",
            "og_description": "Open Graph Description",
            "og_image": "OG Image",
        }
        widgets = {
            "format": forms.HiddenInput(),
            "body": forms.Textarea(attrs={"rows": 18, "placeholder": "Write the article..."}),
            "excerpt": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Short summary for cards and search (max 100 words).",
                "data-word-max": "100",
            }),
            "published_at": forms.DateInput(attrs={"type": "date"}),
            "verified_at": forms.DateInput(attrs={"type": "date"}),
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_LOCAL),
            "seo_title": forms.TextInput(attrs={"placeholder": "Meta title", "maxlength": 170, "data-count": "60"}),
            "seo_description": forms.Textarea(attrs={"rows": 3, "maxlength": 300, "data-count": "160"}),
            "focus_keyword": forms.TextInput(attrs={"placeholder": "e.g. Noida Sector 150 flats"}),
            "secondary_keywords": forms.Textarea(attrs={"rows": 3, "placeholder": "One keyword per line"}),
            "seo_h1": forms.TextInput(attrs={"placeholder": "Leave blank to use the article title"}),
            "og_title": forms.TextInput(attrs={"placeholder": "Blank = SEO title", "maxlength": 170, "data-count": "60"}),
            "og_description": forms.Textarea(attrs={"rows": 3, "placeholder": "Blank = meta description", "maxlength": 300, "data-count": "160"}),
            "source_references": forms.Textarea(attrs={"rows": 3, "placeholder": "https://example.com/source"}),
            "author_bio": forms.Textarea(attrs={"rows": 2}),
            "title": forms.TextInput(attrs={"placeholder": "Enter article title"}),
            "slug": forms.TextInput(attrs={"placeholder": "article-slug"}),
            "tags": forms.TextInput(attrs={"placeholder": "noida, expressway, investment"}),
            "canonical_url": forms.URLInput(attrs={"placeholder": "https://"}),
            "author_name": forms.TextInput(attrs={"placeholder": "Author name"}),
            "related_projects": forms.SelectMultiple(attrs={"size": 6}),
            "related_locations": forms.SelectMultiple(attrs={"size": 5}),
            "related_builders": forms.SelectMultiple(attrs={"size": 5}),
            "ai_summary": forms.Textarea(attrs={"rows": 4, "placeholder": "Auto draft — edit then mark reviewed"}),
            "short_answer": forms.TextInput(attrs={"placeholder": "Manual short answer for AI / snippets"}),
            "key_takeaways": forms.Textarea(attrs={"rows": 4, "placeholder": "One takeaway per line"}),
            "important_questions": forms.Textarea(attrs={"rows": 4, "placeholder": "One question per line"}),
            "content_faqs": forms.Textarea(attrs={"rows": 5, "placeholder": "Q: ...\nA: ..."}),
            "internal_references": forms.Textarea(attrs={"rows": 3, "placeholder": "Title — /insights/..."}),
            "ai_visibility_notes": forms.Textarea(attrs={"rows": 3, "placeholder": "Paste external tracking notes"}),
            "reviewer_role": forms.TextInput(attrs={"placeholder": "Senior Analyst"}),
        }

    def __init__(self, *args, seo_only=False, user=None, is_story=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.is_story = is_story
        if "slug" in self.fields:
            self.fields["slug"].required = False
            attach_auto_redirect_field(self)
        if "excerpt" in self.fields:
            self.fields["excerpt"].required = False
            self.fields["excerpt"].help_text = "Shown on cards and search snippets. Maximum 100 words."
        if "body" in self.fields and is_story:
            self.fields["body"].required = False
            self.fields["body"].widget = forms.HiddenInput()
        if "format" in self.fields:
            self.fields["format"].initial = Article.STORY if is_story else (self.instance.format or Article.ARTICLE)
        if "insight_category" in self.fields:
            InsightCategory.ensure_defaults()
            if is_story:
                self.fields["insight_category"].queryset = InsightCategory.objects.filter(
                    is_enabled=True, kind=InsightCategory.KIND_STORY
                ).order_by("display_order", "name")
                self.fields["insight_category"].required = False
                self.fields["insight_category"].label = "Story category"
                self.fields["insight_category"].help_text = (
                    "Optional. Stories usually live under Web Stories."
                )
            else:
                self.fields["insight_category"].queryset = (
                    InsightCategory.objects.filter(is_enabled=True)
                    .exclude(kind__in=[InsightCategory.KIND_STORY, InsightCategory.KIND_ALL])
                    .order_by("display_order", "name")
                )
                # Required in clean() after legacy `category` label resolution.
                self.fields["insight_category"].required = False
                self.fields["insight_category"].label = "Category"
                self.fields["insight_category"].help_text = (
                    "Required. Chooses where this blog appears in Insights "
                    "(Market Insights, Sector Guides, Project Reviews, and so on)."
                )
            self.fields["insight_category"].empty_label = "Select category"
            if not is_story:
                self.fields["insight_category"].widget.attrs["required"] = "required"
            else:
                self.fields["insight_category"].widget.attrs.pop("required", None)
        if "category" in self.fields:
            if is_story:
                # Stories still use the legacy label field in the sidebar.
                self.fields["category"].required = False
                self.fields["category"].help_text = "Synced from Category when set."
                story_cats = [
                    ("Web Stories", "Web Stories"),
                    ("Project Highlights", "Project Highlights"),
                    ("Location Guide", "Location Guide"),
                    ("Investment Tips", "Investment Tips"),
                    ("Market Updates", "Market Updates"),
                    ("Lifestyle", "Lifestyle"),
                ]
                self.fields["category"].choices = story_cats
                if not self.instance.pk:
                    self.fields["category"].initial = "Web Stories"
            else:
                # Blogs: category label is always copied from insight_category — never validate
                # against the old fixed choice list (names like “Investment” must be allowed).
                self.fields.pop("category", None)
        if "content_type" in self.fields and not is_story:
            # Redundant with Category — remove the “Not set” Content type control from blogs.
            self.fields.pop("content_type", None)
        if "show_on_homepage" in self.fields:
            self.fields["show_on_homepage"].label = "Homepage placement"
            self.fields["show_on_homepage"].help_text = (
                "Homepage insight cards are edited under Website Pages → Home. "
                "Tick this to mark the piece for homepage highlights."
            )
        if "featured" in self.fields:
            self.fields["featured"].label = "Featured on Insights listing"
        if "status" in self.fields and not self.instance.pk:
            self.fields["status"].initial = Article.DRAFT
        if "related_project" in self.fields:
            self.fields["related_project"].queryset = Project.objects.public()
            self.fields["related_project"].required = False
            self.fields["related_project"].label = "Primary related project"
            self.fields["related_project"].empty_label = "None"
        for name, qs, label in (
            ("related_projects", Project.objects.public(), "Related projects"),
            ("related_locations", Location.objects.all(), "Related locations"),
            ("related_builders", Builder.objects.public(), "Related builders"),
        ):
            if name in self.fields:
                self.fields[name].queryset = qs
                self.fields[name].required = False
                self.fields[name].label = label
        if "author" in self.fields:
            self.fields["author"].queryset = User.objects.filter(is_staff=True, is_active=True).order_by("first_name", "username")
            self.fields["author"].required = False
            self.fields["author"].label = "Author account"
        if "scheduled_at" in self.fields:
            self.fields["scheduled_at"].input_formats = [DATETIME_LOCAL, "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"]
            self.fields["scheduled_at"].required = False
            self.fields["scheduled_at"].widget.format = DATETIME_LOCAL
        for optional in (
            "language", "content_type", "cta_kind", "author", "author_bio", "reviewer_name", "reviewer_role",
            "image_alt", "source_references", "verified_at", "published_at", "tags", "og_image",
            "og_title", "og_description", "focus_keyword", "secondary_keywords", "seo_h1",
            "seo_title", "seo_description", "canonical_url",
            *ARTICLE_AI_FIELDS,
        ):
            if optional in self.fields:
                self.fields[optional].required = False
        labels = {
            "seo_title": "SEO Title",
            "seo_description": "Meta Description",
            "canonical_url": "Canonical URL",
            "author_name": "Author name",
            "featured": "Featured Article",
            "published_at": "Publish Date",
            "allow_comments": "Allow Comments",
            "robots_index": "Allow search indexing",
            "image_alt": "Image Alt Text",
            "slug": "SEO Slug",
            "cta_kind": "Article CTA",
            "content_type": "Content type",
            "source_references": "Content Sources",
            "verified_at": "Information verified date",
            "scheduled_at": "Schedule for",
            "reviewer_name": "Expert Reviewer",
        }
        for name, label in labels.items():
            if name in self.fields:
                self.fields[name].label = label
        if "canonical_url" in self.fields:
            self.fields["canonical_url"].help_text = "Automatic from the public URL. Fill only to override (HTTPS)."
        if "seo_title" in self.fields:
            self.fields["seo_title"].help_text = "Recommended: around 50–60 characters."
            self.fields["seo_title"].widget.attrs["data-count-label"] = "Recommended: around 50–60 characters"
        if "seo_description" in self.fields:
            self.fields["seo_description"].help_text = "Suggested: 150–160 characters."
            self.fields["seo_description"].widget.attrs["data-count-label"] = "Suggested editorial target: 150–160 characters"
        if "secondary_keywords" in self.fields:
            self.fields["secondary_keywords"].help_text = "One keyword per line."
        if "seo_h1" in self.fields:
            self.fields["seo_h1"].help_text = "Manual override. Blank uses the article title. H2/H3 come from the body."
        if "image_alt" in self.fields:
            self.fields["image_alt"].help_text = "Manual. Describes the featured image."
        if "og_title" in self.fields:
            self.fields["og_title"].help_text = "Blank falls back to SEO title, then article title."
        if "og_description" in self.fields:
            self.fields["og_description"].help_text = "Blank falls back to meta description / excerpt."
        if "banner_image" in self.fields:
            self.fields["banner_image"].required = False
            self.fields["banner_image"].help_text = (
                "Goes on the article page top banner only. WebP only. Recommended 1600 × 900. Max 5 MB."
            )
        if "image" in self.fields:
            self.fields["image"].required = False
            self.fields["image"].help_text = (
                "Goes on Insights listing cards and above the article body. JPG, PNG or WebP. "
                "Recommended 1200 × 630. Max 5 MB."
            )
        if "og_image" in self.fields:
            self.fields["og_image"].help_text = (
                "Social share preview. Blank → Article image. JPG, PNG or WebP up to 5 MB."
            )
        if "robots_index" in self.fields:
            self.fields["robots_index"].help_text = "Automatic when published. Untick only to noindex."
        if "slug" in self.fields:
            self.fields["slug"].help_text = (
                "Matches the title automatically (full slug, up to 180 chars). Changing it needs auto-redirect ON."
            )
            self.fields["slug"].widget.attrs["maxlength"] = "180"
        if "ai_content_reviewed" in self.fields:
            self.fields["ai_content_reviewed"].help_text = (
                "Required before publish when AI drafts exist. Unticked = AI summary/takeaways stay hidden; manual short answer & FAQs still show."
            )
        if "ai_summary" in self.fields:
            self.fields["ai_summary"].help_text = "Auto draft. Regenerate from the AI Content panel, then review."
        if "short_answer" in self.fields:
            self.fields["short_answer"].help_text = "Manual. Shows on the article when filled."
        if "content_faqs" in self.fields:
            self.fields["content_faqs"].help_text = "Manual FAQs (Q: / A: lines). Shows when filled."
        if seo_only:
            keep = set(ARTICLE_SEO_FIELDS) | {"auto_redirect_on_slug_change"}
            for name in list(self.fields):
                if name not in keep:
                    del self.fields[name]
            if "slug" in self.fields:
                attach_auto_redirect_field(self)
        self.style()
        # Accept attrs after style() — StyledMixin rebuilds PhotoInput widgets.
        if "banner_image" in self.fields:
            self.fields["banner_image"].widget.attrs["accept"] = "image/webp,.webp"
        if "image" in self.fields:
            self.fields["image"].widget.attrs["accept"] = "image/jpeg,image/png,image/webp"
        if "og_image" in self.fields:
            self.fields["og_image"].widget.attrs["accept"] = "image/jpeg,image/png,image/webp"

    def clean_slug(self):
        from realty.editorial import ARTICLE_SLUG_MAX

        if "slug" not in self.fields:
            return self.instance.slug
        raw = (self.cleaned_data.get("slug") or "").strip()
        source = (self.cleaned_data.get("title") or self.data.get("title") or "")
        if not raw:
            return unique_slug(Article, source, self.instance.pk)
        slug = slugify(raw)[:ARTICLE_SLUG_MAX]
        if not slug:
            raise forms.ValidationError("Enter a URL slug.")
        clash = Article.objects.filter(slug=slug)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError("Another record already uses this slug.")
        return slug

    def clean_excerpt(self):
        text = (self.cleaned_data.get("excerpt") or "").strip()
        if not text:
            return ""
        words = [part for part in text.split() if part]
        if len(words) > 100:
            raise forms.ValidationError("Excerpt must be 100 words or fewer.")
        return " ".join(words)

    def clean_banner_image(self):
        upload = self.cleaned_data.get("banner_image")
        if upload and hasattr(upload, "content_type"):
            validate_webp(upload)
        return upload

    def clean_og_image(self):
        return self._clean_image("og_image")

    def clean_canonical_url(self):
        url = (self.cleaned_data.get("canonical_url") or "").strip()
        if not url:
            return ""
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise forms.ValidationError("Canonical URL must be an https:// address.")
        return url

    def clean_source_references(self):
        raw = self.cleaned_data.get("source_references") or ""
        lines = []
        for line in raw.splitlines():
            item = line.strip()
            if not item:
                continue
            parsed = urlparse(item)
            if parsed.scheme in ("http", "https") and parsed.netloc:
                lines.append(item)
            elif not parsed.scheme:
                lines.append(item[:240])
            else:
                raise forms.ValidationError("Source references must be https links or plain citations, one per line.")
        return "\n".join(lines)

    def clean_status(self):
        status = self.cleaned_data.get("status")
        publisher = self.user and (self.user.is_superuser or self.user.has_perm("realty.publish_article"))
        if status in {Article.PUBLISHED, Article.SCHEDULED} and not publisher:
            raise forms.ValidationError("Save as draft or submit for review. A publisher has to make this live.")
        return status

    def _has_ai_assist_content(self, data):
        # Auto-drafted fields require human review; purely manual short_answer/FAQs do not.
        return any(
            (data.get(name) or getattr(self.instance, name, "") or "").strip()
            for name in ("ai_summary", "key_takeaways", "important_questions")
        )

    def clean(self):
        data = super().clean()
        title = (data.get("title") or "").strip()
        body = (data.get("body") or "").strip()
        excerpt = (data.get("excerpt") or "").strip()
        if not excerpt:
            excerpt = strip_tags(body or title).replace("\n", " ").strip()[:280]
            data["excerpt"] = excerpt
        if not body:
            data["body"] = f"<p>{excerpt or title}</p>"
        if "format" in self.fields and self.is_story:
            data["format"] = Article.STORY
        if data.get("status") == Article.SCHEDULED and not data.get("scheduled_at"):
            self.add_error("scheduled_at", "Choose a date and time to schedule publication.")
        publishing = data.get("status") in {Article.PUBLISHED, Article.SCHEDULED}
        if publishing and self._has_ai_assist_content(data) and not data.get("ai_content_reviewed"):
            self.add_error(
                "ai_content_reviewed",
                "AI-assisted answers need human review before publish. Tick the review box after editing them.",
            )
        if not self.is_story and "insight_category" in self.fields and not data.get("insight_category"):
            from realty.models import InsightCategory

            legacy = (self.data.get("category") or "").strip()
            resolved = InsightCategory.resolve_from_label(legacy) if legacy else None
            if resolved is None and self.instance and self.instance.insight_category_id:
                resolved = self.instance.insight_category
            if resolved is not None:
                data["insight_category"] = resolved
            else:
                self.add_error(
                    "insight_category",
                    "Choose a category so this blog shows in the right Insights list.",
                )
        return data

    def save(self, commit=True):
        sync_auto_redirect_before_save(self)
        article = super().save(commit=False)
        if article.insight_category_id:
            # Keep legacy category text in sync for filters that still read article.category.
            cat = article.insight_category
            if cat is not None:
                article.category = cat.name
        if article.status == Article.PUBLISHED:
            article.published = True
        else:
            article.published = False
        if article.ai_content_reviewed and self.user and not article.ai_content_reviewed_by_id:
            article.ai_content_reviewed_by = self.user
        if commit:
            article.save()
            self.save_m2m()
            apply_auto_redirect_preference(self, article)
        return article


class StorySlideForm(StyledMixin, ImageValidationMixin, forms.ModelForm):
    class Meta:
        model = StorySlide
        fields = ["heading", "text", "image", "video", "display_order"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()


StorySlideFormSet = forms.inlineformset_factory(
    Article, StorySlide, form=StorySlideForm, extra=2, can_delete=True, max_num=20,
)


class TestimonialForm(StyledMixin, ImageValidationMixin, forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ["name", "role", "quote", "rating", "project", "photo", "is_approved"]
        widgets = {"quote": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, can_approve=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].required = False
        self.fields["rating"].widget = forms.Select(choices=[(i, f"{i} / 5") for i in range(5, 0, -1)])
        if not can_approve:
            del self.fields["is_approved"]
        self.style()


class ProjectSiteForm(StyledMixin, ImageValidationMixin, forms.ModelForm):
    image_fields = ("master_plan",)

    class Meta:
        model = Project
        fields = ["land_area", "open_space_note", "clubhouse_note", "master_plan", "master_plan_alt"]
        labels = {"master_plan": "Master plan image"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "master_plan" in self.fields:
            self.fields["master_plan"].help_text = "Upload the site / master plan image."
        self.style()

    def clean_master_plan(self):
        return self._clean_image("master_plan")


class TowerForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Tower
        fields = ["name", "configurations", "total_units", "status", "is_published"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].required = False
        self.style()


class UnitForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = InventoryUnit
        fields = ["tower", "unit_number", "floor", "configuration", "super_area_sqft", "price", "status", "is_public"]

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        if project is not None:
            self.fields["tower"].queryset = project.towers.all()
        self.fields["tower"].required = False
        self.style()


class ConstructionUpdateForm(StyledMixin, ImageValidationMixin, forms.ModelForm):
    happened_on = forms.DateField(label="Date", widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = ConstructionUpdate
        fields = ["happened_on", "title", "body", "image", "is_published"]
        widgets = {"body": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "image" in self.fields:
            self.fields["image"].help_text = "Upload a construction progress photo."
        self.style()


class SiteSettingForm(LimitFieldsMixin, FieldGroupsMixin, StyledMixin, ImageValidationMixin, forms.ModelForm):
    image_fields = ("hero_image",)
    field_group_defs = (
        (
            "1. Homepage hero — top of /",
            "Big photo and headline visitors see first. Use Upload photo.",
            ["hero_image", "hero_eyebrow", "hero_title", "hero_subtitle"],
        ),
        (
            "2. Homepage search bar",
            "Tabs, field labels, dropdown options and popular chips under the hero. One option per line as value|Label.",
            [
                "search_tabs",
                "search_location_label", "search_location_placeholder",
                "search_bhk_label", "search_bhk_options",
                "search_budget_label", "search_budget_options",
                "search_type_label", "search_type_options",
                "search_possession_label", "search_possession_options",
                "search_button_label",
                "search_popular_label", "search_popular_links",
            ],
        ),
        (
            "3. Header and footer brand",
            "Logo line and footer intro on every public page.",
            ["company_name", "tagline", "footer_blurb"],
        ),
        (
            "4. Homepage numbers — #credibility",
            "Empty values show a dash. Do not invent figures. Labels sit under each number.",
            [
                "years_experience", "metric_label_years",
                "families_guided", "metric_label_families",
                "projects_covered", "metric_label_projects",
                "sectors_covered", "metric_label_sectors",
                "metrics_disclaimer",
            ],
        ),
        (
            "5. Browser tab / Google snippet",
            "Title and description for the homepage tab.",
            ["seo_title", "seo_description", "robots_extra"],
        ),
        (
            "6. AI crawler rules & llms.txt",
            "Global AI bot rules (robots.txt) and optional llms.txt notes. Catalog lines generate automatically.",
            ["ai_crawler_rules", "llms_extra"],
        ),
        (
            "7. Map embed and social icons",
            "Map on Home #tools. Icons in the footer. Empty URL hides the icon.",
            ["maps_embed_url", "instagram_url", "youtube_url", "facebook_url", "linkedin_url", "x_url"],
        ),
    )

    class Meta:
        model = SiteSetting
        fields = [
            "hero_image", "hero_eyebrow", "hero_title", "hero_subtitle",
            "search_tabs",
            "search_location_label", "search_location_placeholder",
            "search_bhk_label", "search_bhk_options",
            "search_budget_label", "search_budget_options",
            "search_type_label", "search_type_options",
            "search_possession_label", "search_possession_options",
            "search_button_label", "search_popular_label", "search_popular_links",
            "company_name", "tagline", "footer_blurb",
            "years_experience", "families_guided", "projects_covered", "sectors_covered",
            "metric_label_years", "metric_label_families", "metric_label_projects", "metric_label_sectors",
            "metrics_disclaimer",
            "seo_title", "seo_description", "robots_extra", "ai_crawler_rules", "llms_extra", "maps_embed_url",
            "instagram_url", "youtube_url", "facebook_url", "linkedin_url", "x_url",
        ]
        labels = {
            "hero_image": "Hero photo",
            "hero_eyebrow": "Small line above the headline",
            "hero_title": "Main headline",
            "hero_subtitle": "Intro paragraph under the headline",
            "search_tabs": "Search tabs",
            "search_location_label": "Location field label",
            "search_location_placeholder": "Location placeholder",
            "search_bhk_label": "BHK field label",
            "search_bhk_options": "BHK dropdown options",
            "search_budget_label": "Budget field label",
            "search_budget_options": "Budget dropdown options",
            "search_type_label": "Type field label",
            "search_type_options": "Type dropdown options",
            "search_possession_label": "Possession field label",
            "search_possession_options": "Possession dropdown options",
            "search_button_label": "Search button text",
            "search_popular_label": "Popular searches label",
            "search_popular_links": "Popular search chips",
            "company_name": "Company name",
            "tagline": "Tagline under the logo",
            "footer_blurb": "Footer intro paragraph",
            "years_experience": "Years figure",
            "families_guided": "Families figure",
            "projects_covered": "Projects figure",
            "sectors_covered": "Sectors figure",
            "metric_label_years": "Label under years",
            "metric_label_families": "Label under families",
            "metric_label_projects": "Label under projects",
            "metric_label_sectors": "Label under sectors",
            "metrics_disclaimer": "Line under the numbers",
            "seo_title": "Homepage SEO title",
            "seo_description": "Homepage SEO description",
            "robots_extra": "Extra robots.txt rules",
            "ai_crawler_rules": "AI crawler rules",
            "llms_extra": "Extra llms.txt notes",
            "maps_embed_url": "Google Maps embed URL",
        }
        widgets = {
            "hero_subtitle": forms.Textarea(attrs={"rows": 3}),
            "footer_blurb": forms.Textarea(attrs={"rows": 2}),
            "search_tabs": forms.Textarea(attrs={"rows": 3}),
            "search_bhk_options": forms.Textarea(attrs={"rows": 6}),
            "search_budget_options": forms.Textarea(attrs={"rows": 6}),
            "search_type_options": forms.Textarea(attrs={"rows": 7}),
            "search_possession_options": forms.Textarea(attrs={"rows": 4}),
            "search_popular_links": forms.Textarea(attrs={"rows": 4}),
            "seo_description": forms.Textarea(attrs={"rows": 2}),
            "metrics_disclaimer": forms.Textarea(attrs={"rows": 2}),
            "robots_extra": forms.Textarea(attrs={"rows": 3, "placeholder": "Crawl-delay: 10"}),
            "ai_crawler_rules": forms.Textarea(attrs={"rows": 8}),
            "llms_extra": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, only_fields=None, **kwargs):
        super().__init__(*args, only_fields=only_fields, **kwargs)
        for field in self.fields.values():
            field.required = False
        if "company_name" in self.fields:
            self.fields["company_name"].required = True
        if "tagline" in self.fields:
            self.fields["tagline"].required = True
        if "hero_image" in self.fields:
            self.fields["hero_image"].help_text = "Click Upload/Replace photo, then Save. Leave empty to keep the current photo."
        if "maps_embed_url" in self.fields:
            self.fields["maps_embed_url"].help_text = "Paste a Google Maps embed URL. Leave blank to hide the map panel."
        if "metrics_disclaimer" in self.fields:
            self.fields["metrics_disclaimer"].help_text = "Shown under published numbers. Do not invent figures."
        if "robots_extra" in self.fields:
            self.fields["robots_extra"].help_text = "Optional extra robots.txt lines. Core Allow/Disallow stay automatic."
        self.style()

    def clean_hero_image(self):
        return self._clean_image("hero_image")


class ListingPageChromeForm(LimitFieldsMixin, FieldGroupsMixin, StyledMixin, forms.ModelForm):
    field_group_defs = (
        (
            "Search bar labels",
            "This page only. Facet option values stay catalog-driven.",
            [
                "search_location_label", "search_location_placeholder",
                "search_bhk_label", "search_bhk_any",
                "search_min_price_label", "search_min_price_any",
                "search_max_price_label", "search_max_price_any",
                "search_type_label", "search_type_any",
                "search_possession_label", "search_possession_any",
                "search_button_label",
            ],
        ),
        (
            "Filter drawer",
            "Groups: one per line as key|Label|1or0 (1=show). Order = display order.",
            ["filters_title", "filters_clear_label", "filters_apply_label", "filter_groups", "sort_label"],
        ),
        (
            "Empty results",
            "Shown when no catalog projects match the active filters on this page.",
            ["empty_title", "empty_body", "empty_clear_label", "empty_cta_label"],
        ),
    )

    class Meta:
        model = ListingPageChrome
        fields = [
            "search_location_label", "search_location_placeholder",
            "search_bhk_label", "search_bhk_any",
            "search_min_price_label", "search_min_price_any",
            "search_max_price_label", "search_max_price_any",
            "search_type_label", "search_type_any",
            "search_possession_label", "search_possession_any",
            "search_button_label",
            "filters_title", "filters_clear_label", "filters_apply_label",
            "filter_groups", "sort_label",
            "empty_title", "empty_body", "empty_clear_label", "empty_cta_label",
        ]
        labels = {
            "search_location_label": "Location label",
            "search_location_placeholder": "Location placeholder",
            "search_bhk_label": "BHK label",
            "search_bhk_any": "BHK “Any” option",
            "search_min_price_label": "Min price label",
            "search_min_price_any": "Min “No min” option",
            "search_max_price_label": "Max price label",
            "search_max_price_any": "Max “No max” option",
            "search_type_label": "Type label",
            "search_type_any": "Type “All” option",
            "search_possession_label": "Possession label",
            "search_possession_any": "Possession “Any” option",
            "search_button_label": "Search button",
            "filters_title": "Filters drawer title",
            "filters_clear_label": "Clear filters label",
            "filters_apply_label": "Apply filters label",
            "filter_groups": "Filter groups (order / labels / show)",
            "sort_label": "Sort by label",
            "empty_title": "Empty state title",
            "empty_body": "Empty state text",
            "empty_clear_label": "Empty clear button",
            "empty_cta_label": "Empty enquire button",
        }
        widgets = {
            "filter_groups": forms.Textarea(attrs={"rows": 12}),
            "empty_body": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, only_fields=None, **kwargs):
        super().__init__(*args, only_fields=only_fields, **kwargs)
        for field in self.fields.values():
            field.required = False
        self.style()


class GlobalSEOSettingsForm(FieldGroupsMixin, StyledMixin, ImageValidationMixin, forms.ModelForm):
    image_fields = ("logo", "favicon", "default_og_image", "hero_image")
    field_group_defs = (
        (
            "Website Information",
            "Primary site identity used across titles, schema and social fallbacks.",
            [
                "website_name", "website_url", "website_language", "website_description",
                "business_name", "business_type", "email", "phone",
            ],
        ),
        (
            "Brand images (upload)",
            "Upload logo, favicon, default social share image and homepage hero. JPG, PNG or WebP up to 5 MB.",
            ["logo", "favicon", "default_og_image", "hero_image"],
        ),
        (
            "Social Profiles",
            "SameAs links for Organization schema and footer icons.",
            ["facebook_url", "instagram_url", "linkedin_url", "youtube_url", "x_url", "pinterest_url"],
        ),
        (
            "Technical Settings",
            "Defaults for canonicals, robots, sitemap and crawlers.",
            [
                "default_canonical_base", "default_robots", "default_meta_description_template",
                "sitemap_enabled", "robots_extra", "ai_crawler_rules", "https_enforcement", "trailing_slash",
            ],
        ),
        (
            "Schema Settings",
            "Global Organization / WebSite graph. Page schemas reference these @ids — no duplicates.",
            [
                "organization_schema_enabled", "website_schema_enabled", "global_entity_id", "schema_logo_url",
                "address", "schema_default_language", "llms_extra",
            ],
        ),
    )

    class Meta:
        model = SiteSetting
        fields = [
            "website_name", "website_url", "logo", "favicon", "hero_image", "website_language", "website_description",
            "business_name", "business_type", "email", "phone",
            "facebook_url", "instagram_url", "linkedin_url", "youtube_url", "x_url", "pinterest_url",
            "default_canonical_base", "default_robots", "default_og_image", "default_meta_description_template",
            "sitemap_enabled", "robots_extra", "ai_crawler_rules", "https_enforcement", "trailing_slash",
            "organization_schema_enabled", "website_schema_enabled", "global_entity_id", "schema_logo_url",
            "address", "schema_default_language", "llms_extra",
        ]
        labels = {
            "website_name": "Website Name",
            "website_url": "Website URL",
            "logo": "Website Logo",
            "favicon": "Website Favicon",
            "hero_image": "Homepage hero image",
            "website_language": "Website Language",
            "website_description": "Website Description",
            "business_name": "Business Name",
            "business_type": "Business Type",
            "email": "Contact Email",
            "phone": "Contact Number",
            "facebook_url": "Facebook URL",
            "instagram_url": "Instagram URL",
            "linkedin_url": "LinkedIn URL",
            "youtube_url": "YouTube URL",
            "x_url": "X URL",
            "pinterest_url": "Pinterest URL",
            "default_canonical_base": "Canonical origin (optional)",
            "default_robots": "Default robots meta",
            "default_og_image": "Default OG / social share image",
            "default_meta_description_template": "Default Meta Description Template",
            "sitemap_enabled": "XML sitemap enabled",
            "robots_extra": "Extra robots.txt rules",
            "ai_crawler_rules": "AI Crawler Rules",
            "https_enforcement": "HTTPS Enforcement",
            "trailing_slash": "Trailing Slash Preference",
            "organization_schema_enabled": "Organization schema (automatic)",
            "website_schema_enabled": "Website schema (automatic)",
            "global_entity_id": "Global Entity ID",
            "schema_logo_url": "Schema logo URL override (optional)",
            "address": "Business Address",
            "schema_default_language": "Default Language",
            "llms_extra": "llms.txt extra notes (manual)",
        }
        widgets = {
            "website_description": forms.Textarea(attrs={"rows": 3}),
            "default_meta_description_template": forms.Textarea(attrs={"rows": 2}),
            "robots_extra": forms.Textarea(attrs={"rows": 6, "placeholder": "Disallow: /private/"}),
            "ai_crawler_rules": forms.Textarea(attrs={"rows": 8}),
            "llms_extra": forms.Textarea(attrs={"rows": 3}),
            "global_entity_id": forms.TextInput(attrs={"placeholder": "#organization or full https URL"}),
            "website_url": forms.URLInput(attrs={"placeholder": "https://housethat.in"}),
            "default_canonical_base": forms.URLInput(attrs={"placeholder": "https://housethat.in"}),
            "schema_logo_url": forms.URLInput(attrs={"placeholder": "https://…/logo.png"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = False
        self.fields["organization_schema_enabled"].help_text = "Automatic Organization JSON-LD. Leave ON unless debugging."
        self.fields["website_schema_enabled"].help_text = (
            "Automatic WebSite JSON-LD with SearchAction (sitelinks search box) and SiteNavigationElement sitelink destinations."
        )
        self.fields["default_meta_description_template"].help_text = "Fallback template placeholders: {page}, {business}, {website}."
        self.fields["robots_extra"].help_text = "Optional lines only. Core Allow/Disallow and Sitemap stay automatic."
        self.fields["default_canonical_base"].help_text = "Optional https origin used when Website URL is blank. Page canonicals still auto-generate."
        self.fields["global_entity_id"].help_text = "Stable Organization @id. Blank = {origin}/#organization."
        self.fields["address"].help_text = "Manual business address for Organization schema and contact."
        self.fields["logo"].help_text = "Upload the site logo. Used in header and Organization schema."
        self.fields["favicon"].help_text = "Browser tab icon. Also served at /favicon.ico for Lighthouse Best Practices."
        self.fields["default_og_image"].help_text = "Upload the default share image when a page has no custom OG image."
        self.fields["hero_image"].help_text = "Upload the homepage hero photo."
        self.fields["schema_logo_url"].help_text = "Optional. Leave blank to use the uploaded logo above."
        if "https_enforcement" in self.fields:
            self.fields["https_enforcement"].help_text = (
                "Production only: force HTTPS redirects/HSTS alignment for Lighthouse Best Practices 100%."
            )
        self.style()

    def clean_hero_image(self):
        return self._clean_image("hero_image")

    def clean_website_url(self):
        return self._clean_https_url("website_url")

    def clean_default_canonical_base(self):
        return self._clean_https_url("default_canonical_base")

    def clean_schema_logo_url(self):
        return self._clean_https_url("schema_logo_url")

    def _clean_https_url(self, name):
        url = (self.cleaned_data.get(name) or "").strip()
        if not url:
            return ""
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise forms.ValidationError("Use a full https:// URL.")
        return url

    def clean_logo(self):
        return self._clean_image("logo")

    def clean_favicon(self):
        return self._clean_image("favicon")

    def clean_default_og_image(self):
        return self._clean_image("default_og_image")


class SiteSectionForm(StyledMixin, ImageValidationMixin, forms.ModelForm):
    class Meta:
        model = SiteSection
        fields = ["image", "eyebrow", "title", "body", "link_label", "is_enabled", "display_order"]
        labels = {
            "image": "Photo",
            "eyebrow": "Small label above the heading",
            "title": "Heading",
            "body": "Short text under the heading",
            "link_label": "Button / link label",
            "is_enabled": "Show this block on the website",
            "display_order": "Display order",
        }
        help_texts = {
            "display_order": "Lower numbers appear earlier among homepage project sections.",
            "is_enabled": "Untick to hide the block without deleting its copy.",
            "link_label": "Optional CTA text for this block (leave blank if unused).",
        }
        widgets = {"body": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = False
        key = getattr(self.instance, "key", "") or ""
        guide = SECTION_GUIDE.get(key) or {}
        block_label = (key or "website_block").replace("_", " ").title()
        block_where = guide.get("where") or "Matching public page section"
        self.image_slots = {
            "image": (f"Page · {block_label}", block_where),
        }
        # Project-section manager focuses on enable/order; keep copy fields available.
        if self.instance and self.instance.key in {"home_featured", "home_launches", "home_catalog"}:
            self.fields["display_order"].widget.attrs.update({"min": "0", "step": "1"})
        self.style()

    def placement(self):
        return (SECTION_GUIDE.get(self.instance.key) or {}).get("where", "")

    def public_path(self):
        return (SECTION_GUIDE.get(self.instance.key) or {}).get("url", "/")

    def clean_image(self):
        return self._clean_image("image")


SiteSectionFormSet = forms.modelformset_factory(
    SiteSection,
    form=SiteSectionForm,
    extra=0,
    can_delete=False,
)


class ContactSiteForm(LimitFieldsMixin, FieldGroupsMixin, StyledMixin, forms.ModelForm):
    field_group_defs = (
        (
            "Shown on Contact, header and footer",
            "One save updates the Contact cards and the site-wide phone/email/address.",
            ["phone", "email", "address", "whatsapp_number", "maps_embed_url"],
        ),
    )

    class Meta:
        model = SiteSetting
        fields = ["phone", "email", "address", "whatsapp_number", "maps_embed_url"]
        labels = {
            "phone": "Phone",
            "email": "Email",
            "address": "Office address",
            "whatsapp_number": "WhatsApp number",
            "maps_embed_url": "Google Maps embed URL",
        }

    def __init__(self, *args, only_fields=None, **kwargs):
        super().__init__(*args, only_fields=only_fields, **kwargs)
        for field in self.fields.values():
            field.required = False
        if "whatsapp_number" in self.fields:
            self.fields["whatsapp_number"].help_text = (
                "Digits only with country code, e.g. 9198XXXXXXXX. Leave blank to hide WhatsApp buttons."
            )
        if "maps_embed_url" in self.fields:
            self.fields["maps_embed_url"].help_text = (
                "Contact page map. Latitude/longitude below are used if this is empty."
            )
        self.style()

    def clean_whatsapp_number(self):
        value = (self.cleaned_data.get("whatsapp_number") or "").strip()
        return "".join(ch for ch in value if ch.isdigit())


class ContactPageForm(LimitFieldsMixin, FieldGroupsMixin, StyledMixin, ImageValidationMixin, forms.ModelForm):
    image_fields = ("contact_hero_image",)
    field_group_defs = (
        (
            "Contact page banner — /contact-us/",
            "Top photo and heading on the Contact page only.",
            ["contact_hero_image", "contact_hero_title", "contact_hero_subtitle"],
        ),
        (
            "Office hours and pin",
            "Hours under Email. Pin used if Maps URL is empty.",
            ["office_hours", "latitude", "longitude"],
        ),
        (
            "Contact page Google snippet",
            "Browser tab title for /contact-us/.",
            ["contact_seo_title", "contact_seo_description"],
        ),
    )

    class Meta:
        model = CompanyPage
        fields = [
            "contact_hero_image", "contact_hero_title", "contact_hero_subtitle",
            "office_hours", "latitude", "longitude",
            "contact_seo_title", "contact_seo_description",
        ]
        labels = {
            "contact_hero_image": "Contact banner photo",
            "contact_hero_title": "Contact headline",
            "contact_hero_subtitle": "Contact intro",
            "office_hours": "Office hours",
            "latitude": "Map latitude",
            "longitude": "Map longitude",
            "contact_seo_title": "Contact SEO title",
            "contact_seo_description": "Contact SEO description",
        }
        widgets = {
            "contact_hero_subtitle": forms.Textarea(attrs={"rows": 3}),
            "contact_seo_description": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, only_fields=None, **kwargs):
        super().__init__(*args, only_fields=only_fields, **kwargs)
        for field in self.fields.values():
            field.required = False
        self.style()

    def clean_contact_hero_image(self):
        if "contact_hero_image" not in self.fields:
            return self.cleaned_data.get("contact_hero_image")
        return self._clean_image("contact_hero_image")


class CompanyPageForm(LimitFieldsMixin, FieldGroupsMixin, StyledMixin, ImageValidationMixin, forms.ModelForm):
    image_fields = (
        "about_hero_image", "who_image",
        "feature_1_image", "feature_2_image", "feature_3_image", "feature_4_image",
    )
    field_group_defs = (
        (
            "About banner — /about-us/ top",
            "Photo, headline and intro on the About page.",
            ["about_hero_image", "about_hero_title", "about_hero_subtitle"],
        ),
        (
            "Mission, vision, values, commitment",
            "Four cards near the top of About.",
            ["mission", "vision", "values_text", "commitment"],
        ),
        (
            "Who we are",
            "Photo and story on About. Photo can also show on Home → Why HouseThat if that section has no photo.",
            ["who_heading", "who_video_label", "who_we_are", "who_image", "who_video_url"],
        ),
        (
            "Journey and team headings",
            "Section titles above the timeline and leadership grid.",
            ["journey_heading", "journey_lead", "team_heading", "team_lead"],
        ),
        (
            "Why HouseThat cards — About and homepage #why",
            "Same four cards on About and on the homepage Why section.",
            [
                "feature_1_title", "feature_1_text", "feature_1_image",
                "feature_2_title", "feature_2_text", "feature_2_image",
                "feature_3_title", "feature_3_text", "feature_3_image",
                "feature_4_title", "feature_4_text", "feature_4_image",
            ],
        ),
        (
            "Contact reach / form / FAQ / map chrome",
            "Card titles, form heading, FAQ and map chrome on /contact-us/.",
            [
                "contact_call_title", "contact_email_title", "contact_visit_title",
                "contact_chat_title", "contact_chat_text", "contact_form_title",
                "contact_faq_title", "contact_faq_lead",
                "contact_map_title", "contact_map_link_label",
            ],
        ),
        (
            "About Google snippet",
            "Browser tab for /about-us/.",
            ["about_seo_title", "about_seo_description"],
        ),
        (
            "Terms page — /terms-and-conditions/",
            "Hero + legal copy. Empty fields keep the default notice.",
            [
                "terms_hero_title", "terms_hero_subtitle",
                "terms_body", "terms_effective", "terms_updated", "terms_seo_title", "terms_seo_description",
            ],
        ),
        (
            "Privacy page — /privacy-policy/",
            "Hero + legal copy. Empty fields keep the default notice.",
            [
                "privacy_hero_title", "privacy_hero_subtitle",
                "privacy_body", "privacy_effective", "privacy_updated", "privacy_seo_title", "privacy_seo_description",
            ],
        ),
        (
            "Disclaimer page — /disclaimer/",
            "Hero + legal copy. Empty fields keep the seeded notice.",
            [
                "disclaimer_hero_title", "disclaimer_hero_subtitle",
                "disclaimer_body", "disclaimer_effective", "disclaimer_updated",
                "disclaimer_seo_title", "disclaimer_seo_description",
            ],
        ),
    )

    class Meta:
        model = CompanyPage
        fields = [
            "about_hero_image", "about_hero_title", "about_hero_subtitle",
            "mission", "vision", "values_text", "commitment",
            "who_heading", "who_video_label", "who_we_are", "who_image", "who_video_url",
            "journey_heading", "journey_lead", "team_heading", "team_lead",
            "feature_1_title", "feature_1_text", "feature_1_image",
            "feature_2_title", "feature_2_text", "feature_2_image",
            "feature_3_title", "feature_3_text", "feature_3_image",
            "feature_4_title", "feature_4_text", "feature_4_image",
            "contact_call_title", "contact_email_title", "contact_visit_title",
            "contact_chat_title", "contact_chat_text", "contact_form_title",
            "contact_faq_title", "contact_faq_lead",
            "contact_map_title", "contact_map_link_label",
            "about_seo_title", "about_seo_description",
            "terms_hero_title", "terms_hero_subtitle",
            "terms_body", "terms_effective", "terms_updated", "terms_seo_title", "terms_seo_description",
            "privacy_hero_title", "privacy_hero_subtitle",
            "privacy_body", "privacy_effective", "privacy_updated", "privacy_seo_title", "privacy_seo_description",
            "disclaimer_hero_title", "disclaimer_hero_subtitle",
            "disclaimer_body", "disclaimer_effective", "disclaimer_updated",
            "disclaimer_seo_title", "disclaimer_seo_description",
        ]
        labels = {
            "about_hero_image": "About banner image",
            "about_hero_title": "About headline",
            "about_hero_subtitle": "About intro",
            "mission": "Our Mission",
            "vision": "Our Vision",
            "values_text": "Our Values",
            "commitment": "Our Commitment",
            "who_heading": "Who we are heading",
            "who_video_label": "Watch story button label",
            "who_we_are": "Who we are",
            "who_image": "Who we are photo (also used on Home → Why HouseThat)",
            "who_video_url": "Watch our story video URL",
            "journey_heading": "Journey section heading",
            "journey_lead": "Journey section intro",
            "team_heading": "Team section heading",
            "team_lead": "Team section intro",
            "feature_1_title": "Why HouseThat 1 — title",
            "feature_1_text": "Why HouseThat 1 — text",
            "feature_1_image": "Why HouseThat 1 — image",
            "feature_2_title": "Why HouseThat 2 — title",
            "feature_2_text": "Why HouseThat 2 — text",
            "feature_2_image": "Why HouseThat 2 — image",
            "feature_3_title": "Why HouseThat 3 — title",
            "feature_3_text": "Why HouseThat 3 — text",
            "feature_3_image": "Why HouseThat 3 — image",
            "feature_4_title": "Why HouseThat 4 — title",
            "feature_4_text": "Why HouseThat 4 — text",
            "feature_4_image": "Why HouseThat 4 — image",
            "contact_call_title": "Contact · Call card title",
            "contact_email_title": "Contact · Email card title",
            "contact_visit_title": "Contact · Visit card title",
            "contact_chat_title": "Contact · Chat card title",
            "contact_chat_text": "Contact · Chat helper text",
            "contact_form_title": "Contact · Form heading",
            "contact_faq_title": "Contact · FAQ heading",
            "contact_faq_lead": "Contact · FAQ intro",
            "contact_map_title": "Contact · Map card title",
            "contact_map_link_label": "Contact · Maps link label",
            "about_seo_title": "About SEO title",
            "about_seo_description": "About SEO description",
            "terms_hero_title": "Terms hero title",
            "terms_hero_subtitle": "Terms hero subtitle",
            "terms_body": "Terms & Conditions",
            "terms_effective": "Terms effective date",
            "terms_updated": "Terms last updated",
            "terms_seo_title": "Terms SEO title",
            "terms_seo_description": "Terms SEO description",
            "privacy_hero_title": "Privacy hero title",
            "privacy_hero_subtitle": "Privacy hero subtitle",
            "privacy_body": "Privacy Policy",
            "privacy_effective": "Privacy effective date",
            "privacy_updated": "Privacy last updated",
            "privacy_seo_title": "Privacy SEO title",
            "privacy_seo_description": "Privacy SEO description",
            "disclaimer_hero_title": "Disclaimer hero title",
            "disclaimer_hero_subtitle": "Disclaimer hero subtitle",
            "disclaimer_body": "Disclaimer",
            "disclaimer_effective": "Disclaimer effective date",
            "disclaimer_updated": "Disclaimer last updated",
            "disclaimer_seo_title": "Disclaimer SEO title",
            "disclaimer_seo_description": "Disclaimer SEO description",
        }
        widgets = {
            "about_hero_subtitle": forms.Textarea(attrs={"rows": 3}),
            "who_we_are": forms.Textarea(attrs={"rows": 5}),
            "terms_body": forms.Textarea(attrs={"rows": 10}),
            "privacy_body": forms.Textarea(attrs={"rows": 10}),
            "disclaimer_body": forms.Textarea(attrs={"rows": 10}),
            "about_seo_description": forms.Textarea(attrs={"rows": 2}),
            "terms_seo_description": forms.Textarea(attrs={"rows": 2}),
            "privacy_seo_description": forms.Textarea(attrs={"rows": 2}),
            "disclaimer_seo_description": forms.Textarea(attrs={"rows": 2}),
            "terms_effective": forms.DateInput(attrs={"type": "date"}),
            "terms_updated": forms.DateInput(attrs={"type": "date"}),
            "privacy_effective": forms.DateInput(attrs={"type": "date"}),
            "privacy_updated": forms.DateInput(attrs={"type": "date"}),
            "disclaimer_effective": forms.DateInput(attrs={"type": "date"}),
            "disclaimer_updated": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, only_fields=None, **kwargs):
        super().__init__(*args, only_fields=only_fields, **kwargs)
        for field in self.fields.values():
            field.required = False
        if "who_image" in self.fields:
            self.fields["who_image"].help_text = "Shown on About and on the homepage Why HouseThat section."
        if "feature_1_title" in self.fields:
            self.fields["feature_1_title"].help_text = "These four cards appear on About and on the public homepage."
        self.style()

    def clean_who_image(self):
        return self._clean_image("who_image")

    def clean_about_hero_image(self):
        return self._clean_image("about_hero_image")

    def clean_feature_1_image(self):
        return self._clean_image("feature_1_image")

    def clean_feature_2_image(self):
        return self._clean_image("feature_2_image")

    def clean_feature_3_image(self):
        return self._clean_image("feature_3_image")

    def clean_feature_4_image(self):
        return self._clean_image("feature_4_image")


class InsightCategoryForm(StyledMixin, ImageValidationMixin, SlugMixin, forms.ModelForm):
    slug_source = "name"
    image_fields = ("hero_image",)
    add_homepage_card = forms.BooleanField(
        required=False,
        initial=True,
        label="Show on homepage Insights section",
        help_text=(
            "Homepage shows every enabled category as a card (4 visible, then scroll). "
            "Turn off to hide only this category from Home while keeping its Insights listing."
        ),
    )

    class Meta:
        model = InsightCategory
        fields = [
            "name", "slug", "kind", "nav_icon", "display_order", "is_enabled", "show_in_nav", "legacy_names",
            "hero_title", "hero_subtitle", "hero_image",
            "empty_title", "empty_body", "cta_label", "cta_url",
            "seo_title", "seo_description",
        ]
        widgets = {
            "legacy_names": forms.Textarea(attrs={"rows": 3, "placeholder": "Market Updates\nMarket Insights"}),
            "hero_subtitle": forms.Textarea(attrs={"rows": 2}),
            "empty_body": forms.Textarea(attrs={"rows": 2}),
            "seo_description": forms.Textarea(attrs={"rows": 2}),
        }
        labels = {
            "name": "Category name",
            "slug": "URL slug",
            "kind": "Content type",
            "nav_icon": "Navigation icon",
            "display_order": "Display order",
            "is_enabled": "Enabled (visible on website)",
            "show_in_nav": "Show in Insights category row",
            "legacy_names": "Also match older Article.category labels",
            "hero_title": "Category page headline",
            "hero_subtitle": "Category page intro",
            "hero_image": "Category banner image",
            "empty_title": "Empty-state title",
            "empty_body": "Empty-state message",
            "cta_label": "Empty-state CTA label",
            "cta_url": "CTA URL override",
            "seo_title": "SEO title",
            "seo_description": "SEO meta description",
        }
        help_texts = {
            "slug": "Used in /insights/category/<slug>/. Leave blank to generate from the name.",
            "kind": "Use Insights articles for normal categories. Web stories go to /web-stories/.",
            "nav_icon": "Circle icon in the Insights category navigation.",
            "display_order": "Lower numbers appear first in the Insights category row.",
            "show_in_nav": "Turn this on to show the category in the Insights icon row (All / Market / …).",
            "legacy_names": "One label per line. Helps older blogs still show in this category. Leave blank for new categories.",
            "cta_url": "Blank = this category’s own listing page.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "slug" in self.fields:
            self.fields["slug"].required = False
        for field in self.fields.values():
            field.required = False
        if "name" in self.fields:
            self.fields["name"].required = True
        if "kind" in self.fields:
            # "All insights" is a system row — do not offer it when creating normal categories.
            is_system_all = bool(self.instance.pk and self.instance.slug == "all")
            if is_system_all:
                self.fields["kind"].choices = InsightCategory.KINDS
            else:
                self.fields["kind"].choices = [
                    choice for choice in InsightCategory.KINDS if choice[0] != InsightCategory.KIND_ALL
                ]
            if not self.instance.pk:
                self.fields["kind"].initial = InsightCategory.KIND_INSIGHT
        if "nav_icon" in self.fields and not self.instance.pk:
            self.fields["nav_icon"].initial = "review"
        if "is_enabled" in self.fields and not self.instance.pk:
            self.fields["is_enabled"].initial = True
        if "show_in_nav" in self.fields and not self.instance.pk:
            self.fields["show_in_nav"].initial = True
        if "legacy_names" in self.fields and not self.instance.pk:
            self.fields["legacy_names"].initial = ""
        if self.instance.pk:
            self.fields["add_homepage_card"].initial = self.instance.home_cards.filter(
                is_enabled=True
            ).exists() or not self.instance.home_cards.exists()
        attach_auto_redirect_field(self)
        self.style()

    def clean_kind(self):
        kind = self.cleaned_data.get("kind") or InsightCategory.KIND_INSIGHT
        if kind == InsightCategory.KIND_ALL and not (self.instance.pk and self.instance.slug == "all"):
            raise forms.ValidationError("Use “Insights articles” for new categories. “All insights” is reserved.")
        return kind

    def clean_hero_image(self):
        return self._clean_image("hero_image")

    def save(self, commit=True):
        sync_auto_redirect_before_save(self)
        obj = super().save(commit=False)
        if obj.kind == InsightCategory.KIND_ALL and obj.slug != "all":
            obj.kind = InsightCategory.KIND_INSIGHT
        if not (obj.hero_title or "").strip():
            obj.hero_title = obj.name
        if not (obj.empty_title or "").strip():
            obj.empty_title = "No published pieces in this category yet"
        if not (obj.empty_body or "").strip():
            obj.empty_body = "Check back soon for new guides and market notes from the HouseThat desk."
        if not (obj.cta_label or "").strip():
            obj.cta_label = "Browse all insights"
        if not (obj.nav_icon or "").strip():
            obj.nav_icon = "review"
        if commit:
            obj.save()
            apply_auto_redirect_preference(self, obj)
            self._sync_homepage_card(obj)
        return obj

    def _sync_homepage_card(self, category):
        from realty.models import HomeInsightCard

        want_on_home = bool(self.cleaned_data.get("add_homepage_card"))
        HomeInsightCard.sync_from_categories()
        existing = list(category.home_cards.order_by("display_order", "pk"))
        if not existing and want_on_home and category.kind != InsightCategory.KIND_ALL:
            card = HomeInsightCard(
                category=category,
                label=category.name,
                title=category.hero_title or category.name,
                description=category.hero_subtitle or f"Published notes and guides in {category.name}.",
                cta_label="Explore →",
                display_order=category.display_order or 100,
            )
            existing = [card]
        for card in existing:
            if not card.label:
                card.label = category.name
            if not card.title:
                card.title = category.hero_title or category.name
            if not card.description:
                card.description = category.hero_subtitle or f"Published notes and guides in {category.name}."
            if not card.cta_label:
                card.cta_label = "Explore →"
            card.category = category
            card.is_enabled = want_on_home and category.is_enabled and category.kind != InsightCategory.KIND_ALL
            if category.display_order and (not card.display_order or card.display_order == 0):
                card.display_order = category.display_order
            if getattr(category.hero_image, "name", "") and not getattr(card.image, "name", ""):
                card.image = category.hero_image
                card.image_alt = card.image_alt or category.name
            card.save()


class HomeInsightCardForm(StyledMixin, ImageValidationMixin, forms.ModelForm):
    image_fields = ("image",)

    class Meta:
        model = HomeInsightCard
        fields = [
            "label", "title", "image", "image_alt", "description", "cta_label",
            "category", "destination_url", "display_order", "is_enabled",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 2}),
        }
        labels = {
            "label": "Category label",
            "title": "Card heading",
            "image": "Cover image",
            "image_alt": "Image alt text",
            "description": "Description",
            "cta_label": "CTA label",
            "category": "Assigned content category",
            "destination_url": "Destination URL override",
            "is_enabled": "Show on homepage",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "category" in self.fields:
            InsightCategory.ensure_defaults()
            self.fields["category"].queryset = InsightCategory.objects.filter(is_enabled=True)
            self.fields["category"].required = False
            self.fields["category"].empty_label = "Select category"
        for field in self.fields.values():
            field.required = False
        self.style()

    def clean_image(self):
        return self._clean_image("image")


HomeInsightCardFormSet = forms.modelformset_factory(
    HomeInsightCard,
    form=HomeInsightCardForm,
    extra=1,
    can_delete=True,
)

MilestoneFormSet = forms.inlineformset_factory(
    CompanyPage,
    CompanyMilestone,
    fields=("year", "title", "body", "display_order", "is_published"),
    extra=1,
    can_delete=True,
)
TeamFormSet = forms.inlineformset_factory(
    CompanyPage,
    TeamMember,
    fields=("name", "role", "photo", "bio", "display_order", "is_published"),
    extra=1,
    can_delete=True,
)
FAQFormSet = forms.inlineformset_factory(
    CompanyPage,
    ContactFAQ,
    fields=("question", "answer", "display_order", "is_published"),
    extra=1,
    can_delete=True,
    max_num=10,
    validate_max=True,
)
ProjectFAQFormSet = forms.inlineformset_factory(
    Project,
    ProjectFAQ,
    fields=("question", "answer", "display_order", "is_published"),
    extra=1,
    can_delete=True,
    max_num=10,
    validate_max=True,
)


class ConnectivityPlaceForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = LocationAmenity
        fields = ("category", "name", "distance_note", "is_published")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style()
        if "name" in self.fields:
            self.fields["name"].required = False
            self.fields["name"].widget.attrs["placeholder"] = "e.g. Sector 148 Metro"
        if "distance_note" in self.fields:
            self.fields["distance_note"].widget.attrs["placeholder"] = "e.g. 1.2 km"
            self.fields["distance_note"].label = "Distance"
        if "is_published" in self.fields:
            self.fields["is_published"].label = "Show on website"

    def has_changed(self):
        # Skip blank extra rows so category defaults do not create empty places.
        if not self.instance.pk:
            name = ""
            if self.is_bound:
                name = (self.data.get(self.add_prefix("name")) or "").strip()
            elif self.initial:
                name = (self.initial.get("name") or "").strip()
            if not name:
                return False
        return super().has_changed()

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("DELETE"):
            return cleaned
        name = (cleaned.get("name") or "").strip()
        cleaned["name"] = name
        if not name and not self.instance.pk:
            return cleaned
        if not name:
            self.add_error("name", "Enter a place name.")
        return cleaned


ConnectivityFormSet = forms.inlineformset_factory(
    Location,
    LocationAmenity,
    form=ConnectivityPlaceForm,
    fields=("category", "name", "distance_note", "is_published"),
    extra=1,
    can_delete=True,
    max_num=20,
    validate_max=True,
)
