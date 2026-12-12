import json

from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.feedgenerator import Rss201rev2Feed
from django.views.decorators.http import require_GET

from . import insights_data
from .cms_sync import public_section
from .forms import NewsletterForm
from .models import Article, ArticleSlugRedirect, NewsletterSubscriber, Project, SiteSetting, StorySlide
from .sanitize import article_headings


def _email_configured():
    backend = getattr(settings, "EMAIL_BACKEND", "")
    if "console" in backend or "dummy" in backend or "locmem" in backend:
        return False
    if "smtp" in backend and not getattr(settings, "EMAIL_HOST_USER", ""):
        return False
    return True


def _toc(html):
    return article_headings(html)


def _card(article):
    data = insights_data.decorate(article)
    data["slides"] = getattr(article, "slide_total", None) or article.slides.count()
    data["toc"] = _toc(article.body)
    return data


def _insight_nav_categories():
    from .insight_categories import enabled_nav_categories

    legacy_icons = {slug: icon for slug, _label, icon in insights_data.INSIGHT_CATEGORIES}
    chips = [("", "All", "all")]
    for cat in enabled_nav_categories():
        if cat.kind == "story":
            continue
        icon = (cat.nav_icon or "").strip() or legacy_icons.get(cat.slug, "review")
        chips.append((cat.slug, cat.name, icon))
    return chips or insights_data.INSIGHT_CATEGORIES


def _insights_listing(request, *, category_slug="", insight_category=None):
    from .insight_categories import filter_articles_for_slug
    from .models import InsightCategory, SiteSection

    InsightCategory.ensure_defaults()
    SiteSection.ensure_defaults()
    published = insights_data.insight_queryset()
    category = (category_slug or request.GET.get("category") or "").strip()
    query = (request.GET.get("q") or "").strip()
    if insight_category is None and category:
        insight_category = InsightCategory.objects.filter(slug=category, is_enabled=True).first()
    if insight_category and insight_category.kind == InsightCategory.KIND_STORY:
        return redirect("web_stories")
    if insight_category and insight_category.kind == InsightCategory.KIND_ALL:
        category = ""
        insight_category = InsightCategory.objects.filter(slug="all").first()
    qs = published
    if category:
        qs = filter_articles_for_slug(published, category)
    if query:
        qs = qs.filter(title__icontains=query) | qs.filter(excerpt__icontains=query) | qs.filter(body__icontains=query)
        qs = qs.distinct()
    cards = [_card(article) for article in qs]
    featured = [card for card in cards if card["featured"]] or cards[:4]
    hero = featured[0] if featured else None
    side_stories = featured[1:4] if len(featured) > 1 else cards[1:4]
    used = {card["slug"] for card in ([hero] if hero else []) + side_stories}
    latest = [card for card in cards if card["slug"] not in used] or cards[4:]
    page = Paginator(latest, 8).get_page(request.GET.get("page"))

    # Prefer category-row chrome; fall back to legacy SiteSection bands for market/case/main.
    if category == "market-updates":
        page_cms = public_section("insights_market", "insights_hero")
        band = "insights_market"
    elif category == "case-study":
        page_cms = public_section("insights_case", "insights_hero")
        band = "insights_case"
    else:
        page_cms = public_section("insights_hero")
        band = "insights"
    if insight_category and category:
        from types import SimpleNamespace

        fallback_image = getattr(page_cms, "image", None) if page_cms else None
        cat_image = (
            insight_category.hero_image
            if getattr(insight_category.hero_image, "name", "")
            else fallback_image
        )
        # Category CRM hero_* is primary; SiteSection fills gaps (and website CMS
        # banner saves sync into InsightCategory so both editors stay aligned).
        section_title = (getattr(page_cms, "title", "") or "").strip() if page_cms else ""
        section_body = (getattr(page_cms, "body", "") or "").strip() if page_cms else ""
        page_cms = SimpleNamespace(
            title=(insight_category.hero_title or "").strip() or section_title or insight_category.name,
            body=(insight_category.hero_subtitle or "").strip() or section_body,
            image=cat_image,
        )

    insights_chrome = {
        "featured": public_section(f"{band}_featured", "insights_featured"),
        "latest": public_section(f"{band}_latest", "insights_latest"),
        "newsletter": public_section(f"{band}_newsletter", "insights_newsletter"),
    }
    if category:
        canonical = request.build_absolute_uri(reverse("insights_category", kwargs={"slug": category}))
    else:
        canonical = request.build_absolute_uri(reverse("insights"))
    from .schema import collection_page_graph, dumps_ld

    hub_name = (insight_category.name if insight_category else "") or "Insights"
    hub_desc = (
        (insight_category.seo_description if insight_category else "")
        or "Guides, market updates, and buyer tips from HouseThat Realtors."
    )
    insight_items = []
    for card in getattr(page, "object_list", []) or []:
        if isinstance(card, dict):
            title = (card.get("title") or "").strip()
            url = (card.get("url") or "").strip()
            if title and url:
                if url.startswith("/"):
                    url = request.build_absolute_uri(url)
                insight_items.append((title, url))
            continue
        try:
            insight_items.append(
                (card.title, request.build_absolute_uri(card.get_absolute_url()))
            )
        except Exception:
            continue
    crumbs = [
        ("Home", request.build_absolute_uri(reverse("home"))),
        ("Insights", request.build_absolute_uri(reverse("insights"))),
    ]
    if category and insight_category and getattr(insight_category, "kind", "") != "all":
        crumbs.append((hub_name, None))
    else:
        crumbs[-1] = ("Insights", None)
        hub_name = "Insights"
    insights_graph = collection_page_graph(
        request,
        name=hub_name,
        canonical_url=canonical,
        description=hub_desc,
        crumbs=crumbs,
        items=insight_items,
    )
    return render(request, "realty/insights.html", {
        "design_mode": False,
        "categories": _insight_nav_categories(),
        "active_category": category,
        "insight_category": insight_category,
        "query": query,
        "hero": hero,
        "side_stories": side_stories,
        "page": page,
        "page_cms": page_cms,
        "insights_chrome": insights_chrome,
        "email_configured": _email_configured(),
        "canonical_url": canonical,
        "seo_title": (insight_category.seo_title if insight_category else "") or "",
        "seo_description": (insight_category.seo_description if insight_category else "") or "",
        "page_json_ld": dumps_ld(insights_graph) if insights_graph else "",
    })


