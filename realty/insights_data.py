"""Published-article helpers.

``DESIGN_ARTICLES`` / ``DESIGN_STORIES`` are layout fixtures only. Public views
must not serve them; they stay here so local visual work can import them
explicitly without leaking inventory onto the site.
"""

from django.urls import reverse
from django.utils.text import slugify

from .models import Article
from .sanitize import reading_minutes, sanitize_html

INSIGHT_CATEGORIES = [
    ("", "All", "all"),
    ("market-updates", "Market Updates", "market"),
    ("case-study", "Case Study", "review"),
    ("investment-guide", "Investment Guide", "invest"),
    ("sector-guide", "Sector Guide", "sector"),
    ("project-reviews", "Project Reviews", "review"),
    ("home-buying", "Home Buying", "home"),
    ("commercial", "Commercial", "commercial"),
    ("infrastructure", "Infrastructure", "infra"),
]

STORY_CATEGORIES = [
    ("", "All Stories"),
    ("project-highlights", "Project Highlights"),
    ("location-guide", "Location Guide"),
    ("investment-tips", "Investment Tips"),
    ("market-updates", "Market Updates"),
    ("lifestyle", "Lifestyle"),
]

CATEGORY_SLUGS = {
    "Market Updates": "market-updates",
    "Market Insights": "market-updates",
    "Case Study": "case-study",
    "Case Studies": "case-study",
    "Investment Guide": "investment-guide",
    "Sector Guide": "sector-guide",
    "Sector Guides": "sector-guide",
    "Project Reviews": "project-reviews",
    "Home Buying": "home-buying",
    "Buying Guide": "home-buying",
    "Commercial": "commercial",
    "Infrastructure": "infrastructure",
    "Project Highlights": "project-highlights",
    "Location Guide": "location-guide",
    "Investment Tips": "investment-tips",
    "Lifestyle": "lifestyle",
    "Home Stories": "lifestyle",
    "Web Stories": "market-updates",
}

CATEGORY_VALUES = {
    slug: [name for name, mapped in CATEGORY_SLUGS.items() if mapped == slug]
    for slug in {item for item in CATEGORY_SLUGS.values()}
}


def insight_queryset():
    return Article.objects.insights()


def story_queryset():
    return Article.objects.stories()


def category_slug(name):
    return CATEGORY_SLUGS.get(name or "", "")


def display_category(name):
    slug = category_slug(name)
    for key, label, _icon in INSIGHT_CATEGORIES:
        if key == slug:
            return label
    for key, label in STORY_CATEGORIES:
        if key == slug:
            return label
    return name or "Insight"


def filter_by_category(qs, slug):
    values = CATEGORY_VALUES.get(slug or "", [])
    return qs.filter(category__in=values) if values else qs


def decorate(article, *, design=False):
    minutes = article.reading_minutes or reading_minutes(article.body)
    published = article.published_at
    return {
        "pk": None if design else article.pk,
        "slug": article.slug,
        "title": article.title,
        "excerpt": article.excerpt,
        "body": sanitize_html(article.body) if not design else article.body,
        "category": display_category(article.category),
        "category_slug": category_slug(article.category),
        "tags": [part.strip() for part in (getattr(article, "tags", "") or "").split(",") if part.strip()],
        "image": None if design else article.image,
        "banner_image": None if design else getattr(article, "banner_image", None),
        "static_image": getattr(article, "static_image", ""),
        "url": article.get_absolute_url() if not design else article.url,
        "date": published,
        "date_label": published.strftime("%b %d, %Y") if published else "",
        "minutes": minutes,
        "author": getattr(article, "author_name", "") or "HouseThat Editorial",
        "author_role": getattr(article, "author_role", "") or "HouseThat Content Expert",
        "author_bio": getattr(article, "author_bio", "") or "",
        "image_alt": getattr(article, "image_alt", "") or article.title,
        "seo_title": getattr(article, "seo_title", "") or "",
        "seo_description": getattr(article, "seo_description", "") or "",
        "seo_h1": (
            article.resolved_h1() if hasattr(article, "resolved_h1") else (getattr(article, "seo_h1", "") or article.title)
        ),
        "og_title": (
            article.resolved_og_title() if hasattr(article, "resolved_og_title") else (getattr(article, "og_title", "") or article.title)
        ),
        "og_description": (
            article.resolved_og_description()
            if hasattr(article, "resolved_og_description")
            else (getattr(article, "og_description", "") or getattr(article, "excerpt", "") or "")
        ),
        "og_image": None if design else getattr(article, "og_image", None),
        "canonical": getattr(article, "canonical_url", "") or "",
        "cta_kind": getattr(article, "cta_kind", "") or "",
        "verified_at": getattr(article, "verified_at", None),
        "robots_index": getattr(article, "robots_index", True),
        "featured": bool(getattr(article, "featured", False)),
        "format": getattr(article, "format", Article.ARTICLE),
        "slides": getattr(article, "design_slides", 0) or getattr(article, "slide_count", 0),
        "badge": getattr(article, "badge", ""),
        "design": design,
        "toc": [
            item if isinstance(item, dict) else {"id": slugify(str(item)), "label": str(item)}
            for item in (getattr(article, "toc", []) or [])
        ],
        "related": getattr(article, "related", []),
    }


