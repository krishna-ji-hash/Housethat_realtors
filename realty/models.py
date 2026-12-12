from decimal import Decimal

from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from .uploads import UploadTo

NON_NEGATIVE = [MinValueValidator(Decimal("0"))]


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Location(TimeStamped):
    SCHEMA_TYPES = [
        ("", "Auto"),
        ("LocalBusiness", "LocalBusiness"),
        ("RealEstateAgent", "RealEstateAgent"),
        ("RealEstateOffice", "RealEstateOffice"),
        ("Place", "Place"),
        ("AdministrativeArea", "AdministrativeArea"),
    ]

    name = models.CharField(max_length=120)
    country = models.CharField(max_length=80, blank=True, default="India")
    state = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=100, default="Noida")
    area = models.CharField(
        max_length=120,
        blank=True,
        help_text="Area / locality name if different from the location title.",
    )
    address = models.CharField(max_length=300, blank=True, help_text="Complete street / landmark address.")
    postal_code = models.CharField(max_length=20, blank=True)
    slug = models.SlugField(unique=True)
    image = models.ImageField(upload_to="locations/", blank=True)
    summary = models.CharField(max_length=240, blank=True)
    about = models.TextField(blank=True, help_text="Location description. Leave blank to hide.")
    eyebrow = models.CharField(max_length=80, blank=True, help_text="Optional badge, only if it is an approved label.")
    highlights = models.TextField(blank=True, help_text="Short verified points, one per line.")
    reasons = models.TextField(blank=True, help_text="Reasons to consider this sector, one per line. No return claims.")
    video_url = models.URLField(blank=True, help_text="Optional overview video (YouTube or Vimeo).")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    business_phone = models.CharField(max_length=40, blank=True)
    google_maps_url = models.URLField(blank=True)
    google_business_url = models.URLField(blank=True, help_text="Google Business Profile URL.")
    service_areas = models.ManyToManyField(
        "self",
        blank=True,
        symmetrical=False,
        related_name="served_from",
        help_text="Other locations this page covers.",
    )
    opening_hours = models.CharField(
        max_length=200,
        blank=True,
        help_text='e.g. Mo-Sa 10:00-19:00 or "Mon–Sat 10am–7pm".',
    )
    seo_title = models.CharField(max_length=170, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)
    canonical_url = models.URLField(
        blank=True,
        help_text="Optional absolute canonical. Blank uses the public /locations/<slug>/ URL.",
    )
    schema_auto = models.BooleanField(
        default=True,
        help_text="ON = generate LocalBusiness / subtype schema from location data.",
    )
    schema_type = models.CharField(max_length=40, blank=True, choices=SCHEMA_TYPES, default="")
    display_order = models.PositiveSmallIntegerField(
        default=0,
        help_text="Lower numbers appear earlier on homepage Explore by Location.",
    )
    is_featured = models.BooleanField(
        default=False,
        help_text="Show this location on homepage Explore by Location (up to four).",
    )
    # Sector page CMS (per-location; not global SiteSection keys).
    hero_title = models.CharField(
        max_length=160,
        blank=True,
        help_text="Optional H1 override. Blank uses city + location name.",
    )
    infrastructure = models.TextField(
        blank=True,
        help_text="Infrastructure developments for this sector, one point per line.",
    )
    landmarks = models.TextField(
        blank=True,
        help_text="Nearby landmarks, one per line. Leave blank if unverified.",
    )
    show_overview = models.BooleanField(default=True, help_text="Show About / overview when content exists.")
    show_advantages = models.BooleanField(default=True, help_text="Show Why consider / advantages.")
    show_connectivity = models.BooleanField(default=True, help_text="Show connectivity list.")
    show_infrastructure = models.BooleanField(default=True, help_text="Show infrastructure developments.")
    show_landmarks = models.BooleanField(default=True, help_text="Show landmarks list.")
    show_projects = models.BooleanField(default=True, help_text="Show properties grid.")
    show_gallery = models.BooleanField(default=True, help_text="Show sector image gallery.")
    show_faqs = models.BooleanField(default=True, help_text="Show FAQs.")
    show_prices = models.BooleanField(default=True, help_text="Show sourced price trends.")
    show_nearby = models.BooleanField(default=True, help_text="Show nearby sectors.")
    show_launches = models.BooleanField(default=True, help_text="Show new / under-construction launches.")
    show_map = models.BooleanField(default=True, help_text="Show map and social infrastructure.")
    sections_order = models.CharField(
        max_length=240,
        blank=True,
        default="overview,projects,faqs,prices,connectivity,map,advantages,launches,gallery,infrastructure,landmarks",
        help_text="Comma-separated section keys controlling public page order.",
    )

    SECTOR_SECTION_KEYS = (
        "overview",
        "projects",
        "faqs",
        "prices",
        "connectivity",
        "map",
        "advantages",
        "launches",
        "gallery",
        "infrastructure",
        "landmarks",
    )

    class Meta:
        ordering = ["display_order", "name"]

    def __str__(self):
        return f"{self.name}, {self.city}"

    def get_absolute_url(self):
        return reverse("sector_page", kwargs={"slug": self.slug})

    @property
    def highlight_list(self):
        return [line.strip(" •-\t") for line in self.highlights.splitlines() if line.strip(" •-\t")]

    @property
    def reason_list(self):
        return [line.strip(" •-\t") for line in self.reasons.splitlines() if line.strip(" •-\t")]

    @property
    def infrastructure_list(self):
        return [line.strip(" •-\t") for line in self.infrastructure.splitlines() if line.strip(" •-\t")]

    @property
    def landmark_list(self):
        return [line.strip(" •-\t") for line in self.landmarks.splitlines() if line.strip(" •-\t")]

    def resolved_hero_title(self):
        title = (self.hero_title or "").strip()
        if title:
            return title
        if self.city and self.city.lower() not in self.name.lower():
            return f"{self.city} {self.name}"
        return self.name

    def resolved_canonical(self, fallback_absolute=""):
        url = (self.canonical_url or "").strip()
        return url or fallback_absolute

    def parsed_sections_order(self):
        raw = (self.sections_order or "").strip()
        keys = [part.strip().lower() for part in raw.split(",") if part.strip()]
        known = set(self.SECTOR_SECTION_KEYS)
        ordered = [key for key in keys if key in known]
        for key in self.SECTOR_SECTION_KEYS:
            if key not in ordered:
                ordered.append(key)
        return ordered

    def section_enabled(self, key):
        return bool(getattr(self, f"show_{key}", True))

    @property
    def has_coordinates(self):
        return self.latitude is not None and self.longitude is not None

    @property
    def video_embed_url(self):
        return _video_embed_url(self.video_url)

    def resolved_seo_title(self):
        if (self.seo_title or "").strip():
            return self.seo_title.strip()
        if self.city and self.city.lower() not in self.name.lower():
            return f"{self.name}, {self.city}"
        return self.name

    def resolved_seo_description(self):
        if (self.seo_description or "").strip():
            return self.seo_description.strip()
        if (self.summary or "").strip():
            return self.summary.strip()[:300]
        if (self.about or "").strip():
            return " ".join(self.about.split())[:300]
        return f"Homes, projects and connectivity in {self.name}, {self.city}."

    def resolved_schema_type(self):
        if not self.schema_auto:
            return (self.schema_type or "").strip() or "LocalBusiness"
        if (self.business_phone or "").strip() or (self.google_business_url or "").strip() or (self.opening_hours or "").strip():
            return "RealEstateAgent"
        return "LocalBusiness"

    def _postal_address(self):
        street = (self.address or "").strip()
        area = (self.area or "").strip()
        city = (self.city or "").strip()
        state = (self.state or "").strip()
        country = (self.country or "").strip() or "India"
        postal = (self.postal_code or "").strip()
        address = {"@type": "PostalAddress", "addressCountry": country}
        if street:
            address["streetAddress"] = street
        elif area:
            address["streetAddress"] = area
        if city:
            address["addressLocality"] = city
        elif area:
            address["addressLocality"] = area
        if state:
            address["addressRegion"] = state
        if postal:
            address["postalCode"] = postal
        return address

    def resolved_schema_json(self, absolute_url=""):
        import json

        data = {
            "@context": "https://schema.org",
            "@type": self.resolved_schema_type(),
            "name": self.name,
            "url": absolute_url or "",
            "address": self._postal_address(),
        }
        if absolute_url:
            data["@id"] = f"{absolute_url}#place"
        if (self.about or "").strip():
            data["description"] = " ".join(self.about.split())[:500]
        elif (self.summary or "").strip():
            data["description"] = self.summary.strip()
        if self.has_coordinates:
            data["geo"] = {
                "@type": "GeoCoordinates",
                "latitude": float(self.latitude),
                "longitude": float(self.longitude),
            }
        if (self.business_phone or "").strip():
            data["telephone"] = self.business_phone.strip()
        if (self.google_maps_url or "").strip():
            data["hasMap"] = self.google_maps_url.strip()
        if (self.google_business_url or "").strip():
            data["sameAs"] = [self.google_business_url.strip()]
        if (self.opening_hours or "").strip():
            data["openingHours"] = self.opening_hours.strip()
        if self.image:
            try:
                data["image"] = self.image.url
            except ValueError:
                pass
        areas = list(self.service_areas.all()[:20]) if self.pk else []
        if areas:
            data["areaServed"] = [
                {"@type": "Place", "name": f"{area.name}, {area.city}"} for area in areas
            ]
        return json.dumps(data, ensure_ascii=False)


def _video_embed_url(video_url):
    from urllib.parse import parse_qs, urlparse

    if not video_url:
        return ""
    parsed = urlparse(video_url)
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    video_id = ""
    if host == "youtu.be":
        video_id = parsed.path.strip("/").split("/")[0]
    elif host.endswith("youtube.com"):
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif parsed.path.startswith(("/embed/", "/shorts/", "/live/")):
            parts = parsed.path.split("/")
            video_id = parts[2] if len(parts) > 2 else ""
    elif host == "vimeo.com":
        vimeo_id = parsed.path.strip("/").split("/")[0]
        return f"https://player.vimeo.com/video/{vimeo_id}" if vimeo_id.isdigit() else ""
    if video_id and all(ch.isalnum() or ch in "-_" for ch in video_id):
        return f"https://www.youtube-nocookie.com/embed/{video_id}"
    return ""


def normalize_maps_embed_url(raw):
    """Accept a Google Maps embed URL or full iframe HTML; return the https embed src."""
    import re
    from urllib.parse import urlparse

    value = (raw or "").strip()
    if not value:
        return ""
    match = re.search(r"""src\s*=\s*["']([^"']+)["']""", value, re.I)
    if match:
        value = match.group(1).strip()
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        raise ValueError("Map embed must be an https:// Google Maps link.")
    if host not in {"www.google.com", "google.com", "maps.google.com", "www.maps.google.com"}:
        raise ValueError("Only Google Maps embed links are allowed.")
    path = parsed.path or ""
    query = parsed.query or ""
    if "/maps/embed" not in path and "output=embed" not in query:
        raise ValueError("Use Share → Embed a map, then paste the iframe or embed URL.")
    return value


def coords_from_maps_embed(url):
    """Pull lat/lng from common Google Maps embed pb payloads when present."""
    import re
    from decimal import Decimal, InvalidOperation
    from urllib.parse import unquote

    if not url:
        return None, None
    match = re.search(r"!2d(-?\d+(?:\.\d+)?)!3d(-?\d+(?:\.\d+)?)", unquote(url))
    if not match:
        return None, None
    try:
        lon = Decimal(match.group(1))
        lat = Decimal(match.group(2))
    except (InvalidOperation, ValueError):
        return None, None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None, None
    return lat, lon


class LocationAmenity(TimeStamped):
    CATEGORIES = [
        ("metro", "Metro / Transit"),
        ("highway", "Highway / Expressway"),
        ("school", "School / Education"),
        ("hospital", "Hospital / Healthcare"),
        ("mall", "Retail / Mall"),
        ("park", "Parks / Open space"),
        ("airport", "Airport"),
        ("other", "Other"),
    ]
    location = models.ForeignKey(Location, on_delete=models.CASCADE, related_name="amenities")
    category = models.CharField(max_length=20, choices=CATEGORIES)
    name = models.CharField(max_length=160)
    distance_note = models.CharField(
        max_length=120,
        blank=True,
        help_text="Optional verified distance, e.g. 1.2 km. Leave blank if unconfirmed.",
    )
    image = models.ImageField(upload_to=UploadTo("locations/places"), blank=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "name"]
        verbose_name_plural = "Location amenities"

    def __str__(self):
        return f"{self.name} ({self.location.name})"


class LocationFAQ(TimeStamped):
    location = models.ForeignKey(Location, on_delete=models.CASCADE, related_name="faqs")
    question = models.CharField(max_length=220)
    answer = models.TextField()
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "pk"]
        verbose_name = "Location FAQ"

    def __str__(self):
        return self.question


class LocationImage(TimeStamped):
    """Sector page gallery images (independent of project galleries)."""

    location = models.ForeignKey(Location, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(upload_to=UploadTo("locations/gallery"))
    caption = models.CharField(max_length=160, blank=True)
    alt_text = models.CharField(max_length=160, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "pk"]
        verbose_name = "Location gallery image"

    def __str__(self):
        return self.caption or f"Gallery image for {self.location_id}"


class BuilderQuerySet(models.QuerySet):
    def public(self):
        return self.filter(is_published=True)


class Builder(TimeStamped):
    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(unique=True)
    logo = models.ImageField(upload_to="builders/", blank=True)
    cover = models.ImageField(upload_to=UploadTo("builders/covers"), blank=True, help_text="Photo used on the builder card and profile.")
    tagline = models.CharField(max_length=180, blank=True)
    about = models.TextField(blank=True)
    website = models.URLField(blank=True)
    video_url = models.URLField(blank=True, help_text="Optional overview video (YouTube or Vimeo).")
    brochure = models.FileField(
        upload_to=UploadTo("builders/brochures"),
        blank=True,
        validators=[FileExtensionValidator(["pdf"])],
        help_text="PDF brochure supplied by the developer.",
    )
    highlights = models.TextField(
        blank=True,
        help_text="Verified reasons, one per line. Add a short note after a pipe: Timely handover | Dates are recorded on each project.",
    )
    years_in_business = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Only if verified. Leave blank to hide.")
    projects_delivered = models.PositiveIntegerField(null=True, blank=True, help_text="Only if verified. Leave blank to hide.")
    homes_delivered = models.PositiveIntegerField(null=True, blank=True, help_text="Only if verified. Leave blank to hide.")
    stats_source = models.CharField(
        max_length=160,
        blank=True,
        help_text="Where the statistics come from, e.g. developer annual report 2025. Shown under the figures.",
    )
    seo_title = models.CharField(max_length=170, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_featured = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)

    objects = BuilderQuerySet.as_manager()

    class Meta:
        ordering = ["display_order", "name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("builder_page", kwargs={"slug": self.slug})

    @property
    def monogram(self):
        parts = [part for part in self.name.split() if part]
        if not parts:
            return "B"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[1][0]).upper()

    @property
    def highlight_pairs(self):
        pairs = []
        for line in self.highlights.splitlines():
            text = line.strip(" •-\t")
            if not text:
                continue
            title, _, body = text.partition("|")
            pairs.append((title.strip(), body.strip()))
        return pairs

    @property
    def video_embed_url(self):
        return _video_embed_url(self.video_url)

    @property
    def public_stats(self):
        stats = [
            (self.years_in_business, "Years in real estate"),
            (self.projects_delivered, "Projects delivered"),
            (self.homes_delivered, "Homes delivered"),
        ]
        return [(value, label) for value, label in stats if value is not None]


class BuilderFAQ(TimeStamped):
    builder = models.ForeignKey(Builder, on_delete=models.CASCADE, related_name="faqs")
    question = models.CharField(max_length=220)
    answer = models.TextField()
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "pk"]
        verbose_name = "Builder FAQ"

    def __str__(self):
        return self.question