def insights(request):
    category = (request.GET.get("category") or "").strip()
    if category:
        # Keep legacy query URLs working; prefer pretty category routes when linked from cards.
        from .models import InsightCategory

        InsightCategory.ensure_defaults()
        if InsightCategory.objects.filter(slug=category, is_enabled=True).exists():
            return _insights_listing(request, category_slug=category)
    return _insights_listing(request)


def insights_category(request, slug):
    from .models import InsightCategory

    InsightCategory.ensure_defaults()
    from .slugs import get_slug_object

    cat = get_slug_object(
        request, InsightCategory.objects.filter(is_enabled=True), slug, viewname="insights_category"
    )
    if isinstance(cat, HttpResponse):
        return cat
    if cat.kind == InsightCategory.KIND_STORY:
        return redirect("web_stories")
    if cat.kind == InsightCategory.KIND_ALL or slug == "all":
        return redirect("insights")
    return _insights_listing(request, category_slug=slug, insight_category=cat)


def article_json_ld(request, article, card, canonical_url):
    from .schema import absolute_media, article_nodes, rich_snippet_graph

    image = ""
    if article.og_image:
        image = absolute_media(request, article.og_image)
    elif article.image:
        image = absolute_media(request, article.image)
    ai_block = article.public_ai_block() or {}
    faqs = ai_block.get("faqs") or []
    nodes = article_nodes(
        request,
        article,
        canonical_url=canonical_url,
        image_url=image,
        faqs=faqs,
    )
    return rich_snippet_graph(nodes) or {"@context": "https://schema.org", "@graph": nodes}