DESIGN_ARTICLES = [
    {
        "slug": "noida-expressway-next-growth",
        "title": "Noida Expressway: The Next Growth Chapter for Investors",
        "excerpt": "Discover why the Noida Expressway corridor continues to attract investors, with upcoming infrastructure, premium projects and strong future potential.",
        "category": "Market Updates",
        "static_image": "realty/img/sector/home-1.webp",
        "date_label": "Oct 15, 2026",
        "minutes": 8,
        "featured": True,
        "author": "Ananya Sharma",
        "author_role": "HouseThat Content Expert",
        "toc": [
            "Introduction",
            "Why Noida Expressway Matters",
            "Infrastructure Updates",
            "Upcoming Projects",
            "Investment Opportunities",
            "Things to Consider",
            "Expert Take",
            "FAQs",
        ],
        "body": """
<h2 id="introduction">1. Introduction</h2>
<p>Noida Expressway has evolved into one of the most dynamic real estate corridors in North India. With world-class infrastructure, premium homes and connectivity that keeps improving, the region continues to attract both end-users and long-term investors.</p>
<h2 id="why-noida-expressway-matters">2. Why Noida Expressway Matters</h2>
<p>Its strategic location, upcoming infrastructure and strong demand make it a key growth belt. The expressway connects Noida with Greater Noida and the upcoming Noida International Airport, shortening long commutes for property investors.</p>
<ul>
<li>Direct access to Noida, Greater Noida and the Yamuna Expressway</li>
<li>A growing mix of ready and under-construction housing</li>
<li>Social infrastructure around schools, hospitals and retail</li>
</ul>
<h2 id="infrastructure-updates">3. Infrastructure Updates</h2>
<p>Published infrastructure notes on this preview are editorial samples, not a live construction tracker. Always confirm project-level updates with the HouseThat desk.</p>
<h2 id="upcoming-projects">4. Upcoming Projects</h2>
<p>Use the HouseThat listing to compare published projects along the corridor before you shortlist a home.</p>
<h2 id="investment-opportunities">5. Investment Opportunities</h2>
<p>This preview does not estimate returns. Speak with an advisor about published prices, possession and RERA records.</p>
<h2 id="things-to-consider">6. Things to Consider</h2>
<p>Check possession timelines, payment plans and nearby infrastructure against your own commute and budget.</p>
<h2 id="expert-take">7. Expert Take</h2>
<p>HouseThat advisors can walk through published inventory along the expressway and schedule site visits.</p>
<h2 id="faqs">8. FAQs</h2>
<p>For verified answers, contact the team from the consultation card. Sample dates and travel claims on this preview are not confirmed listings.</p>
""",
    },
    {
        "slug": "flat-vs-plot-2026",
        "title": "Flat vs Plot: Which is Better for You in 2026?",
        "excerpt": "A practical look at published inventory, maintenance and lifestyle trade-offs.",
        "category": "Investment Guide",
        "static_image": "realty/img/sector/home-2.webp",
        "date_label": "Oct 15, 2026",
        "minutes": 6,
        "featured": True,
    },
    {
        "slug": "sector-150-noida-preferred",
        "title": "Sector 150 Noida: Why It's One of the Most Preferred Addresses",
        "excerpt": "Green cover, expressway access and published community amenities.",
        "category": "Sector Guide",
        "static_image": "realty/img/sector/home-3.webp",
        "date_label": "Oct 15, 2026",
        "minutes": 6,
        "featured": True,
    },
    {
        "slug": "ace-saab-luxury-landmark",
        "title": "Project Review: ACE SAAB, A New Luxury Landmark",
        "excerpt": "What published plans and amenities tell buyers before a site visit.",
        "category": "Project Reviews",
        "static_image": "realty/img/sector/home-4.webp",
        "date_label": "Oct 12, 2026",
        "minutes": 5,
        "featured": True,
    },
    {
        "slug": "ready-vs-under-construction",
        "title": "Ready-to-Move vs Under-Construction: A Complete Guide",
        "excerpt": "Possession, payment plans and what to verify before you book.",
        "category": "Home Buying",
        "static_image": "realty/img/sector/home-5.webp",
        "date_label": "Oct 10, 2026",
        "minutes": 8,
    },
    {
        "slug": "jewar-airport-noida-beyond",
        "title": "Jewar Airport Infrastructure: How It Will Transform Noida and Beyond",
        "excerpt": "Published connectivity notes around the airport growth belt.",
        "category": "Infrastructure",
        "static_image": "realty/img/sector/home-6.webp",
        "date_label": "Oct 10, 2026",
        "minutes": 7,
    },
    {
        "slug": "gold-stock-or-real-estate",
        "title": "Investment Guide: Gold, Stock or Real Estate?",
        "excerpt": "A framework for comparing published housing options with other assets.",
        "category": "Investment Guide",
        "static_image": "realty/img/sector/home-2.webp",
        "date_label": "Oct 10, 2026",
        "minutes": 7,
    },
    {
        "slug": "sector-151-noida-growth",
        "title": "Sector 151 Noida: Growth, Connectivity and Opportunities",
        "excerpt": "What buyers ask about this neighbouring sector.",
        "category": "Sector Guide",
        "static_image": "realty/img/sector/home-1.webp",
        "date_label": "Oct 10, 2026",
        "minutes": 6,
    },
]