class ProjectQuerySet(models.QuerySet):
    def public(self):
        """The only definition of what the website may show."""
        return self.filter(publication_status=Project.PUBLISHED, is_published=True, archived_at__isnull=True)


class Project(TimeStamped):
    TYPES = [
        ("buy", "Buy"),
        ("rent", "Rent"),
        ("commercial", "Commercial"),
    ]
    STATUS = [
        ("ready", "Ready to Move"),
        ("construction", "Under Construction"),
        ("new", "New Launch"),
        ("pre", "Pre Launch"),
    ]
    PROPERTY_TYPES = [
        ("apartment", "Apartment"),
        ("villa", "Villa / Independent"),
        ("plot", "Plot"),
        ("penthouse", "Penthouse"),
        ("office", "Office"),
        ("retail", "Retail"),
        ("mixed", "Mixed Use"),
    ]
    FACING = [
        ("north", "North"),
        ("north_east", "North-East"),
        ("east", "East"),
        ("south_east", "South-East"),
        ("south", "South"),
        ("south_west", "South-West"),
        ("west", "West"),
        ("north_west", "North-West"),
    ]
    AVAILABILITY = [
        ("available", "Available"),
        ("on_request", "Availability on request"),
        ("booking_closed", "Booking closed"),
        ("sold_out", "Sold out"),
        ("on_hold", "On hold"),
    ]
    RATE_BASIS = [
        ("super", "Super area"),
        ("carpet", "Carpet area"),
    ]
    META_ROBOTS = [
        ("", "Auto (index when published)"),
        ("index,follow", "Index, follow"),
        ("noindex,follow", "Noindex, follow"),
        ("noindex,nofollow", "Noindex, nofollow"),
    ]
    ROBOTS_INDEX = [
        ("", "Auto"),
        ("index", "Index"),
        ("noindex", "Noindex"),
    ]
    ROBOTS_FOLLOW = [
        ("", "Auto"),
        ("follow", "Follow"),
        ("nofollow", "Nofollow"),
    ]
    MAX_IMAGE_PREVIEW = [
        ("", "Auto (large)"),
        ("none", "none"),
        ("standard", "standard"),
        ("large", "large"),
    ]
    TWITTER_CARDS = [
        ("summary_large_image", "Summary large image"),
        ("summary", "Summary"),
    ]
    SCHEMA_TYPES = [
        ("", "Auto from property type"),
        ("Apartment", "Apartment"),
        ("House", "House"),
        ("Residence", "Residence"),
        ("RealEstateListing", "RealEstateListing"),
        ("Product", "Product"),
    ]
    DRAFT, PENDING, PUBLISHED, ARCHIVED = "draft", "pending", "published", "archived"
    PUBLICATION = [
        (DRAFT, "Draft"),
        (PENDING, "Pending Review"),
        (PUBLISHED, "Published"),
        (ARCHIVED, "Archived"),
    ]
    RESIDENTIAL_TYPES = ("apartment", "villa", "penthouse")

    name = models.CharField("Property title", max_length=180)
    slug = models.SlugField(max_length=180, unique=True)
    project_name = models.CharField(
        "Project", max_length=150, blank=True, help_text="Project or society name, if different from the title."
    )
    builder = models.ForeignKey(Builder, on_delete=models.PROTECT, related_name="projects")
    location = models.ForeignKey(Location, on_delete=models.PROTECT, related_name="projects")
    category = models.CharField("Transaction type", max_length=12, choices=TYPES, default="buy")
    status = models.CharField("Construction status", max_length=15, choices=STATUS, default="construction")
    property_type = models.CharField(
        max_length=80, blank=False, default="Apartment",
        help_text="Free text. Suggestions: Apartment, Villa / Independent, Plot, etc.",
    )
    price_from = models.DecimalField(max_digits=13, decimal_places=2, help_text="Starting price in INR")
    bhk = models.CharField("Configuration", max_length=80, default="2, 3 BHK")
    area_sqft = models.DecimalField(
        "Super area from (sq.ft.)", max_digits=10, decimal_places=2, default=Decimal("0"), validators=NON_NEGATIVE,
        help_text="Smallest super area (e.g. 1220). Leave 0 if not confirmed.",
    )
    rera_number = models.CharField(max_length=100, blank=True)
    rera_verified_at = models.DateField(
        null=True, blank=True, help_text="Set only after checking the number on the state RERA portal."
    )
    short_description = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField("Cover image", upload_to=UploadTo("projects/covers"), blank=True)
    image_alt = models.CharField("Cover image alt text", max_length=160, blank=True)
    floor = models.CharField(max_length=40, blank=True, help_text="e.g. 12, Ground, or 4–18 for multiple floors.")
    facing = models.CharField(max_length=12, choices=FACING, blank=True)
    availability = models.CharField("Availability status", max_length=16, choices=AVAILABILITY, blank=True)
    possession_date = models.DateField(null=True, blank=True, help_text="Committed possession date, if documented.")
    featured = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    publication_status = models.CharField(max_length=10, choices=PUBLICATION, blank=True, db_index=True)
    status_changed_at = models.DateTimeField(null=True, blank=True)
    status_changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    verified_at = models.DateField(
        null=True,
        blank=True,
        help_text="Set only after a documented verification",
    )
    possession_note = models.CharField(
        max_length=80,
        blank=True,
        help_text="Optional possession window, e.g. Dec 2027. Leave blank if unknown.",
    )
    seo_title = models.CharField(max_length=170, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)
    focus_keyword = models.CharField(max_length=80, blank=True, help_text="Primary phrase this page should target.")
    secondary_keywords = models.TextField(
        blank=True, help_text="Optional supporting keywords, one per line.",
    )
    canonical_url = models.URLField(
        blank=True, help_text="Leave blank to use this property’s public URL. HTTPS only if set.",
    )
    meta_robots = models.CharField(
        max_length=32, blank=True, choices=META_ROBOTS, default="",
        help_text="Leave Auto unless you need to override search indexing.",
    )
    seo_h1 = models.CharField(
        "H1 heading", max_length=180, blank=True,
        help_text="Leave blank to use the property title on the public page.",
    )
    og_title = models.CharField("Open Graph title", max_length=170, blank=True)
    og_description = models.CharField("Open Graph description", max_length=300, blank=True)
    og_image = models.ImageField(
        "Open Graph image", upload_to=UploadTo("projects/og"), blank=True,
        help_text="Leave blank to use the cover / gallery image.",
    )
    twitter_card = models.CharField(
        max_length=32, choices=TWITTER_CARDS, default="summary_large_image",
    )
    twitter_title = models.CharField("Twitter title", max_length=170, blank=True)
    twitter_description = models.CharField("Twitter description", max_length=300, blank=True)
    twitter_image = models.ImageField(
        "Twitter image", upload_to=UploadTo("projects/twitter"), blank=True,
        help_text="Leave blank to use the Open Graph / cover image.",
    )
    schema_type = models.CharField(
        max_length=40, blank=True, choices=SCHEMA_TYPES, default="",
        help_text="Leave Auto to pick from the property type.",
    )
    seo_keywords = models.TextField(
        blank=True, help_text="Blank = focus keyword + secondary keywords. Comma or one per line.",
    )
    seo_excerpt = models.CharField(
        max_length=600, blank=True, help_text="Blank = meta description / short description. Max 60 words.",
    )
    meta_author = models.CharField(max_length=120, blank=True, help_text="Blank = company name.")
    meta_publisher = models.CharField(max_length=120, blank=True, help_text="Blank = company name.")
    meta_language = models.CharField(
        max_length=16, blank=True, help_text="Blank = en-IN.",
    )
    breadcrumb_title = models.CharField(
        max_length=180, blank=True, help_text="Blank = H1 / property title.",
    )
    breadcrumb_parent = models.CharField(
        max_length=180, blank=True, help_text="Blank = location name.",
    )
    robots_index = models.CharField(
        max_length=16, blank=True, choices=ROBOTS_INDEX, default="",
        help_text="Blank = index when published, otherwise noindex.",
    )
    robots_follow = models.CharField(
        max_length=16, blank=True, choices=ROBOTS_FOLLOW, default="",
        help_text="Blank = follow.",
    )
    max_image_preview = models.CharField(
        max_length=16, blank=True, choices=MAX_IMAGE_PREVIEW, default="",
    )
    max_snippet = models.IntegerField(
        null=True, blank=True,
        help_text="Blank = unlimited (−1). Characters Google may use in the snippet.",
    )
    max_video_preview = models.IntegerField(
        null=True, blank=True,
        help_text="Blank = unlimited (−1). Seconds for video preview.",
    )
    custom_head_scripts = models.TextField(
        blank=True,
        help_text="Restricted. Raw head HTML/scripts for trusted publishers only.",
    )
    custom_schema_json = models.TextField(
        blank=True,
        help_text="Optional JSON-LD object/array override. Leave blank for auto schema.",
    )
    redirect_url = models.URLField(
        blank=True,
        help_text="If set, the public page 301-redirects here (https only).",
    )
    seo_last_modified = models.DateTimeField(
        null=True, blank=True,
        help_text="Blank = record updated time.",
    )
    archived_at = models.DateTimeField(null=True, blank=True, help_text="Archived projects are hidden from the website.")
    area_max_sqft = models.DecimalField(
        "Super area to (sq.ft.)", max_digits=10, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE,
        help_text="Largest super area for a range (e.g. 1400). Leave blank for a single value.",
    )
    carpet_area_sqft = models.DecimalField(
        "Carpet area from (sq.ft.)", max_digits=10, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE,
        help_text="Smallest carpet area (e.g. 1220). Leave blank if unknown.",
    )
    carpet_area_max_sqft = models.DecimalField(
        "Carpet area to (sq.ft.)", max_digits=10, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE,
        help_text="Largest carpet area for a range (e.g. 1400). Leave blank for a single value.",
    )
    price_per_sqft = models.DecimalField(
        "Price per sq.ft.", max_digits=12, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE,
        help_text="Calculated from the price when the area basis is chosen; otherwise enter a confirmed rate.",
    )
    rate_basis = models.CharField(
        "Rate calculated on", max_length=8, choices=RATE_BASIS, blank=True,
        help_text="Leave blank if the developer has not said which area the rate uses.",
    )
    highlights = models.TextField(blank=True, help_text="Key highlights, one per line.")
    video_url = models.URLField(blank=True, help_text="Walkthrough video (YouTube or Vimeo link).")
    brochure = models.FileField(
        upload_to=UploadTo("brochures"),
        blank=True,
        validators=[FileExtensionValidator(["pdf"])],
        help_text="PDF brochure supplied by the developer.",
    )
    land_area = models.CharField(
        "Total land area", max_length=80, blank=True,
        help_text="e.g. 12 acres / 5.2 hectares. Shown as Total Land Area on the property page.",
    )
    total_units = models.PositiveIntegerField(
        "Total units", null=True, blank=True,
        help_text="Total number of units in the project. Shown on the property page.",
    )
    pre_launch_price = models.DecimalField(
        "Pre-launch price", max_digits=13, decimal_places=2, null=True, blank=True,
        validators=NON_NEGATIVE,
        help_text="Pre-launch / early-bird price in INR. Shown on the property page; blank shows On request.",
    )
    open_space_note = models.CharField(
        max_length=120, blank=True, help_text="Verified open-space note. Leave blank to hide.",
    )
    clubhouse_note = models.CharField(
        max_length=160, blank=True, help_text="Verified clubhouse note. Leave blank to hide.",
    )
    master_plan = models.ImageField(
        upload_to=UploadTo("projects/master-plans"), blank=True,
        help_text="Site layout image supplied by the developer.",
    )
    master_plan_alt = models.CharField("Master plan description", max_length=160, blank=True)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    maps_embed_url = models.TextField(
        blank=True,
        help_text="Optional Google Maps embed URL or full iframe HTML for the Location tab map.",
    )

    objects = ProjectQuerySet.as_manager()

    class Meta:
        ordering = ["-featured", "-updated_at"]
        permissions = [("publish_project", "Can approve, publish and unpublish properties")]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("project_detail", kwargs={"slug": self.slug})

    def get_property_type_display(self):
        """Free-text field: map known keys to labels, otherwise show as typed."""
        value = (self.property_type or "").strip()
        if not value:
            return ""
        return dict(self.PROPERTY_TYPES).get(value, value)

    def _status_from_flags(self):
        if self.archived_at:
            return self.ARCHIVED
        return self.PUBLISHED if self.is_published else self.DRAFT

    def _apply_embed_coordinates(self, previous_embed):
        """Pin is taken only from the Google embed. Clearing the embed clears the pin."""
        raw = (self.maps_embed_url or "").strip()
        if raw:
            try:
                url = normalize_maps_embed_url(raw)
            except ValueError:
                return False
            lat, lon = coords_from_maps_embed(url)
        elif (previous_embed or "").strip():
            lat, lon = None, None
        else:
            return False
        if self.latitude == lat and self.longitude == lon:
            return False
        self.latitude, self.longitude = lat, lon
        return True

    def save(self, *args, **kwargs):
        """Keep ``publication_status`` and the legacy ``is_published``/``archived_at`` flags in step.

        Code that changes the status wins; older code that only flips the flags still works.
        A Google Maps embed is the only map source: its pin is stored as latitude/longitude.
        """
        previous = None
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).values(
                "publication_status", "is_published", "archived_at", "maps_embed_url",
            ).first()
        status_changed = previous is None or previous["publication_status"] != self.publication_status
        if not self.publication_status or (
            previous and not status_changed
            and (previous["is_published"] != self.is_published or previous["archived_at"] != self.archived_at)
        ):
            self.publication_status = self._status_from_flags()
        self.is_published = self.publication_status == self.PUBLISHED
        if self.publication_status == self.ARCHIVED:
            self.archived_at = self.archived_at or timezone.now()
        else:
            self.archived_at = None
        coords_changed = self._apply_embed_coordinates((previous or {}).get("maps_embed_url", ""))
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            extra = {"publication_status", "is_published", "archived_at"}
            if coords_changed:
                extra |= {"latitude", "longitude"}
            kwargs["update_fields"] = list(set(update_fields) | extra)
        super().save(*args, **kwargs)

    def publish_blockers(self, extra_images=0):
        """Reasons this listing is not complete enough to go live. Empty means it can be published."""
        missing = []
        if not self.price_from or self.price_from <= 0:
            missing.append("Price")
        if self.property_type in self.RESIDENTIAL_TYPES and not self.bhk.strip():
            missing.append("Configuration")
        if not self.area_sqft and not self.carpet_area_sqft:
            missing.append("Super or carpet area")
        if not (self.description.strip() or self.short_description.strip()):
            missing.append("Description")
        if not self.image and not extra_images and not (self.pk and self.gallery.exists()):
            missing.append("At least one image")
        return missing

    @property
    def possession_label(self):
        if self.possession_date:
            return self.possession_date.strftime("%b %Y")
        return self.possession_note

    @property
    def is_new_launch(self):
        return self.status == "new"

    @property
    def highlight_list(self):
        return [line.strip(" •-\t") for line in self.highlights.splitlines() if line.strip(" •-\t")]

    @staticmethod
    def _area_number(value):
        value = Decimal(value)
        if value == value.to_integral_value():
            return f"{int(value)}"
        return f"{value:.2f}".rstrip("0").rstrip(".")

    @classmethod
    def format_area_range(cls, low, high=None, *, unit="Sq.Ft."):
        """Render a single area or From – To range for public/CRM display."""
        if low is None:
            return ""
        try:
            low = Decimal(low)
        except Exception:
            return ""
        if low <= 0:
            return ""
        text = cls._area_number(low)
        if high is not None:
            try:
                high = Decimal(high)
            except Exception:
                high = None
            if high is not None and high > low:
                text = f"{text} – {cls._area_number(high)}"
        return f"{text} {unit}" if unit else text

    @property
    def super_area_display(self):
        return self.format_area_range(self.area_sqft, self.area_max_sqft)

    @property
    def carpet_area_display(self):
        return self.format_area_range(self.carpet_area_sqft, self.carpet_area_max_sqft)

    @property
    def has_coordinates(self):
        return self.latitude is not None and self.longitude is not None

    @property
    def google_maps_embed_url(self):
        try:
            return normalize_maps_embed_url(self.maps_embed_url)
        except ValueError:
            return ""

    @property
    def video_embed_url(self):
        return _video_embed_url(self.video_url)

    def resolved_seo_title(self):
        return (self.seo_title or "").strip() or self.name

    def resolved_meta_description(self):
        if (self.seo_description or "").strip():
            return self.seo_description.strip()
        if (self.short_description or "").strip():
            return self.short_description.strip()[:300]
        if (self.description or "").strip():
            return " ".join(self.description.split())[:300]
        parts = [self.name]
        if (self.rera_number or "").strip():
            parts.append(f"RERA {self.rera_number.strip()}")
        if getattr(self, "location_id", None):
            parts.append(f"in {self.location.name}, {self.location.city}")
        return ". ".join(parts) + "."

    def resolved_h1(self):
        return (self.seo_h1 or "").strip() or self.name

    def resolved_og_title(self):
        if (self.og_title or "").strip():
            return self.og_title.strip()
        title = self.resolved_seo_title()
        if getattr(self, "location_id", None) and not (self.seo_title or "").strip():
            return f"{title} | {self.location.name}"
        return title

    def resolved_og_description(self):
        if (self.og_description or "").strip():
            return self.og_description.strip()
        return self.resolved_meta_description()

    def resolved_meta_robots(self, *, preview=False):
        if preview:
            return "noindex, nofollow"
        index = (self.robots_index or "").strip()
        follow = (self.robots_follow or "").strip()
        legacy = (self.meta_robots or "").strip()
        if not index and not follow and legacy:
            base = legacy.replace(",", ", ")
            if ", " not in legacy and "," in legacy:
                base = ", ".join(part.strip() for part in legacy.split(","))
        else:
            if not index:
                index = "index" if self.publication_status == self.PUBLISHED else "noindex"
            if not follow:
                follow = "follow"
            base = f"{index}, {follow}"
        parts = [base]
        image = (self.max_image_preview or "").strip() or "large"
        parts.append(f"max-image-preview:{image}")
        snippet = self.max_snippet if self.max_snippet is not None else -1
        parts.append(f"max-snippet:{snippet}")
        video = self.max_video_preview if self.max_video_preview is not None else -1
        parts.append(f"max-video-preview:{video}")
        return ", ".join(parts)

    def resolved_schema_type(self):
        override = (self.schema_type or "").strip()
        if override:
            return override
        key = (self.property_type or "").strip().casefold()
        mapping = {
            "apartment": "Apartment",
            "villa": "House",
            "villa / independent": "House",
            "penthouse": "Apartment",
            "plot": "RealEstateListing",
            "office": "RealEstateListing",
            "retail": "RealEstateListing",
            "mixed": "RealEstateListing",
            "mixed use": "RealEstateListing",
        }
        if key in mapping:
            return mapping[key]
        if "apartment" in key or "flat" in key:
            return "Apartment"
        if "villa" in key or "house" in key or "bungalow" in key:
            return "House"
        return "Residence"

    def resolved_canonical(self, fallback_absolute=""):
        url = (self.canonical_url or "").strip()
        return url or fallback_absolute

    def resolved_twitter_card(self):
        return (self.twitter_card or "").strip() or "summary_large_image"

    def resolved_twitter_title(self):
        if (self.twitter_title or "").strip():
            return self.twitter_title.strip()
        return self.resolved_og_title()

    def resolved_twitter_description(self):
        if (self.twitter_description or "").strip():
            return self.twitter_description.strip()
        return self.resolved_og_description()

    def resolved_twitter_image(self):
        return self.twitter_image or self.og_image or self.image

    def secondary_keyword_list(self):
        return [line.strip() for line in (self.secondary_keywords or "").splitlines() if line.strip()]

    def resolved_seo_keywords(self):
        raw = (self.seo_keywords or "").strip()
        if raw:
            items = []
            for line in raw.replace(",", "\n").splitlines():
                item = line.strip()
                if item and item not in items:
                    items.append(item)
            return ", ".join(items)
        items = []
        focus = (self.focus_keyword or "").strip()
        if focus:
            items.append(focus)
        for item in self.secondary_keyword_list():
            if item not in items:
                items.append(item)
        return ", ".join(items)

    def resolved_seo_excerpt(self):
        if (self.seo_excerpt or "").strip():
            return self.seo_excerpt.strip()
        return self.resolved_meta_description()

    def _company_name(self):
        return SiteSetting.load().company_name or "HouseThat Realtors"

    def resolved_meta_author(self):
        return (self.meta_author or "").strip() or self._company_name()

    def resolved_meta_publisher(self):
        return (self.meta_publisher or "").strip() or self._company_name()

    def resolved_meta_language(self):
        return (self.meta_language or "").strip() or "en-IN"

    def resolved_breadcrumb_title(self):
        return (self.breadcrumb_title or "").strip() or self.resolved_h1()

    def resolved_breadcrumb_parent(self):
        if (self.breadcrumb_parent or "").strip():
            return self.breadcrumb_parent.strip()
        if getattr(self, "location_id", None):
            return self.location.name
        return ""

    def resolved_last_modified(self):
        return self.seo_last_modified or self.updated_at

    def resolved_schema_json(self):
        raw = (self.custom_schema_json or "").strip()
        if not raw:
            return ""
        import json
        try:
            parsed = json.loads(raw)
        except (TypeError, ValueError):
            return ""
        if not isinstance(parsed, (dict, list)):
            return ""
        return json.dumps(parsed, ensure_ascii=False)


