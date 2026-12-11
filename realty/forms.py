import re

from django import forms

from .models import Lead, NewsletterSubscriber, Project


PHONE_RE = re.compile(r"(?:\+91)?[6-9]\d{9}")


def normalize_phone(value):
    return re.sub(r"[\s\-()]", "", value or "")


class StyledFormMixin:
    def _apply_widget_attrs(self):
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "form-control")
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("class", "form-control")
                widget.attrs.setdefault("rows", 3)
            else:
                widget.attrs.setdefault("class", "form-control")


class LeadForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Lead
        fields = [
            "name",
            "phone",
            "email",
            "project",
            "message",
            "intent",
            "preferred_visit_date",
            "preferred_visit_time",
            "consent",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Full name", "autocomplete": "name"}),
            "phone": forms.TextInput(
                attrs={
                    "placeholder": "10-digit mobile number",
                    "inputmode": "numeric",
                    "autocomplete": "tel",
                }
            ),
            "email": forms.EmailInput(attrs={"placeholder": "Email (optional)", "autocomplete": "email"}),
            "message": forms.Textarea(attrs={"placeholder": "Location, budget, configuration…", "rows": 3}),
            "intent": forms.HiddenInput(),
            "preferred_visit_date": forms.DateInput(attrs={"type": "date"}),
            "preferred_visit_time": forms.TextInput(attrs={"placeholder": "Preferred time, e.g. 11:00 AM"}),
            "project": forms.Select(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = Project.objects.filter(is_published=True).select_related("location")
        self.fields["project"].required = False
        self.fields["project"].empty_label = "Any project / not sure yet"
        self.fields["email"].required = False
        self.fields["message"].required = False
        self.fields["preferred_visit_date"].required = False
        self.fields["preferred_visit_time"].required = False
        self.fields["intent"].required = False
        self._apply_widget_attrs()

    def clean_phone(self):
        value = normalize_phone(self.cleaned_data["phone"])
        if not PHONE_RE.fullmatch(value):
            raise forms.ValidationError("Enter a valid Indian mobile number.")
        return value

    def clean_consent(self):
        value = self.cleaned_data["consent"]
        if not value:
            raise forms.ValidationError("Consent is required to submit your inquiry.")
        return value

    def clean(self):
        cleaned = super().clean()
        intent = cleaned.get("intent") or "inquiry"
        cleaned["intent"] = intent
        return cleaned


class SiteVisitForm(LeadForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["intent"].initial = "site_visit"
        self.fields["preferred_visit_date"].required = False
        self.fields["preferred_visit_time"].required = False
        self.fields["message"].required = False
        self.fields["message"].widget.attrs["placeholder"] = "Any notes for the site visit"


class NewsletterForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = NewsletterSubscriber
        fields = ["email", "consent"]
        widgets = {
            "email": forms.EmailInput(attrs={"placeholder": "Your email address", "autocomplete": "email"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_attrs()

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean_consent(self):
        value = self.cleaned_data["consent"]
        if not value:
            raise forms.ValidationError("Please confirm you want to receive updates.")
        return value


class ContactForm(StyledFormMixin, forms.Form):
    full_name = forms.CharField(max_length=120, label="Full Name")
    email = forms.EmailField(label="Email Address")
    phone = forms.CharField(max_length=20, label="Phone Number")
    subject = forms.ChoiceField(
        label="Subject",
        choices=[
            ("", "Select a subject"),
            ("site-visit", "Schedule a site visit"),
            ("project", "Project information"),
            ("buying", "Buying guidance"),
            ("listing", "List a property"),
            ("other", "Other enquiry"),
        ],
    )
    message = forms.CharField(widget=forms.Textarea, label="Your Message")
    consent = forms.BooleanField(
        required=True,
        label="I agree to be contacted by HouseThat regarding my enquiry.",
    )
    company_website = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["full_name"].widget.attrs.update({"placeholder": "Enter your name", "autocomplete": "name"})
        self.fields["email"].widget.attrs.update({"placeholder": "Enter your email", "autocomplete": "email"})
        self.fields["phone"].widget.attrs.update(
            {"placeholder": "Enter your phone number", "inputmode": "numeric", "autocomplete": "tel"}
        )
        self.fields["message"].widget.attrs.update({"placeholder": "Type your message here...", "rows": 6})
        self._apply_widget_attrs()

    def clean_phone(self):
        return LeadForm.clean_phone(self)

    def clean_consent(self):
        value = self.cleaned_data["consent"]
        if not value:
            raise forms.ValidationError("Please confirm we may contact you about this enquiry.")
        return value


class PropertySearchForm(forms.Form):
    CATEGORY_CHOICES = [("", "All")] + list(Project.TYPES) + [("new", "New Launch")]
    BHK_CHOICES = [
        ("", "Any BHK"),
        ("1", "1 BHK"),
        ("2", "2 BHK"),
        ("3", "3 BHK"),
        ("4", "4 BHK"),
        ("5", "5+ BHK"),
    ]
    BUDGET_CHOICES = [
        ("", "Any Budget"),
        ("5000000", "Up to ₹50 L"),
        ("7500000", "Up to ₹75 L"),
        ("10000000", "Up to ₹1 Cr"),
        ("20000000", "Up to ₹2 Cr"),
        ("35000000", "Up to ₹3.5 Cr"),
        ("50000000", "Up to ₹5 Cr"),
    ]
    POSSESSION_CHOICES = [("", "Any Possession")] + list(Project.STATUS)
    TYPE_CHOICES = [("", "Any Type")] + list(Project.PROPERTY_TYPES)

    category = forms.ChoiceField(choices=CATEGORY_CHOICES, required=False)
    location = forms.CharField(required=False, max_length=120)
    bhk = forms.ChoiceField(choices=BHK_CHOICES, required=False)
    min_price = forms.IntegerField(required=False, min_value=0)
    max_price = forms.IntegerField(required=False, min_value=0)
    property_type = forms.ChoiceField(choices=TYPE_CHOICES, required=False)
    possession = forms.ChoiceField(choices=POSSESSION_CHOICES, required=False)
    q = forms.CharField(required=False, max_length=160)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["location"].widget.attrs.update(
            {"placeholder": "City, sector or project", "class": "form-control", "autocomplete": "off"}
        )
        self.fields["q"].widget.attrs.update({"placeholder": "Search projects", "class": "form-control"})
        for name in ("category", "bhk", "min_price", "max_price", "property_type", "possession"):
            self.fields[name].widget.attrs.setdefault("class", "form-control")
