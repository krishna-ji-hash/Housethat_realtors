"""Public helpers for CRM-managed insight categories and homepage cards."""

from django.urls import reverse

from .models import Article, HomeInsightCard, InsightCategory


def enabled_nav_categories(*, include_all=False):
    InsightCategory.ensure_defaults()
    qs = InsightCategory.objects.filter(is_enabled=True, show_in_nav=True).exclude(kind=InsightCategory.KIND_ALL)
    if include_all:
        return InsightCategory.objects.filter(is_enabled=True).order_by("display_order", "name")
    return qs


def nav_chip_tuples():
    """[(slug, label), ...] for insights filter chips, with All first."""
    chips = [("", "All")]
    for cat in enabled_nav_categories():
        if cat.kind == InsightCategory.KIND_STORY:
            continue
        chips.append((cat.slug, cat.name))
    return chips


def get_category(slug):
    if not slug:
        return InsightCategory.objects.filter(slug="all").first()
    return InsightCategory.objects.filter(slug=slug, is_enabled=True).first()


def category_list_url(slug):
    if not slug:
        return reverse("insights")
    if slug == "web-stories":
        return reverse("web_stories")
    return reverse("insights_category", kwargs={"slug": slug})


def filter_articles_for_slug(qs, slug):
    if not slug:
        return qs
    cat = get_category(slug)
    if cat:
        return Article.objects.for_category(cat)
    # Legacy fallback via insights_data maps
    from . import insights_data

    return insights_data.filter_by_category(qs, slug)


# Static cover photos when a homepage card has no CRM upload yet.
HOME_CARD_STATIC_IMAGES = {
    "market-updates": "realty/img/launch-towers-evening.webp",
    "sector-guide": "realty/img/loc-noida.webp",
    "investment-guide": "realty/img/cta-architecture.webp",
    "web-stories": "realty/img/cta-family-terrace.webp",
}
HOME_CARD_STATIC_BY_ORDER = (
    "realty/img/launch-towers-evening.webp",
    "realty/img/loc-noida.webp",
    "realty/img/cta-architecture.webp",
    "realty/img/cta-family-terrace.webp",
)


def homepage_insight_cards():
    HomeInsightCard.ensure_defaults()
    cards = []
    for index, card in enumerate(
        HomeInsightCard.objects.filter(is_enabled=True).select_related("category")
    ):
        slug = card.category.slug if card.category_id else ""
        static_image = HOME_CARD_STATIC_IMAGES.get(slug)
        if not static_image and index < len(HOME_CARD_STATIC_BY_ORDER):
            static_image = HOME_CARD_STATIC_BY_ORDER[index]
        cards.append(
            {
                "pk": card.pk,
                "label": card.resolved_label(),
                "title": card.title or card.resolved_label(),
                "description": card.description
                or "Published guides and notes from the HouseThat desk.",
                "cta_label": card.cta_label or "Explore →",
                "url": card.resolved_url(),
                "image": card.image if getattr(card.image, "name", "") else None,
                "static_image": static_image,
                "image_alt": card.image_alt or card.title or card.resolved_label(),
                "tone": index % 4,
            }
        )
    return cards