class ProjectPlacement(TimeStamped):
    """Where a single published project may appear on the public site."""

    SECTIONS = [
        ("home_featured", "Homepage Featured Projects"),
        ("home_launches", "Homepage New Launch Projects"),
        ("home_catalog", "Homepage Catalog / Projects stream"),
        ("properties", "All Properties listing"),
        ("builder", "Builder profile page"),
        ("sector", "Location / Sector page"),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="placements")
    section = models.SlugField(max_length=40, choices=SECTIONS)
    is_enabled = models.BooleanField(default=True)
    priority = models.PositiveSmallIntegerField(
        default=100,
        help_text="Lower numbers appear first within the section.",
    )

    class Meta:
        ordering = ["priority", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["project", "section"], name="uniq_project_placement_section"),
        ]
        indexes = [
            models.Index(fields=["section", "is_enabled", "priority"], name="realty_place_section_idx"),
        ]
        verbose_name = "Project website placement"

    def __str__(self):
        return f"{self.project_id} → {self.section}"


class ProjectImage(TimeStamped):
    BANNER_MAX = 5
    # Keys follow /properties/<slug>/ section tabs — keep labels short for image badges.
    CATEGORIES = [
        ("banner", "Banner"),
        ("overview", "Overview"),
        ("details", "Details"),
        ("floorplan", "Price & Plans"),
        ("amenities", "Amenities"),
        ("clubhouse", "Clubhouse"),
        ("pool", "Pool"),
        ("gym", "Gym"),
        ("garden", "Garden"),
        ("kids", "Kids area"),
        ("sports", "Sports"),
        ("parking", "Parking"),
        ("gallery", "Gallery"),
        ("exterior", "Exterior"),
        ("lobby", "Lobby"),
        ("bedroom", "Bedroom"),
        ("living", "Living"),
        ("kitchen", "Kitchen"),
        ("bathroom", "Bathroom"),
        ("balcony", "Balcony"),
        ("location", "Location"),
        ("masterplan", "Master Plan"),
    ]
    # Same order as public property page tabs + photo subtypes under Amenities / Gallery.
    CATEGORY_GROUPS = [
        (
            "Page sections",
            "Match website tabs on /properties/…",
            ("banner", "overview", "details", "floorplan", "amenities", "gallery", "location", "masterplan"),
        ),
        (
            "Amenities photos",
            "Shown under Amenities + Gallery filters",
            ("clubhouse", "pool", "gym", "garden", "kids", "sports", "parking"),
        ),
        (
            "Gallery photos",
            "Gallery grid filters",
            ("exterior", "lobby", "bedroom", "living", "kitchen", "bathroom", "balcony"),
        ),
    ]
    CATEGORY_WHERE = {
        "banner": "Top banner · max 5 photos only (hero + side thumbs)",
        "overview": "#overview · Project Overview side image",
        "details": "#details · Property Details",
        "floorplan": "#pricing · Price and Floor Plan",
        "amenities": "#amenities · Amenities",
        "clubhouse": "#amenities · Clubhouse",
        "pool": "#amenities · Pool",
        "gym": "#amenities · Gym",
        "garden": "#amenities · Garden",
        "kids": "#amenities · Kids area",
        "sports": "#amenities · Sports",
        "parking": "#amenities · Parking",
        "gallery": "#gallery · Gallery",
        "exterior": "#gallery · Exterior",
        "lobby": "#gallery · Lobby",
        "bedroom": "#gallery · Bedroom",
        "living": "#gallery · Living",
        "kitchen": "#gallery · Kitchen",
        "bathroom": "#gallery · Bathroom",
        "balcony": "#gallery · Balcony",
        "location": "#location · Location",
        "masterplan": "#master-plan · Master Plan",
    }
    OVERVIEW_PREFER = ("overview", "exterior", "clubhouse", "garden", "lobby")
    # Legacy keys remapped after category cleanup.
    CATEGORY_ALIASES = {
        "general": "gallery",
        "amenities_other": "amenities",
        "interior": "living",
        "interiors": "living",
        "amenity": "amenities",
    }
    AMENITY_FILTER_KEYS = frozenset(
        ("amenities", "clubhouse", "pool", "gym", "garden", "kids", "sports", "parking")
    )
    GALLERY_FILTER_KEYS = frozenset(
        ("gallery", "exterior", "lobby", "bedroom", "living", "kitchen", "bathroom", "balcony")
    )

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="gallery")
    image = models.ImageField(upload_to=UploadTo("projects/gallery"))
    category = models.CharField(
        max_length=20,
        choices=CATEGORIES,
        blank=True,
        default="gallery",
        help_text="Website section this photo belongs to (Overview, Price & Plans, Gallery…).",
    )
    caption = models.CharField(max_length=140, blank=True)
    alt_text = models.CharField(max_length=160, blank=True, help_text="Describe the photo for screen readers and search.")
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "pk"]

    def __str__(self):
        return self.caption or f"{self.project.name} image"

    @property
    def category_label(self):
        if not self.category:
            return "Gallery"
        return self.get_category_display()

    @classmethod
    def normalize_category(cls, raw):
        value = (raw or "").strip()
        value = cls.CATEGORY_ALIASES.get(value, value)
        valid = {key for key, _ in cls.CATEGORIES}
        return value if value in valid else "gallery"

    @classmethod
    def category_guide(cls):
        labels = dict(cls.CATEGORIES)
        groups = []
        for title, hint, keys in cls.CATEGORY_GROUPS:
            groups.append({
                "title": title,
                "hint": hint,
                "items": [
                    {
                        "key": key,
                        "label": labels[key],
                        "where": cls.CATEGORY_WHERE.get(key, "#gallery"),
                    }
                    for key in keys
                    if key in labels
                ],
            })
        return groups

    @classmethod
    def category_guide_flat(cls):
        flat = []
        for group in cls.category_guide():
            flat.extend(group["items"])
        return flat


def build_project_photos(project):
    """Cover + gallery rows with category labels for public pages and lightbox."""
    labels = dict(ProjectImage.CATEGORIES)
    photos = []
    if project.image:
        photos.append({
            "image": project.image,
            "caption": project.name,
            "alt": project.image_alt or project.name,
            "category": "cover",
            "category_label": "Cover",
            "is_cover": True,
        })
    for item in project.gallery.all():
        cat = ProjectImage.normalize_category(item.category)
        label = labels.get(cat, "Gallery")
        caption = item.caption or label
        photos.append({
            "image": item.image,
            "caption": caption,
            "alt": item.alt_text or caption or project.name,
            "category": cat,
            "category_label": label,
            "is_cover": False,
        })
    for index, photo in enumerate(photos):
        photo["index"] = index
    return photos


def banner_photos(photos, limit=None):
    """Top property banner carousel — Cover + Banner-tagged photos only (max BANNER_MAX).

    Gallery / amenities / kids / bedroom etc. never fill the banner.
    If no Banner tags exist, only the Cover shows (or empty).
    """
    limit = limit or ProjectImage.BANNER_MAX
    if not photos:
        return []
    cover = next((p for p in photos if p.get("is_cover")), None)
    tagged = [p for p in photos if not p.get("is_cover") and p.get("category") == "banner"]
    ordered = ([cover] if cover else []) + tagged
    # De-dupe by image name while keeping order.
    seen = set()
    unique = []
    for photo in ordered:
        key = getattr(photo.get("image"), "name", None) or id(photo)
        if key in seen:
            continue
        seen.add(key)
        unique.append(photo)
    return unique[:limit]


def gallery_section_photos(photos):
    """Gallery strip photos — everything except Banner-tagged images."""
    return [p for p in photos if p.get("category") != "banner"]


def photo_category_groups(photos):
    """Ordered Gallery filter chips — page sections + amenity/gallery subtypes present."""
    present = set()
    labels_from_photos = {}
    for photo in photos:
        if photo.get("is_cover"):
            continue
        key = photo.get("category") or "gallery"
        present.add(key)
        labels_from_photos.setdefault(key, photo.get("category_label") or key)

    if present & ProjectImage.AMENITY_FILTER_KEYS:
        present.add("amenities")
    if present & ProjectImage.GALLERY_FILTER_KEYS:
        present.add("gallery")

    labels = dict(ProjectImage.CATEGORIES)
    ordered_keys = []
    for _title, _hint, keys in ProjectImage.CATEGORY_GROUPS:
        for key in keys:
            if key in present and key not in ordered_keys:
                ordered_keys.append(key)
    for key in sorted(present):
        if key not in ordered_keys and key != "cover":
            ordered_keys.append(key)

    return [
        {"key": key, "label": labels.get(key) or labels_from_photos.get(key) or key}
        for key in ordered_keys
    ]


def _first_photo_in_categories(photos, keys):
    gallery = [p for p in photos if not p.get("is_cover")]
    by_cat = {}
    for photo in gallery:
        by_cat.setdefault(photo.get("category") or "gallery", photo)
    for key in keys:
        if key in by_cat:
            return by_cat[key]
    return None


def overview_side_photo(photos):
    """Prefer Overview-tagged photo for #overview media."""
    preferred = _first_photo_in_categories(photos, ProjectImage.OVERVIEW_PREFER)
    if preferred:
        return preferred
    if len(photos) > 1:
        return photos[1]
    return photos[0] if photos else None


def floorplan_section_photo(photos):
    """Image tagged Price & Plans — used when a plan card has no plan image."""
    return _first_photo_in_categories(photos, ("floorplan",))