def article_detail(request, slug):
    published = insights_data.insight_queryset()
    article = published.filter(slug=slug).first()
    preview = request.GET.get("preview") == "1" and request.user.is_staff and request.user.has_perm("realty.view_article")
    if article is None:
        from .slugs import fetch_slug

        match, legacy = fetch_slug(published, slug)
        if match is not None and legacy:
            return redirect(match.get_absolute_url(), permanent=True)
    if article is None:
        alias = ArticleSlugRedirect.objects.filter(old_slug=slug).select_related("article").first()
        if alias:
            target = alias.article
            live = published.filter(pk=target.pk).exists()
            if live:
                return redirect(target.get_absolute_url(), permanent=True)
            if preview:
                article = target
    if article is None and preview:
        article = Article.objects.exclude(format=Article.STORY).exclude(category="Web Stories").filter(slug=slug).first()
    if not article:
        raise Http404()
    preview = preview and not article.published
    card = _card(article)
    related = [_card(item) for item in published.exclude(pk=article.pk)[:3]]
    related_projects = []
    if article.related_project_id:
        primary = Project.objects.public().filter(pk=article.related_project_id).first()
        if primary:
            related_projects.append(primary)
    related_projects.extend(list(article.related_projects.public()))
    seen = set()
    unique_projects = []
    for project in related_projects:
        if project.pk in seen:
            continue
        seen.add(project.pk)
        unique_projects.append(project)
    related_locations = list(article.related_locations.all()[:6])
    related_builders = list(article.related_builders.public()[:6])
    sources = [line.strip() for line in (article.source_references or "").splitlines() if line.strip()]
    canonical_url = article.canonical_url or card.get("canonical") or request.build_absolute_uri(request.path)
    noindex = preview or not article.robots_index
    return render(request, "realty/article_detail.html", {
        "article": article,
        "card": card,
        "related": related,
        "related_projects": unique_projects[:6],
        "related_locations": related_locations,
        "related_builders": related_builders,
        "source_links": sources,
        "preview": preview,
        "noindex": noindex,
        "ai_block": article.public_ai_block(),
        "json_ld": json.dumps(article_json_ld(request, article, card, canonical_url), ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e"),
        "design_mode": False,
        "canonical_url": canonical_url,
        "email_configured": _email_configured(),
    })


def web_stories(request):
    published = (
        insights_data.story_queryset()
        .annotate(slide_total=Count("slides"))
        .order_by("-published_at", "-id")
    )
    category = (request.GET.get("category") or "").strip()
    query = (request.GET.get("q") or "").strip()

    count_base = published
    if query:
        count_base = count_base.filter(
            Q(title__icontains=query) | Q(excerpt__icontains=query)
        ).distinct()

    category_tabs = []
    for slug, label in insights_data.STORY_CATEGORIES:
        if slug:
            tab_count = insights_data.filter_by_category(count_base, slug).count()
        else:
            tab_count = count_base.count()
        category_tabs.append({"slug": slug, "label": label, "count": tab_count})

    filtered = published
    if category:
        filtered = insights_data.filter_by_category(filtered, category)
    if query:
        filtered = filtered.filter(
            Q(title__icontains=query) | Q(excerpt__icontains=query)
        ).distinct()

    page_obj = Paginator(filtered, 12).get_page(request.GET.get("page"))
    stories = [_card(article) for article in page_obj.object_list]
    story_count = page_obj.paginator.count
    page_range = page_obj.paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1)

    from .schema import collection_page_graph, dumps_ld

    stories_canonical = request.build_absolute_uri(reverse("web_stories"))
    story_items = []
    for card in stories[:24]:
        title = card.get("title") or ""
        url = card.get("url") or ""
        if title and url:
            if url.startswith("/"):
                url = request.build_absolute_uri(url)
            story_items.append((title, url))
    stories_graph = collection_page_graph(
        request,
        name="Web Stories",
        canonical_url=stories_canonical,
        description="Visual property and market stories.",
        crumbs=[
            ("Home", request.build_absolute_uri(reverse("home"))),
            ("Web Stories", None),
        ],
        items=story_items,
    )
    active_label = "All Stories"
    for slug, label in insights_data.STORY_CATEGORIES:
        if slug == category:
            active_label = label
            break
    return render(request, "realty/web_stories.html", {
        "design_mode": False,
        "category_tabs": category_tabs,
        "active_category": category,
        "active_label": active_label,
        "query": query,
        "stories": stories,
        "story_count": story_count,
        "page_obj": page_obj,
        "page_range": page_range,
        "page_cms": public_section("stories_hero", "insights_hero"),
        "canonical_url": stories_canonical,
        "page_json_ld": dumps_ld(stories_graph) if stories_graph else "",
    })


def web_story(request, slug):
    published = insights_data.story_queryset().prefetch_related(
        Prefetch("slides", queryset=StorySlide.objects.all())
    )
    article = published.filter(slug=slug).first()
    preview = request.GET.get("preview") == "1" and request.user.is_staff and request.user.has_perm("realty.view_article")
    if article is None:
        from .slugs import fetch_slug

        match, legacy = fetch_slug(published, slug)
        if match is not None and legacy:
            return redirect(match.get_absolute_url(), permanent=True)
    if article is None and preview:
        article = Article.objects.filter(Q(format=Article.STORY) | Q(category="Web Stories"), slug=slug).first()
    if article:
        slides = [
            {
                "title": slide.heading or article.title,
                "text": slide.text,
                "image": slide.image,
                "video": slide.video.url if slide.video else "",
                "static_image": "",
            }
            for slide in article.slides.all()
        ]
        if not slides:
            slides = [{"title": article.title, "text": article.excerpt, "image": article.image, "video": "", "static_image": ""}]
        card = _card(article)
        card["slides_data"] = slides
        preview = preview and not article.published
    else:
        raise Http404()
    canonical_url = request.build_absolute_uri(request.path)
    from .schema import dumps_ld, rich_snippet_graph, web_story_nodes

    story_graph = rich_snippet_graph(
        web_story_nodes(request, article, card.get("slides_data") or [], canonical_url=canonical_url)
    )
    return render(request, "realty/web_story.html", {
        "article": article,
        "card": card,
        "preview": preview,
        "design_mode": False,
        "canonical_url": canonical_url,
        "json_ld": dumps_ld(story_graph) if story_graph else "",
    })


@require_GET
def insights_feed(request):
    feed = Rss201rev2Feed(
        title="HouseThat Insights",
        link=request.build_absolute_uri(reverse("insights")),
        description="Published market notes, sector guides and buying advice from HouseThat Realtors.",
    )
    for article in insights_data.insight_queryset()[:20]:
        feed.add_item(
            title=article.title,
            link=request.build_absolute_uri(article.get_absolute_url()),
            description=article.excerpt,
            unique_id=article.slug,
        )
    return HttpResponse(feed.writeString("utf-8"), content_type="application/rss+xml")


@require_GET
def newsletter_unsubscribe(request, token):
    subscriber = get_object_or_404(NewsletterSubscriber, unsubscribe_token=token)
    subscriber.is_active = False
    subscriber.save(update_fields=["is_active", "updated_at"])
    messages.success(request, "You have been unsubscribed from HouseThat email updates.")
    return redirect("insights")