DESIGN_STORIES = [
    {"slug": "why-sector-150", "title": "Why Sector 150 Noida is in High Demand in 2026", "category": "Location Guide", "static_image": "realty/img/sector/home-1.webp", "slides": 8, "minutes": 3, "featured": True, "badge": "NEW"},
    {"slug": "jewar-airport-game-changer", "title": "Jewar Airport: A Game Changer for Real Estate", "category": "Infrastructure", "static_image": "realty/img/sector/home-3.webp", "slides": 6, "minutes": 2, "featured": True},
    {"slug": "inside-smartworld-one-dxp", "title": "Inside Smartworld ONE DXP", "category": "Project Highlights", "static_image": "realty/img/sector/home-4.webp", "slides": 9, "minutes": 4, "featured": True},
    {"slug": "top-amenities-homebuyers", "title": "Top Amenities Today's Homebuyers Look For", "category": "Lifestyle", "static_image": "realty/img/sector/home-5.webp", "slides": 5, "minutes": 2, "featured": True},
    {"slug": "noida-expressway-future", "title": "Noida Expressway: Future Ready Investments", "category": "Investment Tips", "static_image": "realty/img/sector/home-6.webp", "slides": 7, "minutes": 3, "featured": True},
    {"slug": "ready-vs-uc-story", "title": "Ready-to-Move vs Under-Construction", "category": "Home Buying", "static_image": "realty/img/sector/home-2.webp", "slides": 6, "minutes": 3},
    {"slug": "flat-vs-plot-story", "title": "Flat vs Plot: Which is Better?", "category": "Investment Tips", "static_image": "realty/img/sector/home-1.webp", "slides": 5, "minutes": 2},
    {"slug": "sector-151-story", "title": "Sector 151: Growth and Opportunities", "category": "Location Guide", "static_image": "realty/img/sector/home-3.webp", "slides": 7, "minutes": 3},
    {"slug": "luxury-living-noida", "title": "Luxury Living in the Heart of Noida", "category": "Lifestyle", "static_image": "realty/img/sector/home-4.webp", "slides": 8, "minutes": 3},
    {"slug": "commercial-noida", "title": "Commercial Real Estate in Noida", "category": "Market Updates", "static_image": "realty/img/sector/home-5.webp", "slides": 6, "minutes": 2},
]


class _Preview:
    def __init__(self, data, *, story=False):
        self.__dict__.update(data)
        self.format = Article.STORY if story else Article.ARTICLE
        self.reading_minutes = data.get("minutes", 1)
        self.published_at = None
        self.image = None
        self.author_name = data.get("author", "HouseThat Editorial")
        self.author_role = data.get("author_role", "HouseThat Content Expert")
        self.tags = data.get("tags", "")
        self.excerpt = data.get("excerpt", "")
        self.body = data.get("body", f"<h2 id=\"overview\">Overview</h2><p>{data.get('excerpt', data.get('title', ''))}</p>")
        self.featured = data.get("featured", False)
        self.slide_count = data.get("slides", 0)
        self.design_slides = data.get("slides", 0)
        self.url = reverse("web_story" if story else "article_detail", kwargs={"slug": self.slug})

    def get_absolute_url(self):
        return self.url


def design_insights(category="", query=""):
    items = DESIGN_ARTICLES
    if category:
        items = [item for item in items if category_slug(item["category"]) == category]
    if query:
        needle = query.lower()
        items = [item for item in items if needle in item["title"].lower() or needle in item["excerpt"].lower()]
    return [decorate(_Preview(item), design=True) for item in items]


def design_stories(category="", query=""):
    items = DESIGN_STORIES
    if category:
        items = [item for item in items if category_slug(item["category"]) == category]
    if query:
        needle = query.lower()
        items = [item for item in items if needle in item["title"].lower()]
    return [decorate(_Preview(item, story=True), design=True) for item in items]


def design_article(slug):
    for item in DESIGN_ARTICLES:
        if item["slug"] == slug:
            card = decorate(_Preview(item), design=True)
            card["related"] = design_insights()[4:7]
            return card
    return None


def design_story(slug):
    for item in DESIGN_STORIES:
        if item["slug"] == slug:
            preview = _Preview(item, story=True)
            card = decorate(preview, design=True)
            card["slides_data"] = [
                {"title": item["title"], "text": item.get("excerpt", item["title"]), "static_image": item["static_image"]}
                for _ in range(max(1, item.get("slides", 5)))
            ]
            return card
    return None