def section_photo(photos, *keys):
    """First gallery photo matching any of the given page-section keys."""
    expanded = []
    for key in keys:
        expanded.append(key)
        if key == "amenities":
            expanded.extend(k for k in ProjectImage.AMENITY_FILTER_KEYS if k != "amenities")
        elif key == "gallery":
            expanded.extend(k for k in ProjectImage.GALLERY_FILTER_KEYS if k != "gallery")
    # preserve order, unique
    seen = set()
    ordered = []
    for key in expanded:
        if key not in seen:
            seen.add(key)
            ordered.append(key)
    return _first_photo_in_categories(photos, ordered)


def story_secondary_photo(photos, overview_photo=None):
    """Second story-rail image under overview — distinct from cover + overview shot."""
    skip = set()
    if overview_photo is not None:
        skip.add(id(overview_photo.get("image")) if isinstance(overview_photo, dict) else id(overview_photo))
        name = getattr(overview_photo.get("image") if isinstance(overview_photo, dict) else None, "name", None)
        if name:
            skip.add(name)
    gallery = [p for p in photos if not p.get("is_cover")]
    preferred_keys = ("details", "exterior", "living", "lobby", "gallery", "bedroom", "kitchen")
    by_cat = {}
    for photo in gallery:
        by_cat.setdefault(photo.get("category") or "gallery", photo)
    for key in preferred_keys:
        photo = by_cat.get(key)
        if not photo:
            continue
        img = photo.get("image")
        marker = getattr(img, "name", None) or id(img)
        if marker in skip:
            continue
        return photo
    for photo in gallery:
        img = photo.get("image")
        marker = getattr(img, "name", None) or id(img)
        if marker in skip:
            continue
        return photo
    return None


class FloorPlan(TimeStamped):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="floor_plans")
    configuration = models.CharField(max_length=40, help_text="Tab name, e.g. 3 BHK or Penthouse.")
    title = models.CharField(max_length=80, blank=True, help_text="Optional unit name, e.g. 3 BHK + 3T.")
    super_area_sqft = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE)
    carpet_area_sqft = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE)
    price = models.DecimalField(max_digits=13, decimal_places=2, null=True, blank=True, help_text="Starting price, if confirmed.")
    image = models.ImageField(upload_to=UploadTo("projects/floor-plans"), blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "pk"]

    def __str__(self):
        return f"{self.project.name} · {self.title or self.configuration}"


class Tower(TimeStamped):
    STATUS = [
        ("construction", "Under Construction"),
        ("launching", "Launching Soon"),
        ("planned", "Planned"),
        ("ready", "Ready to Move"),
    ]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="towers")
    name = models.CharField(max_length=80)
    configurations = models.CharField(max_length=80, blank=True, help_text="e.g. 3, 4 BHK")
    total_units = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=STATUS, blank=True)
    is_published = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]
        constraints = [models.UniqueConstraint(fields=["project", "name"], name="realty_tower_unique_name")]

    def __str__(self):
        return f"{self.project.name} · {self.name}"


class InventoryUnit(TimeStamped):
    """A single unit. Stays off the website until an editor marks it public."""

    STATUS = [
        ("available", "Available"),
        ("reserved", "Reserved"),
        ("sold", "Sold"),
        ("unavailable", "Unavailable"),
    ]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="units")
    tower = models.ForeignKey(Tower, on_delete=models.CASCADE, null=True, blank=True, related_name="units")
    floor_plan = models.ForeignKey(FloorPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name="units")
    unit_number = models.CharField(max_length=40)
    floor = models.CharField(max_length=20, blank=True)
    configuration = models.CharField(max_length=40, blank=True)
    super_area_sqft = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE)
    price = models.DecimalField(max_digits=13, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE)
    status = models.CharField(max_length=12, choices=STATUS, default="available")
    is_public = models.BooleanField(default=False, help_text="Only public units appear on the project page.")
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["tower__display_order", "display_order", "unit_number"]
        indexes = [models.Index(fields=["project", "is_public", "status"])]
        constraints = [models.UniqueConstraint(fields=["project", "tower", "unit_number"], name="realty_unit_unique_number")]

    def __str__(self):
        return f"{self.unit_number} · {self.project.name}"

    @property
    def configuration_label(self):
        if self.configuration:
            return self.configuration
        if self.floor_plan_id:
            return self.floor_plan.configuration
        return ""


class ConstructionUpdate(TimeStamped):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="construction_updates")
    title = models.CharField(max_length=160)
    body = models.TextField(blank=True)
    happened_on = models.DateField()
    image = models.ImageField(upload_to=UploadTo("projects/construction"), blank=True)
    is_published = models.BooleanField(default=False)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-happened_on", "display_order"]

    def __str__(self):
        return f"{self.project.name} · {self.title}"


class ProjectAmenity(TimeStamped):
    KINDS = [
        ("clubhouse", "Clubhouse"),
        ("pool", "Swimming Pool"),
        ("gym", "Gymnasium"),
        ("garden", "Landscaped Gardens"),
        ("kids", "Kids Play Area"),
        ("sports", "Sports Facilities"),
        ("hall", "Multipurpose Hall"),
        ("security", "24x7 Security"),
        ("parking", "Covered Parking"),
        ("power", "Power Backup"),
        ("jogging", "Jogging Track"),
        ("lift", "High-Speed Lifts"),
        ("rainwater", "Rainwater Harvesting"),
        ("pet", "Pet Friendly"),
        ("other", "Other"),
    ]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="project_amenities")
    kind = models.CharField(max_length=20, choices=KINDS)
    name = models.CharField(max_length=80, blank=True, help_text="Optional custom label. Defaults to the amenity type.")
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "pk"]
        verbose_name_plural = "Project amenities"

    def __str__(self):
        return self.label

    @property
    def label(self):
        return self.name or self.get_kind_display()


class AmenityCatalog(TimeStamped):
    """Reusable amenity vocabulary; project assignments remain independent."""

    name = models.CharField(max_length=80, unique=True)
    kind = models.CharField(max_length=20, choices=ProjectAmenity.KINDS, default="other")
    description = models.CharField(max_length=280, blank=True)
    icon = models.CharField(
        max_length=80,
        blank=True,
        help_text="Optional icon name used by the website theme.",
    )
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Amenity catalog"

    def __str__(self):
        return self.name


class ProjectStatusChange(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="status_changes")
    from_status = models.CharField(max_length=10, choices=Project.PUBLICATION, blank=True)
    to_status = models.CharField(max_length=10, choices=Project.PUBLICATION)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.project.name}: {self.from_status or 'new'} → {self.to_status}"


class ProjectSpecification(TimeStamped):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="specifications")
    title = models.CharField(max_length=80, help_text="e.g. Flooring, Kitchen, Structure")
    detail = models.TextField()
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "pk"]

    def __str__(self):
        return f"{self.project.name} · {self.title}"


class ProjectFAQ(TimeStamped):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="faqs")
    question = models.CharField(max_length=220)
    answer = models.TextField()
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "pk"]
        verbose_name = "Project FAQ"
        verbose_name_plural = "Project FAQs"

    def __str__(self):
        return self.question


class InsightCategory(TimeStamped):
    """CRM-managed insight / story category with its own landing chrome."""

    KIND_INSIGHT = "insight"
    KIND_STORY = "story"
    KIND_ALL = "all"
    KINDS = [
        (KIND_INSIGHT, "Insights articles"),
        (KIND_STORY, "Web stories"),
        (KIND_ALL, "All insights"),
    ]
    NAV_ICONS = [
        ("all", "Grid (All)"),
        ("market", "Market chart"),
        ("sector", "Sector / home"),
        ("invest", "Investment coin"),
        ("review", "Star / review"),
        ("home", "Home buying"),
        ("commercial", "Commercial building"),
        ("infra", "Infrastructure"),
        ("building", "Building"),
    ]

    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, unique=True)
    kind = models.CharField(max_length=12, choices=KINDS, default=KIND_INSIGHT)
    nav_icon = models.CharField(
        max_length=20,
        choices=NAV_ICONS,
        default="review",
        blank=True,
        help_text="Icon shown in the Insights category row on the website.",
    )
    display_order = models.PositiveSmallIntegerField(default=0)
    is_enabled = models.BooleanField(default=True)
    show_in_nav = models.BooleanField(
        default=True,
        help_text="Show in Insights filter chips / public category navigation.",
    )
    legacy_names = models.TextField(
        blank=True,
        help_text="Optional extra Article.category labels that map here (one per line).",
    )
    hero_title = models.CharField(max_length=160, blank=True)
    hero_subtitle = models.CharField(max_length=320, blank=True)
    hero_image = models.ImageField(upload_to="insights/categories/", blank=True)
    empty_title = models.CharField(
        max_length=160,
        blank=True,
        default="No published pieces in this category yet",
    )
    empty_body = models.CharField(
        max_length=320,
        blank=True,
        default="Check back soon for new guides and market notes from the HouseThat desk.",
    )
    cta_label = models.CharField(max_length=80, blank=True, default="Browse all insights")
    cta_url = models.CharField(
        max_length=240,
        blank=True,
        help_text="Optional override URL. Blank = this category’s listing page.",
    )
    seo_title = models.CharField(max_length=170, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name = "Insight category"
        verbose_name_plural = "Insight categories"

    def __str__(self):
        return self.name

    def match_names(self):
        names = [self.name]
        for line in (self.legacy_names or "").splitlines():
            label = line.strip()
            if label and label not in names:
                names.append(label)
        return names

    def public_list_path(self):
        if self.kind == self.KIND_STORY:
            return "/web-stories/"
        if self.kind == self.KIND_ALL or self.slug in {"", "all"}:
            return "/insights/"
        return f"/insights/category/{self.slug}/"

    def resolved_cta_url(self):
        return (self.cta_url or "").strip() or self.public_list_path()

    @classmethod
    def resolve_from_label(cls, label):
        """Map a posted category name / legacy label to an InsightCategory row."""
        text = (label or "").strip()
        if not text:
            return None
        cls.ensure_defaults()
        qs = cls.objects.filter(is_enabled=True).exclude(
            kind__in=[cls.KIND_STORY, cls.KIND_ALL]
        )
        by_name = qs.filter(name__iexact=text).first()
        if by_name:
            return by_name
        needle = text.casefold()
        for cat in qs:
            aliases = [n.strip() for n in (cat.legacy_names or "").splitlines() if n.strip()]
            if any(alias.casefold() == needle for alias in aliases):
                return cat
        from django.utils.text import slugify

        return qs.filter(slug=slugify(text)).first()

    @classmethod
    def ensure_defaults(cls):
        seeds = [
            ("all", "All Insights", cls.KIND_ALL, 0, True, "", "Insights, guides and stories", "Browse every published insight from the HouseThat desk.", "all"),
            ("market-updates", "Market Insights", cls.KIND_INSIGHT, 10, True, "Market Updates\nMarket Insights", "Market Insights", "Latest market notes, pricing context and local movement.", "market"),
            ("sector-guide", "Sector Guides", cls.KIND_INSIGHT, 20, True, "Sector Guide\nSector Guides", "Sector Guides", "Local corridor notes and sector primers published by the team.", "sector"),
            ("investment-guide", "Investment", cls.KIND_INSIGHT, 30, True, "Investment Guide\nInvestment Tips\nBuying Guide\nHome Buying", "Investment Guides", "Investment notes and buyer guides for Delhi NCR.", "invest"),
            ("case-study", "Case Study", cls.KIND_INSIGHT, 40, True, "Case Study\nCase Studies\nProject Reviews", "Case Studies", "Buyer journeys and project decision notes.", "review"),
            ("web-stories", "Web Stories", cls.KIND_STORY, 50, True, "Web Stories", "Web Stories", "Quick visual stories from the HouseThat desk.", "review"),
            ("project-reviews", "Project Reviews", cls.KIND_INSIGHT, 60, True, "Project Reviews", "Project Reviews", "Published project reviews and walkthrough notes.", "review"),
            ("commercial", "Commercial", cls.KIND_INSIGHT, 70, True, "Commercial", "Commercial Insights", "Commercial property notes and office / retail context.", "commercial"),
            ("infrastructure", "Infrastructure", cls.KIND_INSIGHT, 80, True, "Infrastructure", "Infrastructure Updates", "Connectivity and infrastructure notes across NCR.", "infra"),
            ("home-buying", "Home Buying", cls.KIND_INSIGHT, 90, True, "Home Buying\nBuying Guide", "Home Buying Guides", "Practical guides for first-time and next-home buyers.", "home"),
        ]
        was_empty = not cls.objects.exists()

        def _defaults(slug, name, kind, order, enabled, legacy, hero_title, hero_sub, icon):
            return {
                "name": name,
                "kind": kind,
                "display_order": order,
                "is_enabled": enabled,
                "show_in_nav": slug != "all",
                "legacy_names": legacy,
                "hero_title": hero_title,
                "hero_subtitle": hero_sub,
                "nav_icon": icon,
            }

        # System row is always required; other seeds only on first install so CRM deletes stick.
        all_seed = seeds[0]
        cls.objects.get_or_create(slug=all_seed[0], defaults=_defaults(*all_seed))
        if was_empty:
            for seed in seeds[1:]:
                cls.objects.get_or_create(slug=seed[0], defaults=_defaults(*seed))

        seed_icons = {slug: icon for slug, *_rest, icon in seeds}
        for obj in cls.objects.filter(slug__in=seed_icons):
            icon = seed_icons.get(obj.slug) or "review"
            if (obj.nav_icon or "").strip() in {"", "review"} and icon != "review":
                obj.nav_icon = icon
                obj.save(update_fields=["nav_icon", "updated_at"])
            elif not (obj.nav_icon or "").strip():
                obj.nav_icon = icon
                obj.save(update_fields=["nav_icon", "updated_at"])
        return cls.objects.all()

    def is_system_category(self):
        return self.kind == self.KIND_ALL or self.slug == "all"


class HomeInsightCard(TimeStamped):
    """Homepage Insights, Guides and Stories cards (independent of article rows)."""

    label = models.CharField(max_length=80, blank=True, default="")
    title = models.CharField(max_length=160, blank=True, default="")
    image = models.ImageField(upload_to="insights/home-cards/", blank=True)
    image_alt = models.CharField(max_length=160, blank=True)
    description = models.CharField(max_length=320, blank=True)
    cta_label = models.CharField(max_length=80, blank=True, default="Read more →")
    category = models.ForeignKey(
        InsightCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="home_cards",
    )
    destination_url = models.CharField(
        max_length=240,
        blank=True,
        help_text="Optional override. Blank = assigned category listing.",
    )
    display_order = models.PositiveSmallIntegerField(default=0)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "pk"]
        verbose_name = "Homepage insight card"
        verbose_name_plural = "Homepage insight cards"

    def __str__(self):
        return self.title or self.label or f"Card {self.pk}"

    def resolved_url(self):
        if (self.destination_url or "").strip():
            return self.destination_url.strip()
        if self.category_id:
            return self.category.public_list_path()
        return "/insights/"

    def resolved_label(self):
        return self.label or (self.category.name if self.category_id else "Insights")

    @classmethod
    def ensure_defaults(cls):
        """Seed starter cards, then keep one editable homepage card per enabled category."""
        InsightCategory.ensure_defaults()
        if not cls.objects.exists():
            seeds = [
                (10, "Market Insights", "Market Insights", "Pricing context and local market notes from the HouseThat desk.", "market-updates"),
                (20, "Sector Guides", "Sector Guides", "Corridor primers for Noida, Greater Noida, Gurgaon and YEIDA.", "sector-guide"),
                (30, "Investment", "Investment Guides", "Practical investment notes and buyer guides for Delhi NCR.", "investment-guide"),
                (40, "Web Stories", "Web Stories", "Short visual stories on projects, locations and market moments.", "web-stories"),
            ]
            for order, label, title, body, slug in seeds:
                cat = InsightCategory.objects.filter(slug=slug).first()
                cls.objects.create(
                    label=label,
                    title=title,
                    description=body,
                    cta_label="Explore →",
                    category=cat,
                    display_order=order,
                    is_enabled=True,
                )
        cls.sync_from_categories()
        return cls.objects.all()

    @classmethod
    def sync_from_categories(cls):
        """Ensure every enabled category (except All) has an editable homepage card."""
        InsightCategory.ensure_defaults()
        categories = InsightCategory.objects.filter(is_enabled=True).exclude(kind=InsightCategory.KIND_ALL)
        linked = set(
            cls.objects.exclude(category_id=None).values_list("category_id", flat=True)
        )
        for cat in categories.order_by("display_order", "name"):
            if cat.pk in linked:
                continue
            # Prefer reusing an unassigned card with the same label/title before creating.
            orphan = (
                cls.objects.filter(category__isnull=True, is_enabled=True)
                .filter(models.Q(label__iexact=cat.name) | models.Q(title__iexact=cat.name))
                .first()
            )
            if orphan:
                orphan.category = cat
                orphan.save(update_fields=["category", "updated_at"])
                linked.add(cat.pk)
                continue
            cls.objects.create(
                label=cat.name,
                title=cat.hero_title or cat.name,
                description=cat.hero_subtitle
                or f"Published notes and guides in {cat.name}.",
                cta_label="Explore →",
                category=cat,
                display_order=cat.display_order or 100,
                is_enabled=True,
                image_alt=cat.name,
            )
            if getattr(cat.hero_image, "name", ""):
                card = cls.objects.filter(category=cat).order_by("-pk").first()
                if card and not getattr(card.image, "name", ""):
                    card.image = cat.hero_image
                    card.save(update_fields=["image", "updated_at"])
            linked.add(cat.pk)
        return cls.objects.all()


class ArticleQuerySet(models.QuerySet):
    def live(self):
        from .editorial import promote_scheduled_articles

        promote_scheduled_articles()
        today = timezone.localdate()
        return self.filter(published=True).exclude(status="archived").exclude(published_at__gt=today)

    def insights(self):
        return self.live().exclude(format="story").exclude(category="Web Stories")

    def stories(self):
        from django.db.models import Q
        return self.live().filter(Q(format="story") | Q(category="Web Stories"))

    def for_category(self, category):
        """Published content belonging to an InsightCategory (by FK or legacy name)."""
        if category is None:
            return self.none()
        if getattr(category, "kind", "") == InsightCategory.KIND_STORY:
            return self.stories()
        if getattr(category, "kind", "") == InsightCategory.KIND_ALL:
            return self.insights()
        names = category.match_names()
        from django.db.models import Q

        q = Q(insight_category=category)
        if names:
            q |= Q(category__in=names)
        qs = self.live().filter(q)
        if category.kind == InsightCategory.KIND_INSIGHT:
            qs = qs.exclude(format="story").exclude(category="Web Stories")
        return qs


class Article(TimeStamped):
    ARTICLE = "article"
    STORY = "story"
    FORMATS = [(ARTICLE, "Article"), (STORY, "Web Story")]
    DRAFT = "draft"
    REVIEW = "review"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    ARCHIVED = "archived"
    STATUSES = [
        (DRAFT, "Draft"),
        (REVIEW, "In review"),
        (SCHEDULED, "Scheduled"),
        (PUBLISHED, "Published"),
        (ARCHIVED, "Archived"),
    ]
    CONTENT_TYPES = [
        ("", "Not set"),
        ("market-insight", "Market Insight"),
        ("project-review", "Project Review"),
        ("location-guide", "Location Guide"),
        ("infrastructure-update", "Infrastructure Update"),
        ("buyer-guide", "Buyer Guide"),
        ("real-estate-news", "Real Estate News"),
    ]
    CTA_CHOICES = [
        ("", "No CTA"),
        ("projects", "Explore Related Projects"),
        ("visit", "Book a Site Visit"),
        ("expert", "Talk to a Property Expert"),
        ("location", "View Location Guide"),
    ]
    LANGUAGES = [("en", "English"), ("hi", "Hindi")]
    CATEGORIES = [
        ("Market Updates", "Market Updates"),
        ("Investment Guide", "Investment Guide"),
        ("Investment", "Investment"),
        ("Sector Guide", "Sector Guide"),
        ("Case Study", "Case Study"),
        ("Project Reviews", "Project Reviews"),
        ("Home Buying", "Home Buying"),
        ("Commercial", "Commercial"),
        ("Infrastructure", "Infrastructure"),
        ("Project Highlights", "Project Highlights"),
        ("Location Guide", "Location Guide"),
        ("Investment Tips", "Investment Tips"),
        ("Lifestyle", "Lifestyle"),
        ("Market Insights", "Market Insights"),
        ("Sector Guides", "Sector Guides"),
        ("Web Stories", "Web Stories"),
        ("Buying Guide", "Buying Guide"),
        ("Home Stories", "Home Stories"),
    ]
    title = models.CharField(max_length=220)
    slug = models.SlugField(max_length=180, unique=True)
    # Free-text label kept in sync with insight_category.name (choices are suggestions only).
    category = models.CharField(max_length=80, default="Market Insights", blank=True)
    insight_category = models.ForeignKey(
        InsightCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="articles",
        help_text="Assigned content category for listing pages.",
    )
    format = models.CharField(max_length=12, choices=FORMATS, default=ARTICLE)
    status = models.CharField(max_length=12, choices=STATUSES, default=DRAFT)
    excerpt = models.TextField(
        blank=True,
        help_text="Card/search summary. Maximum 100 words.",
    )
    body = models.TextField()
    banner_image = models.ImageField(
        upload_to="articles/banner/",
        blank=True,
        help_text="Top hero banner on the article page. WebP only.",
    )
    image = models.ImageField(
        upload_to="articles/",
        blank=True,
        help_text="Article image: Insights cards + image above the article body.",
    )
    og_image = models.ImageField(upload_to="articles/og/", blank=True)
    tags = models.CharField(max_length=240, blank=True, help_text="Comma-separated labels.")
    author_name = models.CharField(max_length=120, blank=True)
    author_role = models.CharField(max_length=80, blank=True)
    featured = models.BooleanField(default=False)
    show_on_homepage = models.BooleanField(
        default=False,
        help_text="Eligible for homepage insight highlights (cards stay managed in Website Pages).",
    )
    allow_comments = models.BooleanField(default=False)
    published = models.BooleanField(default=False)
    published_at = models.DateField(null=True, blank=True)
    reading_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    related_project = models.ForeignKey("Project", on_delete=models.SET_NULL, null=True, blank=True)
    related_projects = models.ManyToManyField("Project", blank=True, related_name="related_articles")
    related_locations = models.ManyToManyField("Location", blank=True, related_name="related_articles")
    related_builders = models.ManyToManyField("Builder", blank=True, related_name="related_articles")
    content_type = models.CharField(max_length=40, choices=CONTENT_TYPES, blank=True)
    language = models.CharField(max_length=8, choices=LANGUAGES, default="en")
    image_alt = models.CharField(max_length=160, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="authored_articles",
    )
    author_bio = models.CharField(max_length=400, blank=True)
    reviewer_name = models.CharField(max_length=120, blank=True)
    reviewer_role = models.CharField(max_length=80, blank=True, help_text="Expert reviewer title, e.g. Senior Analyst.")
    source_references = models.TextField(blank=True, help_text="One URL or citation per line.")
    verified_at = models.DateField(null=True, blank=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    robots_index = models.BooleanField(default=True)
    cta_kind = models.CharField(max_length=20, choices=CTA_CHOICES, blank=True)
    canonical_url = models.URLField(blank=True)
    seo_title = models.CharField(max_length=170, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)
    focus_keyword = models.CharField(
        max_length=80, blank=True, help_text="Primary phrase this article should target.",
    )
    secondary_keywords = models.TextField(
        blank=True, help_text="Optional supporting keywords, one per line.",
    )
    seo_h1 = models.CharField(
        "H1 heading", max_length=180, blank=True,
        help_text="Leave blank to use the article title on the public page.",
    )
    og_title = models.CharField("Open Graph title", max_length=170, blank=True)
    og_description = models.CharField("Open Graph description", max_length=300, blank=True)

    # AI / editorial assistants — public only after human review.
    ai_summary = models.TextField(
        blank=True,
        help_text="Auto-generated draft summary. Not public until AI content is reviewed.",
    )
    short_answer = models.CharField(
        max_length=400,
        blank=True,
        help_text="Manual short answer for AI / featured snippets.",
    )
    key_takeaways = models.TextField(blank=True, help_text="One takeaway per line. Auto-suggested, then edited.")
    important_questions = models.TextField(
        blank=True,
        help_text="One question per line, or Q: / A: pairs. Auto-suggested, then edited.",
    )
    content_faqs = models.TextField(
        blank=True,
        help_text="Manual FAQs. Use Q: question then A: answer on following lines.",
    )
    internal_references = models.TextField(
        blank=True,
        help_text="Internal content references (titles or paths), one per line. Auto-suggested.",
    )
    ai_visibility_notes = models.TextField(
        blank=True,
        help_text="Paste external AI visibility / citation tracking notes or CSV import notes.",
    )
    ai_content_reviewed = models.BooleanField(
        default=False,
        help_text="Human review required before AI-assisted answers are shown publicly.",
    )
    ai_content_reviewed_at = models.DateTimeField(null=True, blank=True)
    ai_content_reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_ai_articles",
    )
    last_reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Automatic when AI content is marked reviewed or verified_at is set.",
    )

    objects = ArticleQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-created_at"]
        permissions = [("publish_article", "Can publish insights and web stories")]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        if self.format == self.STORY or self.category == "Web Stories":
            return reverse("web_story", kwargs={"slug": self.slug})
        return reverse("article_detail", kwargs={"slug": self.slug})

    def resolved_seo_title(self):
        return (self.seo_title or "").strip() or self.title

    def resolved_seo_description(self):
        return (self.seo_description or "").strip() or (self.excerpt or "").strip()

    def resolved_h1(self):
        return (self.seo_h1 or "").strip() or self.title

    def resolved_og_title(self):
        return (self.og_title or "").strip() or self.resolved_seo_title()

    def resolved_og_description(self):
        return (self.og_description or "").strip() or self.resolved_seo_description()

    def resolved_canonical(self, fallback_absolute=""):
        url = (self.canonical_url or "").strip()
        return url or fallback_absolute

    @property
    def content_updated_at(self):
        """Automatic content updated date (TimeStamped.updated_at)."""
        return self.updated_at

    def takeaway_list(self):
        return [line.strip(" •-\t") for line in (self.key_takeaways or "").splitlines() if line.strip(" •-\t")]

    def question_list(self):
        return [line.strip() for line in (self.important_questions or "").splitlines() if line.strip()]

    def faq_pairs(self):
        pairs = []
        question = ""
        for line in (self.content_faqs or "").splitlines():
            text = line.strip()
            if not text:
                continue
            lower = text.lower()
            if lower.startswith("q:") or lower.startswith("question:"):
                question = text.split(":", 1)[1].strip()
            elif lower.startswith("a:") or lower.startswith("answer:"):
                answer = text.split(":", 1)[1].strip()
                if question and answer:
                    pairs.append({"question": question, "answer": answer})
                question = ""
            elif question:
                pairs.append({"question": question, "answer": text})
                question = ""
        return pairs

    def public_ai_block(self):
        """Public short answers/FAQs are manual; AI drafts need human review first."""
        reviewed = bool(self.ai_content_reviewed)
        short = (self.short_answer or "").strip()
        faqs = self.faq_pairs()
        summary = (self.ai_summary or "").strip() if reviewed else ""
        takeaways = self.takeaway_list() if reviewed else []
        questions = self.question_list() if reviewed else []
        if not any([summary, short, takeaways, questions, faqs]):
            return None
        return {
            "summary": summary,
            "short_answer": short,
            "takeaways": takeaways,
            "questions": questions,
            "faqs": faqs,
        }

    def apply_author_profile(self):
        """Fill blank author display fields from the linked staff profile."""
        user = self.author
        if not user:
            return
        if not (self.author_name or "").strip():
            full = user.get_full_name().strip()
            self.author_name = full or user.username
        if not (self.author_role or "").strip():
            self.author_role = "HouseThat Editorial"
        if not (self.author_bio or "").strip():
            self.author_bio = f"Written by {self.author_name} for HouseThat Realtors."

    def save(self, *args, **kwargs):
        from .sanitize import reading_minutes, sanitize_html

        self.body = sanitize_html(self.body)
        if not self.reading_minutes:
            self.reading_minutes = reading_minutes(self.body or self.excerpt)
        if self.insight_category_id and self.insight_category:
            self.category = self.insight_category.name
        elif self.category and not self.insight_category_id:
            match = None
            for row in InsightCategory.objects.all():
                if self.category in row.match_names():
                    match = row
                    break
            if match:
                self.insight_category = match
        self.apply_author_profile()
        now = timezone.now()
        if self.ai_content_reviewed:
            if not self.ai_content_reviewed_at:
                self.ai_content_reviewed_at = now
            self.last_reviewed_at = self.ai_content_reviewed_at
        elif self.verified_at and not self.last_reviewed_at:
            from datetime import datetime, time as dt_time

            naive = datetime.combine(self.verified_at, dt_time(12, 0))
            self.last_reviewed_at = timezone.make_aware(naive) if timezone.is_naive(naive) else naive
        if self.status == self.ARCHIVED:
            self.published = False
        elif self.status == self.SCHEDULED:
            if self.scheduled_at and self.scheduled_at <= now:
                self.status = self.PUBLISHED
                self.published = True
                if not self.published_at:
                    self.published_at = timezone.localdate()
            else:
                self.published = False
        elif self.status == self.PUBLISHED or self.published:
            self.status = self.PUBLISHED
            self.published = True
            if not self.published_at:
                self.published_at = timezone.localdate()
        else:
            self.published = False
        super().save(*args, **kwargs)


class ArticleRevision(TimeStamped):
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="revisions")
    editor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="article_revisions",
    )
    title = models.CharField(max_length=220)
    excerpt = models.TextField(blank=True)
    body = models.TextField()
    note = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.article_id} @ {self.created_at}"


class ArticleSlugRedirect(models.Model):
    old_slug = models.SlugField(max_length=180, unique=True)
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="slug_redirects")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.old_slug


class ContentSlugRedirect(models.Model):
    """Former slugs for Project / Builder / Location / InsightCategory (and similar)."""

    content_type = models.ForeignKey("contenttypes.ContentType", on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    old_slug = models.SlugField(max_length=180)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["content_type", "old_slug"],
                name="uniq_content_slug_redirect",
            ),
        ]
        indexes = [
            models.Index(fields=["content_type", "object_id"], name="content_slug_redirect_obj"),
        ]

    def __str__(self):
        return self.old_slug


class StorySlide(TimeStamped):
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="slides")
    heading = models.CharField(max_length=160, blank=True)
    text = models.CharField(max_length=280, blank=True)
    image = models.ImageField(upload_to="stories/", blank=True)
    video = models.FileField(upload_to="stories/video/", blank=True, validators=[FileExtensionValidator(["mp4", "webm"])])
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "pk"]

    def __str__(self):
        return self.heading or f"Slide {self.display_order}"


class Lead(TimeStamped):
    STAGES = [
        ("new", "New"),
        ("contacted", "Contacted"),
        ("qualified", "Qualified"),
        ("visit", "Site Visit Scheduled"),
        ("visit_done", "Site Visit Completed"),
        ("negotiation", "Negotiation"),
        ("won", "Converted"),
        ("lost", "Lost"),
    ]
    CLOSED_STAGES = ("won", "lost")
    INTENT = [
        ("inquiry", "General inquiry"),
        ("site_visit", "Site visit"),
        ("callback", "Request a callback"),
        ("whatsapp", "WhatsApp"),
    ]

    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True)
    interested_configuration = models.CharField(max_length=80, blank=True, help_text="e.g. 3 BHK, 4 BHK + Study")
    message = models.TextField(blank=True)
    source = models.CharField(max_length=60, default="Website")
    intent = models.CharField(max_length=20, choices=INTENT, default="inquiry")
    preferred_visit_date = models.DateField(null=True, blank=True)
    preferred_visit_time = models.CharField(max_length=40, blank=True)
    stage = models.CharField(max_length=12, choices=STAGES, default="new")
    consent = models.BooleanField(default=False)
    assigned_to = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True, blank=True)
    follow_up_at = models.DateTimeField(null=True, blank=True)
    stage_changed_at = models.DateTimeField(null=True, blank=True)
    last_activity_at = models.DateTimeField(null=True, blank=True, db_index=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        permissions = [
            ("assign_lead", "Can assign leads to team members"),
            ("view_all_leads", "Can view leads assigned to anyone"),
        ]

    def __str__(self):
        return f"{self.name} — {self.phone}"

    @property
    def is_closed(self):
        return self.stage in self.CLOSED_STAGES

    def save(self, *args, **kwargs):
        self.last_activity_at = timezone.now()
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "last_activity_at" not in update_fields:
            kwargs["update_fields"] = list(update_fields) + ["last_activity_at"]
        if self.pk is None:
            self.stage_changed_at = self.stage_changed_at or timezone.now()
        else:
            previous = type(self).objects.filter(pk=self.pk).values_list("stage", flat=True).first()
            if previous is not None and previous != self.stage:
                self.stage_changed_at = timezone.now()
                update_fields = kwargs.get("update_fields")
                if update_fields is not None and "stage_changed_at" not in update_fields:
                    kwargs["update_fields"] = list(update_fields) + ["stage_changed_at"]
        super().save(*args, **kwargs)


class Testimonial(TimeStamped):
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=140, blank=True, help_text="e.g. Homebuyer, Sector 150")
    quote = models.TextField()
    rating = models.PositiveSmallIntegerField(default=5)
    photo = models.ImageField(upload_to="testimonials/", blank=True)
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True)
    is_approved = models.BooleanField(
        default=False,
        help_text="Only approved testimonials appear on the website.",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({'approved' if self.is_approved else 'pending'})"


class PriceTrend(TimeStamped):
    location = models.ForeignKey(Location, on_delete=models.CASCADE, related_name="price_trends")
    period_label = models.CharField(max_length=40, help_text="e.g. Q2 2026")
    year = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Used to order the price chart.")
    price_per_sqft = models.DecimalField(
        "Average price per sq.ft.", max_digits=12, decimal_places=2, null=True, blank=True, validators=NON_NEGATIVE,
        help_text="Sourced average rate. Leave blank to hide this point on the chart.",
    )
    change_percent = models.DecimalField(max_digits=6, decimal_places=2, help_text="Year-on-year change, if verified")
    note = models.CharField(max_length=220, blank=True)
    source_note = models.CharField(max_length=160, blank=True, help_text="Data source, required for public display.")
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.location.name} · {self.period_label}"


class NewsletterSubscriber(TimeStamped):
    email = models.EmailField(unique=True)
    consent = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    unsubscribe_token = models.CharField(max_length=32, unique=True, blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        if not self.unsubscribe_token:
            import secrets
            self.unsubscribe_token = secrets.token_urlsafe(18)[:32]
        super().save(*args, **kwargs)


class SiteSetting(TimeStamped):
    ROBOTS_DEFAULTS = [
        ("index, follow", "Index, Follow"),
        ("noindex, follow", "Noindex, Follow"),
        ("index, nofollow", "Index, Nofollow"),
        ("noindex, nofollow", "Noindex, Nofollow"),
    ]
    BUSINESS_TYPES = [
        ("RealEstateAgent", "RealEstateAgent"),
        ("RealEstateOffice", "RealEstateOffice"),
        ("LocalBusiness", "LocalBusiness"),
        ("Organization", "Organization"),
    ]

    company_name = models.CharField(max_length=120, default="HouseThat Realtors")
    tagline = models.CharField(max_length=180, default="Real Estate. Real People.")
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=240, blank=True)
    whatsapp_number = models.CharField(
        max_length=20,
        blank=True,
        help_text="Digits only with country code, e.g. 9198XXXXXXXX. Leave blank to hide WhatsApp CTAs.",
    )
    maps_embed_url = models.URLField(
        blank=True,
        help_text="Optional Google Maps embed URL. Leave blank to show the empty-state map panel.",
    )
    instagram_url = models.URLField(blank=True, help_text="Leave blank to hide the icon.")
    youtube_url = models.URLField(blank=True, help_text="Leave blank to hide the icon.")
    facebook_url = models.URLField(blank=True, help_text="Leave blank to hide the icon.")
    linkedin_url = models.URLField(blank=True, help_text="Leave blank to hide the icon.")
    x_url = models.URLField("X (Twitter) URL", blank=True, help_text="Leave blank to hide the icon.")
    pinterest_url = models.URLField(blank=True, help_text="Leave blank to hide the icon.")
    hero_image = models.ImageField(upload_to="brand/", blank=True)
    hero_eyebrow = models.CharField(max_length=120, blank=True, default="Premium properties · Trusted guidance")
    hero_title = models.CharField(max_length=120, blank=True, default="Find a Home That Moves You.")
    hero_subtitle = models.CharField(
        max_length=280,
        blank=True,
        default="Discover verified property models across Noida, Greater Noida, Gurgaon and Yamuna Expressway — with expert guidance at every step.",
    )
    years_experience = models.PositiveSmallIntegerField(null=True, blank=True)
    families_guided = models.PositiveIntegerField(null=True, blank=True)
    projects_covered = models.PositiveIntegerField(null=True, blank=True)
    sectors_covered = models.PositiveIntegerField(null=True, blank=True)
    metrics_disclaimer = models.CharField(
        max_length=220,
        blank=True,
        help_text="Shown under published metrics. Do not invent figures.",
    )
    metric_label_years = models.CharField(max_length=60, blank=True, default="Years of practice")
    metric_label_families = models.CharField(max_length=60, blank=True, default="Families guided")
    metric_label_projects = models.CharField(max_length=60, blank=True, default="Projects covered")
    metric_label_sectors = models.CharField(max_length=60, blank=True, default="Sectors covered")
    footer_blurb = models.CharField(
        max_length=320,
        blank=True,
        default="Discover properties with clarity, local expertise and human guidance across Noida, Greater Noida, Gurgaon and Yamuna Expressway.",
    )
    # Homepage search band (under hero). One option / chip per line: value|Label
    search_tabs = models.TextField(
        blank=True,
        default="buy|Buy\ncommercial|Commercial\nnew|New Launch",
        help_text="One tab per line: category_value|Label  (e.g. buy|Buy).",
    )
    search_location_label = models.CharField(max_length=40, blank=True, default="Location")
    search_location_placeholder = models.CharField(max_length=80, blank=True, default="City, sector or project")
    search_bhk_label = models.CharField(max_length=40, blank=True, default="BHK")
    search_bhk_options = models.TextField(
        blank=True,
        default="|Any BHK\n1|1 BHK\n2|2 BHK\n3|3 BHK\n4|4 BHK\n5|5+ BHK",
        help_text="One option per line: value|Label. Blank value = Any.",
    )
    search_budget_label = models.CharField(max_length=40, blank=True, default="Budget")
    search_budget_options = models.TextField(
        blank=True,
        default=(
            "|Any Budget\n"
            "5000000|Up to ₹50 L\n"
            "10000000|Up to ₹1 Cr\n"
            "20000000|Up to ₹2 Cr\n"
            "35000000|Up to ₹3.5 Cr\n"
            "50000000|Up to ₹5 Cr"
        ),
        help_text="One option per line: max_price_value|Label (rupees number).",
    )
    search_type_label = models.CharField(max_length=40, blank=True, default="Type")
    search_type_options = models.TextField(
        blank=True,
        default=(
            "|Any Type\n"
            "apartment|Apartment\n"
            "villa|Villa\n"
            "plot|Plot\n"
            "penthouse|Penthouse\n"
            "office|Office\n"
            "retail|Retail"
        ),
        help_text="One option per line: property_type_value|Label.",
    )
    search_possession_label = models.CharField(max_length=40, blank=True, default="Possession")
    search_possession_options = models.TextField(
        blank=True,
        default="|Any\nready|Ready to Move\nconstruction|Under Construction\nnew|New Launch",
        help_text="One option per line: possession_value|Label.",
    )
    search_button_label = models.CharField(max_length=40, blank=True, default="Search")
    search_popular_label = models.CharField(max_length=60, blank=True, default="Popular searches")
    search_popular_links = models.TextField(
        blank=True,
        default=(
            "Noida|location=Noida\n"
            "Greater Noida|location=Greater Noida\n"
            "Gurgaon|location=Gurgaon\n"
            "Yamuna Expressway|location=Yamuna Expressway"
        ),
        help_text="One chip per line: Label|query  (e.g. Noida|location=Noida).",
    )
    # Shared listing pages filter chrome (Buy / Commercial / New Launch / …)
    listing_search_location_label = models.CharField(max_length=40, blank=True, default="Location")
    listing_search_location_placeholder = models.CharField(
        max_length=80, blank=True, default="City, sector or project"
    )
    listing_search_bhk_label = models.CharField(max_length=40, blank=True, default="BHK")
    listing_search_bhk_any = models.CharField(max_length=40, blank=True, default="Any")
    listing_search_min_price_label = models.CharField(max_length=40, blank=True, default="Min Price")
    listing_search_min_price_any = models.CharField(max_length=40, blank=True, default="No min")
    listing_search_max_price_label = models.CharField(max_length=40, blank=True, default="Max Price")
    listing_search_max_price_any = models.CharField(max_length=40, blank=True, default="No max")
    listing_search_type_label = models.CharField(max_length=40, blank=True, default="Property Type")
    listing_search_type_any = models.CharField(max_length=40, blank=True, default="All types")
    listing_search_possession_label = models.CharField(max_length=40, blank=True, default="Possession")
    listing_search_possession_any = models.CharField(max_length=40, blank=True, default="Any")
    listing_search_button_label = models.CharField(max_length=40, blank=True, default="Search")
    listing_filters_title = models.CharField(max_length=40, blank=True, default="Filters")
    listing_filters_clear_label = models.CharField(max_length=40, blank=True, default="Clear All")
    listing_filters_apply_label = models.CharField(max_length=40, blank=True, default="Apply Filters")
    listing_filter_groups = models.TextField(
        blank=True,
        default=(
            "transaction|Transaction|1\n"
            "budget|Budget|1\n"
            "bhk|BHK Type|1\n"
            "property_type|Property Type|1\n"
            "city|Location|1\n"
            "sector|Sector|1\n"
            "builder|Builder|1\n"
            "possession|Possession|1\n"
            "project_status|Project Status|1\n"
            "area|Area Range|1\n"
            "nearby|Amenities Nearby|1"
        ),
        help_text="One drawer group per line: key|Label|1or0 (1=show). Order = display order.",
    )
    listing_sort_label = models.CharField(max_length=40, blank=True, default="Sort by")
    listing_empty_title = models.CharField(
        max_length=120, blank=True, default="No properties match these filters"
    )
    listing_empty_body = models.CharField(
        max_length=280,
        blank=True,
        default="Try widening your budget or removing a filter. Our team can also share options that are not listed yet.",
    )
    listing_empty_clear_label = models.CharField(max_length=60, blank=True, default="Clear all filters")
    listing_empty_cta_label = models.CharField(max_length=60, blank=True, default="Talk to an expert")
    seo_title = models.CharField(max_length=170, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)
    robots_extra = models.TextField(
        blank=True,
        help_text="Optional extra robots.txt lines (one per line). Core Allow/Disallow rules stay automatic.",
    )
    ai_crawler_rules = models.TextField(
        blank=True,
        default=(
            "User-agent: GPTBot\nAllow: /\n"
            "User-agent: ChatGPT-User\nAllow: /\n"
            "User-agent: Google-Extended\nAllow: /\n"
            "User-agent: anthropic-ai\nAllow: /\n"
            "User-agent: ClaudeBot\nAllow: /\n"
            "User-agent: PerplexityBot\nAllow: /\n"
        ),
        help_text="Global AI crawler rules appended to robots.txt (one directive block per lines).",
    )
    llms_extra = models.TextField(
        blank=True,
        help_text="Optional extra markdown appended to /llms.txt after the automatic catalog.",
    )

    # Global SEO Settings
    website_name = models.CharField(max_length=120, blank=True, help_text="Blank = business / company name.")
    website_url = models.URLField(blank=True, help_text="Primary public site URL, https only.")
    logo = models.ImageField(upload_to="brand/logo/", blank=True)
    favicon = models.ImageField(upload_to="brand/favicon/", blank=True)
    website_language = models.CharField(max_length=16, blank=True, default="en-IN")
    website_description = models.CharField(max_length=320, blank=True, help_text="Blank = SEO description / tagline.")
    business_name = models.CharField(max_length=120, blank=True, help_text="Blank = company name.")
    business_type = models.CharField(max_length=40, choices=BUSINESS_TYPES, default="RealEstateAgent", blank=True)
    default_canonical_base = models.URLField(
        blank=True,
        help_text="Optional canonical origin override. Blank = Website URL / request host.",
    )
    default_robots = models.CharField(
        max_length=40,
        choices=ROBOTS_DEFAULTS,
        default="index, follow",
        blank=True,
    )
    default_og_image = models.ImageField(upload_to="brand/og/", blank=True)
    default_meta_description_template = models.CharField(
        max_length=320,
        blank=True,
        default="{page} | {business} — homes and projects across Delhi NCR.",
        help_text="Use {page}, {business}, {website} placeholders.",
    )
    sitemap_enabled = models.BooleanField(default=True)
    https_enforcement = models.BooleanField(
        default=True,
        help_text="Prefer https:// in generated absolute URLs and canonicals.",
    )
    trailing_slash = models.BooleanField(
        default=True,
        help_text="Prefer trailing slash on generated site paths where applicable.",
    )
    organization_schema_enabled = models.BooleanField(default=True)
    website_schema_enabled = models.BooleanField(default=True)
    global_entity_id = models.CharField(
        max_length=200,
        blank=True,
        help_text="Override Organization @id fragment/path. Blank = {origin}/#organization",
    )
    schema_logo_url = models.URLField(blank=True, help_text="Optional absolute logo URL for schema. Blank = uploaded logo.")
    schema_default_language = models.CharField(max_length=16, blank=True, default="en-IN")

    class Meta:
        verbose_name = "Site setting"
        verbose_name_plural = "Site settings"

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
        return self.resolved_website_name()

    def resolved_business_name(self):
        return (self.business_name or self.company_name or "HouseThat Realtors").strip()

    def resolved_website_name(self):
        return (self.website_name or self.resolved_business_name()).strip()

    def resolved_website_description(self):
        return (
            (self.website_description or self.seo_description or self.tagline or "").strip()
            or "Explore homes and projects across Delhi NCR with HouseThat Realtors."
        )

    def resolved_website_language(self):
        return (self.website_language or self.schema_default_language or "en-IN").strip()

    def resolved_website_url(self, request=None):
        url = (self.website_url or self.default_canonical_base or "").strip()
        if url:
            return url.rstrip("/") + ("/" if self.trailing_slash else "")
        if request is not None:
            base = f"{request.scheme}://{request.get_host()}"
            if self.https_enforcement:
                base = "https://" + request.get_host()
            return base + ("/" if self.trailing_slash else "")
        return ""

    def resolved_default_robots(self):
        return (self.default_robots or "index, follow").strip()

    def render_meta_description(self, *, page=""):
        template = (self.default_meta_description_template or "").strip()
        if not template:
            return self.resolved_website_description()
        return (
            template.replace("{page}", page or self.resolved_website_name())
            .replace("{business}", self.resolved_business_name())
            .replace("{website}", self.resolved_website_name())
        )[:320]

    def resolved_logo_url(self, request=None):
        if (self.schema_logo_url or "").strip():
            return self.schema_logo_url.strip()
        for field in (self.logo, self.default_og_image, self.hero_image):
            if field:
                try:
                    url = field.url
                except ValueError:
                    continue
                if request is not None:
                    return request.build_absolute_uri(url)
                return url
        return ""

    def resolved_entity_id(self, request=None):
        custom = (self.global_entity_id or "").strip()
        if custom.startswith("http://") or custom.startswith("https://"):
            return custom
        base = self.resolved_website_url(request)
        if not base and request is not None:
            base = f"{request.scheme}://{request.get_host()}/"
        if custom:
            if custom.startswith("#"):
                return base.rstrip("/") + "/" + custom
            if custom.startswith("/"):
                return base.rstrip("/") + custom
            return base.rstrip("/") + "/#" + custom.lstrip("#")
        return base.rstrip("/") + "/#organization"

    @property
    def whatsapp_url(self):
        digits = "".join(ch for ch in self.whatsapp_number if ch.isdigit())
        if not digits:
            return ""
        return f"https://wa.me/{digits}"

    @property
    def social_links(self):
        links = [
            ("instagram", "Instagram", self.instagram_url),
            ("youtube", "YouTube", self.youtube_url),
            ("facebook", "Facebook", self.facebook_url),
            ("linkedin", "LinkedIn", self.linkedin_url),
            ("x", "X", self.x_url),
            ("pinterest", "Pinterest", self.pinterest_url),
        ]
        return [(key, label, url) for key, label, url in links if url]

    @staticmethod
    def _pipe_option_lines(text, fallback=""):
        """Parse `value|Label` lines into (value, label) tuples."""
        raw = (text or "").strip() or (fallback or "").strip()
        rows = []
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "|" in line:
                value, label = line.split("|", 1)
            else:
                value, label = line, line
            rows.append((value.strip(), label.strip()))
        return rows

    def search_tab_items(self):
        return self._pipe_option_lines(
            self.search_tabs,
            "buy|Buy\ncommercial|Commercial\nnew|New Launch",
        )

    def search_bhk_items(self):
        return self._pipe_option_lines(
            self.search_bhk_options,
            "|Any BHK\n1|1 BHK\n2|2 BHK\n3|3 BHK\n4|4 BHK\n5|5+ BHK",
        )

    def search_budget_items(self):
        return self._pipe_option_lines(
            self.search_budget_options,
            "|Any Budget\n5000000|Up to ₹50 L\n10000000|Up to ₹1 Cr\n"
            "20000000|Up to ₹2 Cr\n35000000|Up to ₹3.5 Cr\n50000000|Up to ₹5 Cr",
        )

    def search_type_items(self):
        return self._pipe_option_lines(
            self.search_type_options,
            "|Any Type\napartment|Apartment\nvilla|Villa\nplot|Plot\n"
            "penthouse|Penthouse\noffice|Office\nretail|Retail",
        )

    def search_possession_items(self):
        return self._pipe_option_lines(
            self.search_possession_options,
            "|Any\nready|Ready to Move\nconstruction|Under Construction\nnew|New Launch",
        )

    def search_popular_items(self):
        """Return [(label, querystring)] for homepage popular chips."""
        return self._pipe_option_lines(
            self.search_popular_links,
            "Noida|location=Noida\nGreater Noida|location=Greater Noida\n"
            "Gurgaon|location=Gurgaon\nYamuna Expressway|location=Yamuna Expressway",
        )

    def listing_filter_group_items(self):
        """Ordered drawer groups: [{key, label, visible}, ...]."""
        fallback = (
            "transaction|Transaction|1\nbudget|Budget|1\nbhk|BHK Type|1\n"
            "property_type|Property Type|1\ncity|Location|1\nsector|Sector|1\n"
            "builder|Builder|1\npossession|Possession|1\nproject_status|Project Status|1\n"
            "area|Area Range|1\nnearby|Amenities Nearby|1"
        )
        raw = (self.listing_filter_groups or "").strip() or fallback
        rows = []
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) == 1:
                key, label, show = parts[0], parts[0].replace("_", " ").title(), "1"
            elif len(parts) == 2:
                key, label, show = parts[0], parts[1], "1"
            else:
                key, label, show = parts[0], parts[1], parts[2]
            if not key:
                continue
            rows.append({"key": key, "label": label or key, "visible": show not in {"0", "false", "False", "no", "off"}})
        return rows

    @property
    def has_public_metrics(self):
        return any(
            value is not None
            for value in (
                self.years_experience,
                self.families_guided,
                self.projects_covered,
                self.sectors_covered,
            )
        )


LISTING_CHROME_PAGES = [
    ("listing_hero", "All Properties"),
    ("listing_buy", "Buy Properties"),
    ("listing_commercial", "Commercial Properties"),
    ("listing_residencies", "Luxury Residencies"),
    ("listing_new", "New Launch"),
    ("listing_pre", "Pre Launch"),
    ("listing_ready", "Ready to Move"),
    ("listing_rent", "Rent"),
]

LISTING_FILTER_GROUPS_DEFAULT = (
    "transaction|Transaction|1\n"
    "budget|Budget|1\n"
    "bhk|BHK Type|1\n"
    "property_type|Property Type|1\n"
    "city|Location|1\n"
    "sector|Sector|1\n"
    "builder|Builder|1\n"
    "possession|Possession|1\n"
    "project_status|Project Status|1\n"
    "area|Area Range|1\n"
    "nearby|Amenities Nearby|1"
)


class ListingPageChrome(TimeStamped):
    """Per listing-landing filter / empty-state marketing chrome (not shared)."""

    page_key = models.SlugField(max_length=40, unique=True, choices=LISTING_CHROME_PAGES)
    search_location_label = models.CharField(max_length=40, blank=True, default="Location")
    search_location_placeholder = models.CharField(
        max_length=80, blank=True, default="City, sector or project"
    )
    search_bhk_label = models.CharField(max_length=40, blank=True, default="BHK")
    search_bhk_any = models.CharField(max_length=40, blank=True, default="Any")
    search_min_price_label = models.CharField(max_length=40, blank=True, default="Min Price")
    search_min_price_any = models.CharField(max_length=40, blank=True, default="No min")
    search_max_price_label = models.CharField(max_length=40, blank=True, default="Max Price")
    search_max_price_any = models.CharField(max_length=40, blank=True, default="No max")
    search_type_label = models.CharField(max_length=40, blank=True, default="Property Type")
    search_type_any = models.CharField(max_length=40, blank=True, default="All types")
    search_possession_label = models.CharField(max_length=40, blank=True, default="Possession")
    search_possession_any = models.CharField(max_length=40, blank=True, default="Any")
    search_button_label = models.CharField(max_length=40, blank=True, default="Search")
    filters_title = models.CharField(max_length=40, blank=True, default="Filters")
    filters_clear_label = models.CharField(max_length=40, blank=True, default="Clear All")
    filters_apply_label = models.CharField(max_length=40, blank=True, default="Apply Filters")
    filter_groups = models.TextField(
        blank=True,
        default=LISTING_FILTER_GROUPS_DEFAULT,
        help_text="One drawer group per line: key|Label|1or0 (1=show). Order = display order.",
    )
    sort_label = models.CharField(max_length=40, blank=True, default="Sort by")
    empty_title = models.CharField(
        max_length=120, blank=True, default="No properties match these filters"
    )
    empty_body = models.CharField(
        max_length=280,
        blank=True,
        default="Try widening your budget or removing a filter. Our team can also share options that are not listed yet.",
    )
    empty_clear_label = models.CharField(max_length=60, blank=True, default="Clear all filters")
    empty_cta_label = models.CharField(max_length=60, blank=True, default="Talk to an expert")

    class Meta:
        ordering = ["page_key"]
        verbose_name = "Listing page filters"
        verbose_name_plural = "Listing page filters"

    def __str__(self):
        return dict(LISTING_CHROME_PAGES).get(self.page_key, self.page_key)

    def filter_group_items(self):
        raw = (self.filter_groups or "").strip() or LISTING_FILTER_GROUPS_DEFAULT
        rows = []
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) == 1:
                key, label, show = parts[0], parts[0].replace("_", " ").title(), "1"
            elif len(parts) == 2:
                key, label, show = parts[0], parts[1], "1"
            else:
                key, label, show = parts[0], parts[1], parts[2]
            if not key:
                continue
            rows.append(
                {
                    "key": key,
                    "label": label or key,
                    "visible": show not in {"0", "false", "False", "no", "off"},
                }
            )
        return rows

    @classmethod
    def load(cls, page_key):
        key = page_key if page_key in dict(LISTING_CHROME_PAGES) else "listing_hero"
        obj, _ = cls.objects.get_or_create(page_key=key)
        return obj

    @classmethod
    def ensure_defaults(cls):
        for key, _label in LISTING_CHROME_PAGES:
            cls.objects.get_or_create(page_key=key)
        return cls.objects.all()


class CompanyPage(TimeStamped):
    """Singleton copy for About, Contact and legal pages."""

    mission = models.CharField(max_length=280, blank=True)
    vision = models.CharField(max_length=280, blank=True)
    values_text = models.CharField(max_length=280, blank=True)
    commitment = models.CharField(max_length=280, blank=True)
    who_we_are = models.TextField(blank=True)
    who_image = models.ImageField(upload_to="company/", blank=True)
    who_video_url = models.URLField(blank=True)
    about_hero_image = models.ImageField(upload_to="company/", blank=True)
    about_hero_title = models.CharField(max_length=120, blank=True, default="About HouseThat")
    about_hero_subtitle = models.CharField(
        max_length=280,
        blank=True,
        default="Building a more informed, transparent and trusted real estate ecosystem for India.",
    )
    who_heading = models.CharField(max_length=80, blank=True, default="Who We Are")
    who_video_label = models.CharField(max_length=80, blank=True, default="Watch Our Story")
    journey_heading = models.CharField(max_length=80, blank=True, default="Our Journey")
    journey_lead = models.CharField(
        max_length=220, blank=True, default="A timeline of our key milestones and growth story."
    )
    team_heading = models.CharField(max_length=80, blank=True, default="Meet Our Leadership")
    team_lead = models.CharField(
        max_length=220,
        blank=True,
        default="A team of experienced professionals committed to your real estate goals.",
    )
    feature_1_title = models.CharField(max_length=80, blank=True)
    feature_1_text = models.CharField(max_length=220, blank=True)
    feature_1_image = models.ImageField(upload_to="company/features/", blank=True)
    feature_2_title = models.CharField(max_length=80, blank=True)
    feature_2_text = models.CharField(max_length=220, blank=True)
    feature_2_image = models.ImageField(upload_to="company/features/", blank=True)
    feature_3_title = models.CharField(max_length=80, blank=True)
    feature_3_text = models.CharField(max_length=220, blank=True)
    feature_3_image = models.ImageField(upload_to="company/features/", blank=True)
    feature_4_title = models.CharField(max_length=80, blank=True)
    feature_4_text = models.CharField(max_length=220, blank=True)
    feature_4_image = models.ImageField(upload_to="company/features/", blank=True)
    contact_hero_image = models.ImageField(upload_to="company/", blank=True)
    contact_hero_title = models.CharField(max_length=120, blank=True, default="Get in Touch")
    contact_hero_subtitle = models.CharField(
        max_length=280,
        blank=True,
        default="We are here to help you with all your real estate queries. Reach out to our experts and we'll get back to you shortly.",
    )
    contact_call_title = models.CharField(max_length=80, blank=True, default="Call Us")
    contact_email_title = models.CharField(max_length=80, blank=True, default="Email Us")
    contact_visit_title = models.CharField(max_length=80, blank=True, default="Visit Our Office")
    contact_chat_title = models.CharField(max_length=80, blank=True, default="Live Chat")
    contact_chat_text = models.CharField(max_length=120, blank=True, default="Instant assistance")
    contact_form_title = models.CharField(max_length=80, blank=True, default="Send Us a Message")
    contact_faq_title = models.CharField(
        max_length=80, blank=True, default="Frequently Asked Questions"
    )
    contact_faq_lead = models.CharField(
        max_length=220,
        blank=True,
        default="Find quick answers to common questions. For more details, feel free to contact our team.",
    )
    contact_map_title = models.CharField(max_length=80, blank=True, default="HouseThat Office")
    contact_map_link_label = models.CharField(
        max_length=80, blank=True, default="View on Google Maps"
    )
    office_hours = models.CharField(max_length=160, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    about_seo_title = models.CharField(max_length=170, blank=True)
    about_seo_description = models.CharField(max_length=300, blank=True)
    contact_seo_title = models.CharField(max_length=170, blank=True)
    contact_seo_description = models.CharField(max_length=300, blank=True)
    terms_hero_title = models.CharField(max_length=120, blank=True, default="Terms and Conditions")
    terms_hero_subtitle = models.CharField(
        max_length=280,
        blank=True,
        default="Please read these terms carefully before using the HouseThat website and services.",
    )
    terms_body = models.TextField(blank=True)
    terms_effective = models.DateField(null=True, blank=True)
    terms_updated = models.DateField(null=True, blank=True)
    terms_seo_title = models.CharField(max_length=170, blank=True)
    terms_seo_description = models.CharField(max_length=300, blank=True)
    privacy_hero_title = models.CharField(max_length=120, blank=True, default="Privacy Policy")
    privacy_hero_subtitle = models.CharField(
        max_length=280,
        blank=True,
        default="How HouseThat collects, uses and protects your personal information.",
    )
    privacy_body = models.TextField(blank=True)
    privacy_effective = models.DateField(null=True, blank=True)
    privacy_updated = models.DateField(null=True, blank=True)
    privacy_seo_title = models.CharField(max_length=170, blank=True)
    privacy_seo_description = models.CharField(max_length=300, blank=True)
    disclaimer_hero_title = models.CharField(max_length=120, blank=True, default="Disclaimer")
    disclaimer_hero_subtitle = models.CharField(
        max_length=280,
        blank=True,
        default="Important information about property listings, prices and website tools.",
    )
    disclaimer_body = models.TextField(blank=True)
    disclaimer_effective = models.DateField(null=True, blank=True)
    disclaimer_updated = models.DateField(null=True, blank=True)
    disclaimer_seo_title = models.CharField(max_length=170, blank=True)
    disclaimer_seo_description = models.CharField(max_length=300, blank=True)

    class Meta:
        verbose_name = "Company page"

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
        return "About, contact and legal pages"


class CompanyMilestone(TimeStamped):
    page = models.ForeignKey(CompanyPage, on_delete=models.CASCADE, related_name="milestones")
    year = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=280, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["display_order", "year"]

    def __str__(self):
        return f"{self.year} · {self.title}"


class TeamMember(TimeStamped):
    page = models.ForeignKey(CompanyPage, on_delete=models.CASCADE, related_name="team")
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=160)
    photo = models.ImageField(upload_to="company/team/", blank=True)
    bio = models.TextField(blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["display_order", "name"]

    def __str__(self):
        return self.name


class ContactFAQ(TimeStamped):
    page = models.ForeignKey(CompanyPage, on_delete=models.CASCADE, related_name="faqs")
    question = models.CharField(max_length=220)
    answer = models.TextField()
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["display_order", "pk"]
        verbose_name = "Contact FAQ"

    def __str__(self):
        return self.question


SITE_SECTION_DEFS = [
    ("home_trust_1", 5, "Home · Trust 1", "", "RERA-aware listings", "Registration numbers shown when recorded"),
    ("home_trust_2", 6, "Home · Trust 2", "", "Documented verification", "A checked date appears only after review"),
    ("home_trust_3", 7, "Home · Trust 3", "", "Local market expertise", "Noida, Greater Noida, Gurgaon and YEIDA"),
    ("home_trust_4", 8, "Home · Trust 4", "", "End-to-end guidance", "From shortlist to scheduled site visit"),
    ("home_featured", 10, "Home · Featured projects", "The edited collection", "Featured Projects", "Projects published in our catalog — not invented inventory."),
    ("home_locations", 20, "Home · Locations", "Where life happens", "Explore by Location", "Start with the NCR corridors we actively cover."),
    ("home_why", 30, "Home · Why HouseThat", "Our difference", "Why Choose HouseThat", "Neighborhood insight, clear project information and personal support — without unverified claims."),
    ("home_brief", 40, "Home · Brief tools", "Build your brief", "Shortlist, Rank and Set a Budget", "Swipe to shortlist, drag to rank what matters, then slide to your budget."),
    ("home_brief_swipe", 41, "Home · Brief · Swipe", "", "Swipe to shortlist", "Projects with Catalog & shortlist swipe checked. Right to save, left to skip."),
    ("home_brief_rank", 42, "Home · Brief · Rank", "", "Rank what matters", "Drag to reorder — top rank sorts the swipe deck."),
    ("home_brief_budget", 43, "Home · Brief · Budget", "", "Set your budget", "Drag both handles — the swipe deck filters to this range."),
    ("home_tools", 50, "Home · Map column", "Nearby essentials", "Connectivity and Maps", "Metro, schools, hospitals and highways are listed only when recorded for a location."),
    ("home_tools_panel", 51, "Home · Tools panel", "Your smarter property journey", "Tools to Plan Smarter Investments", ""),
    ("home_tool_emi", 52, "Home · Tool · EMI", "", "EMI Calculator", "Illustrative monthly payment — not a loan offer."),
    ("home_tool_trends", 53, "Home · Tool · Trends", "", "Price Trends", "Sourced trend notes appear here after they are published."),
    ("home_tool_compare", 54, "Home · Tool · Compare", "", "Property Comparison", "Compare up to three catalog projects side by side."),
    ("home_tool_roi", 55, "Home · Tool · ROI", "", "ROI Snapshot", "A simple sketch — not a return guarantee."),
    ("home_launches", 60, "Home · New launches", "Just released", "New Launches and New Opportunities", "Only projects marked as a new launch in the catalog."),
    ("home_all_projects", 65, "Home · All Projects", "Handpicked for you", "All Projects", "Browse every new launch we are actively covering — compare configuration, price and possession before you shortlist a site visit."),
    ("home_catalog", 70, "Home · Catalog", "Keep exploring", "Browse the Catalog", "Four at a time — scroll or wait for auto-scroll, then tap More for the next set."),
    ("home_metrics", 80, "Home · Numbers", "Real guidance. Real people.", "HouseThat, in numbers we stand behind", ""),
    ("home_testimonials", 90, "Home · Reviews", "Client voices", "What Our Clients Are Saying", "Only reviews approved in Admin are published."),
    ("home_insights", 100, "Home · Insights", "Know before you move", "Insights, Guides and Stories", "Market notes, sector guides and web stories published by the team."),
    ("home_cta", 110, "Home · Visit CTA", "Your next chapter starts here", "Let's Find Your Perfect Home", "Share your requirements or book a site visit. Your details stay private with our team."),
    ("listing_hero", 200, "Projects · /properties/", "", "Residential Properties in Delhi NCR", "Compare published projects by budget, configuration, builder and possession — then talk to our team for pricing details and site visits."),
    ("listing_buy", 201, "Buy Properties · /properties/?category=buy", "", "Residential Properties in Delhi NCR", "Compare published projects by budget, configuration, builder and possession — then talk to our team for pricing details and site visits."),
    ("listing_rent", 202, "Rent Properties", "", "Rental Properties in Delhi NCR", "Compare published rental listings by budget, configuration and location — then talk to our team for pricing details and visits."),
    ("listing_commercial", 203, "Commercial · /properties/?category=commercial", "", "Commercial Properties in Delhi NCR", "Compare published commercial listings by budget, type and location — then talk to our team for pricing details."),
    ("listing_residencies", 204, "Residencies · /properties/?segment=residential", "", "Residential Properties in Delhi NCR", "Compare published residencies by budget, configuration, builder and possession — then talk to our team for site visits."),
    ("listing_new", 205, "New Launch · /properties/?possession=new", "", "New Launch Projects in Delhi NCR", "Browse published new launches by budget, configuration and location — then talk to our team for site visits."),
    ("listing_pre", 206, "Pre Launch · /properties/?possession=pre", "", "Pre Launch Projects in Delhi NCR", "Browse published pre-launch projects by budget, configuration and location — then talk to our team for early details."),
    ("listing_ready", 207, "Ready to Move · /properties/?possession=ready", "", "Ready to Move Projects in Delhi NCR", "Browse published ready-to-move homes by budget, configuration and location — then talk to our team for visits."),
    ("listing_cta", 210, "Properties detail · bottom banner fallback", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("listing_hero_cta", 211, "All Properties · bottom banner", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("listing_buy_cta", 212, "Buy Properties · bottom banner", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("listing_commercial_cta", 213, "Commercial · bottom banner", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("listing_residencies_cta", 214, "Residencies · bottom banner", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("listing_new_cta", 215, "New Launch · bottom banner", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("listing_pre_cta", 216, "Pre Launch · bottom banner", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("listing_ready_cta", 217, "Ready to Move · bottom banner", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("listing_rent_cta", 218, "Rent · bottom banner", "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
    ("insights_hero", 220, "Insights · /insights/", "", "Real Estate Insights for a Smarter Tomorrow", "Expert guides, market updates, investment tips and local insights to help you make informed real estate decisions."),
    ("insights_market", 221, "Market Updates · /insights/?category=market-updates", "", "Market Updates", "Latest market notes, pricing context and local movement — published by the HouseThat desk."),
    ("insights_case", 222, "Case Study · /insights/?category=case-study", "", "Case Studies", "Real buyer journeys, project reviews and decision notes published by the HouseThat desk."),
    ("insights_featured", 224, "Insights · Featured heading", "", "Featured Story", ""),
    ("insights_latest", 225, "Insights · Latest heading", "", "Latest Insights", "View All Articles"),
    ("insights_newsletter", 226, "Insights · Newsletter band", "I agree to receive HouseThat updates.", "Stay Ahead with Real Estate Insights", "Get the latest market analysis, expert guides and investment advice in your inbox."),
    ("insights_market_featured", 270, "Market Updates · Featured heading", "", "Featured Story", ""),
    ("insights_market_latest", 271, "Market Updates · Latest heading", "", "Latest Insights", "View All Articles"),
    ("insights_market_newsletter", 272, "Market Updates · Newsletter band", "I agree to receive HouseThat updates.", "Stay Ahead with Real Estate Insights", "Get the latest market analysis, expert guides and investment advice in your inbox."),
    ("insights_case_featured", 273, "Case Study · Featured heading", "", "Featured Story", ""),
    ("insights_case_latest", 274, "Case Study · Latest heading", "", "Latest Insights", "View All Articles"),
    ("insights_case_newsletter", 275, "Case Study · Newsletter band", "I agree to receive HouseThat updates.", "Stay Ahead with Real Estate Insights", "Get the latest market analysis, expert guides and investment advice in your inbox."),
    ("stories_hero", 223, "Web Stories · /web-stories/", "", "Web Stories", "Quick insights, market updates and property highlights in a visually engaging format."),
    ("stories_featured", 227, "Web Stories · Featured heading", "", "Featured Stories", ""),
    ("stories_all", 228, "Web Stories · All heading", "", "All Stories", ""),
    ("builders_hero", 230, "Builders · /builders/", "", "India’s Most Trusted Real Estate Builders", "Explore published developers in Noida, Greater Noida, Delhi NCR and across India. Open a profile for their live projects."),
    ("builders_featured", 231, "Builders · Featured heading", "", "Featured Builders", "View All Builders →"),
    ("builders_directory", 232, "Builders · Directory heading", "", "All Builders", "Browse every published developer in the catalog."),
    ("builders_cta", 240, "Builders pages · bottom banner", "Expert consultation", "Looking for the Right Builder?", "Our experts will help you compare builders and projects and find an option that fits what you need."),
    ("compare_hero", 250, "Compare · /compare/", "", "Compare Properties", "Make a confident decision. Compare price, configuration, amenities, location and more side by side."),
    ("compare_points", 251, "Compare · Hero benefit chips", "", "Benefit chips", "Compare|Key Features\nEvaluate|Value\nExplore|Connectivity\nChoose|What Fits You"),
    ("compare_picker", 252, "Compare · Add properties", "", "Add Properties to Compare", "Search and add published properties to compare side by side."),
    ("compare_highlights", 253, "Compare · Key highlights", "", "Key Highlights", "Price Comparison|Compare starting prices and price per sq.ft.\nConfiguration|Find the right size and layout for your needs.\nAmenities|Compare lifestyle and recreational facilities.\nLocation|See connectivity and nearby infrastructure."),
    ("compare_advice", 254, "Compare · Advice aside", "", "Still deciding?", "Our experts can help you compare these properties and suggest the best option based on your needs and budget."),
    ("compare_cta", 260, "Compare · bottom banner", "", "Need Help Choosing the Right Property?", "Our experts will help you compare properties, understand pricing and schedule site visits."),
]


# Optional CTA / button label defaults keyed by SiteSection.key.
SITE_SECTION_LINK_LABELS = {
    "home_featured": "Explore all properties ↗",
    "home_locations": "All locations ↗",
    "home_brief_rank": "Add to my enquiry ↗",
    "home_brief_budget": "Show homes in this budget ↗",
    "home_tool_compare": "Open comparer ↗",
    "home_launches": "Explore new launches ↗",
    "home_all_projects": "View all properties ↗",
    "home_catalog": "Filter all properties ↗",
    "home_insights": "All insights ↗",
    "home_cta": "Schedule a Visit ↗",
    "listing_cta": "Talk to a HouseThat Expert",
    "listing_hero_cta": "Talk to a HouseThat Expert",
    "listing_buy_cta": "Talk to a HouseThat Expert",
    "listing_commercial_cta": "Talk to a HouseThat Expert",
    "listing_residencies_cta": "Talk to a HouseThat Expert",
    "listing_new_cta": "Talk to a HouseThat Expert",
    "listing_pre_cta": "Talk to a HouseThat Expert",
    "listing_ready_cta": "Talk to a HouseThat Expert",
    "listing_rent_cta": "Talk to a HouseThat Expert",
    "builders_cta": "Talk to a HouseThat Expert →",
    "builders_featured": "View All Builders →",
    "insights_newsletter": "Subscribe Now",
    "insights_latest": "View All Articles",
    "insights_market_newsletter": "Subscribe Now",
    "insights_market_latest": "View All Articles",
    "insights_case_newsletter": "Subscribe Now",
    "insights_case_latest": "View All Articles",
    "compare_cta": "Talk to a HouseThat Expert",
    "compare_advice": "Get Expert Advice",
}


class SiteSection(TimeStamped):
    """One editable image + copy block for a public-site section."""

    KEYS = [(key, label) for key, _order, label, _e, _t, _b in SITE_SECTION_DEFS]
    key = models.SlugField(max_length=40, unique=True, choices=KEYS)
    eyebrow = models.CharField(max_length=120, blank=True)
    title = models.CharField(max_length=160, blank=True)
    body = models.CharField(max_length=320, blank=True)
    link_label = models.CharField(
        max_length=80,
        blank=True,
        help_text="Optional button or text-link label for this block (e.g. Explore all properties ↗).",
    )
    image = models.ImageField(upload_to="sections/", blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    is_enabled = models.BooleanField(
        default=True,
        help_text="Turn off to hide this block on the public website without deleting its copy.",
    )

    class Meta:
        ordering = ["display_order", "key"]
        verbose_name = "Site section"

    def __str__(self):
        return self.get_key_display()

    @classmethod
    def ensure_defaults(cls):
        for key, order, _label, eyebrow, title, body in SITE_SECTION_DEFS:
            defaults = {
                "display_order": order,
                "eyebrow": eyebrow,
                "title": title,
                "body": body,
                "is_enabled": True,
            }
            link = SITE_SECTION_LINK_LABELS.get(key)
            if link:
                defaults["link_label"] = link
            obj, created = cls.objects.get_or_create(key=key, defaults=defaults)
            if not created and link and not obj.link_label:
                obj.link_label = link
                obj.save(update_fields=["link_label"])
        return cls.objects.all()


class SEORedirect(TimeStamped):
    """Site-wide 301/302 redirect manager. Automatic for old → new paths."""

    from_path = models.CharField(
        max_length=400,
        unique=True,
        help_text="Path only, e.g. /old-project/. Must start with /.",
    )
    to_url = models.CharField(
        max_length=500,
        help_text="Absolute https URL or site path, e.g. /properties/new-slug/.",
    )
    is_permanent = models.BooleanField(default=True, help_text="ON = 301, OFF = 302.")
    is_active = models.BooleanField(default=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["from_path"]
        verbose_name = "SEO redirect"

    def __str__(self):
        return f"{self.from_path} → {self.to_url}"

    def clean(self):
        from django.core.exceptions import ValidationError

        path = (self.from_path or "").strip()
        if not path.startswith("/"):
            raise ValidationError({"from_path": "Path must start with /."})
        if path.startswith(("/dashboard", "/admin", "/static", "/media")):
            raise ValidationError({"from_path": "Cannot redirect staff or asset paths."})
        self.from_path = path.rstrip("/") or "/"
        target = (self.to_url or "").strip()
        if not target:
            raise ValidationError({"to_url": "Enter a destination URL or path."})
        if target.startswith("http://"):
            raise ValidationError({"to_url": "Use https:// or a site path."})
        self.to_url = target

    def resolve_target(self, request=None):
        target = (self.to_url or "").strip()
        if target.startswith("https://") or target.startswith("/"):
            return target
        if request is not None:
            return request.build_absolute_uri("/" + target.lstrip("/"))
        return "/" + target.lstrip("/")


class SEOIssue(TimeStamped):
    """Findings from scheduled SEO scans (broken links, orphans, score flags)."""

    BROKEN = "broken"
    ORPHAN = "orphan"
    SCORE = "score"
    KINDS = [
        (BROKEN, "Broken link"),
        (ORPHAN, "Orphan page"),
        (SCORE, "SEO score"),
    ]

    kind = models.CharField(max_length=20, choices=KINDS)
    source_url = models.CharField(max_length=500, blank=True)
    target_url = models.CharField(max_length=500, blank=True)
    detail = models.CharField(max_length=400, blank=True)
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    is_resolved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "SEO issue"

    def __str__(self):
        return f"{self.get_kind_display()}: {self.source_url or self.target_url}"
