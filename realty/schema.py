"""Coordinated JSON-LD builders.

Rules:
- Organization and WebSite are emitted once globally with stable @id values.
- Page schemas reference those @ids — they never re-emit a full Organization.
- Manual custom_schema_json replaces the auto entity node only; breadcrumbs / FAQ
  stay automatic unless the custom JSON already includes those types.
- SiteNavigationElement + SearchAction are emitted globally so Google can surface
  sitelinks and the sitelinks search box under the brand SERP result.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlencode, urljoin

from django.urls import reverse

from .models import SiteSetting

# Primary destinations mirrored from header nav — sitelink / SiteNavigationElement candidates.
_SITELINK_SPECS: list[tuple[str, str, dict[str, str]]] = [
    ("Buy Properties", "listing", {"category": "buy"}),
    ("Commercial Properties", "listing", {"category": "commercial"}),
    ("Luxury Residencies", "listing", {"segment": "residential"}),
    ("New Launch", "listing", {"possession": "new"}),
    ("Pre Launch", "listing", {"possession": "pre"}),
    ("Ready to Move", "listing", {"possession": "ready"}),
    ("Insights", "insights", {}),
    ("Web Stories", "web_stories", {}),
    ("Builders", "builders", {}),
    ("Compare Properties", "compare", {}),
    ("About Us", "about_us", {}),
    ("Contact Us", "contact_us", {}),
]


def origin(request) -> str:
    return f"{request.scheme}://{request.get_host()}"


def organization_id(request, site: SiteSetting | None = None) -> str:
    site = site or SiteSetting.load()
    return site.resolved_entity_id(request)


def website_id(request, site: SiteSetting | None = None) -> str:
    site = site or SiteSetting.load()
    base = (site.resolved_website_url(request) or origin(request) + "/").rstrip("/")
    return f"{base}/#website"


def sitelinks_id(request, site: SiteSetting | None = None) -> str:
    base = (website_id(request, site) or "").rsplit("#", 1)[0].rstrip("/")
    return f"{base}/#sitelinks"


def service_id(request, slug: str = "advisory", site: SiteSetting | None = None) -> str:
    base = (organization_id(request, site) or "").rsplit("#", 1)[0].rstrip("/")
    return f"{base}/#service-{slug}"


def dumps_ld(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")


def _site(site: SiteSetting | None = None) -> SiteSetting:
    return site or SiteSetting.load()


def _absolute_route(request, name: str, query: dict[str, str] | None = None) -> str:
    url = request.build_absolute_uri(reverse(name))
    if query:
        url = f"{url}?{urlencode(query)}"
    return url


def sitelink_destinations(request) -> list[dict[str, str]]:
    """Named primary destinations for SERP sitelinks and SiteNavigationElement."""
    rows: list[dict[str, str]] = []
    for name, route, query in _SITELINK_SPECS:
        try:
            url = _absolute_route(request, route, query or None)
        except Exception:
            continue
        rows.append({"name": name, "url": url})
    return rows


def site_navigation_node(request, site: SiteSetting | None = None) -> dict | None:
    destinations = sitelink_destinations(request)
    if not destinations:
        return None
    return {
        "@type": "ItemList",
        "@id": sitelinks_id(request, site),
        "name": "Primary site navigation",
        "numberOfItems": len(destinations),
        "itemListOrder": "https://schema.org/ItemListOrderAscending",
        "itemListElement": [
            {
                "@type": "SiteNavigationElement",
                "position": index,
                "name": row["name"],
                "url": row["url"],
            }
            for index, row in enumerate(destinations, start=1)
        ],
    }


def organization_node(request, site: SiteSetting | None = None) -> dict:
    site = _site(site)
    biz_type = (site.business_type or "RealEstateAgent").strip()
    types = ["Organization"]
    if biz_type and biz_type != "Organization" and biz_type not in types:
        types.append(biz_type)
    node: dict[str, Any] = {
        "@type": types if len(types) > 1 else types[0],
        "@id": organization_id(request, site),
        "name": site.resolved_business_name(),
        "url": site.resolved_website_url(request) or (origin(request) + "/"),
        "inLanguage": site.resolved_website_language(),
    }
    description = site.resolved_website_description()
    if description:
        node["description"] = description
    if site.phone:
        node["telephone"] = site.phone.strip()
    if site.email:
        node["email"] = site.email.strip()
    if site.address:
        node["address"] = {
            "@type": "PostalAddress",
            "streetAddress": site.address.strip(),
            "addressCountry": "IN",
        }
    same_as = [url for _, _, url in site.social_links]
    if same_as:
        node["sameAs"] = same_as
    logo = site.resolved_logo_url(request)
    if logo:
        node["logo"] = logo
        node["image"] = logo
    return node


def website_node(request, site: SiteSetting | None = None) -> dict:
    site = _site(site)
    site_url = site.resolved_website_url(request) or (origin(request) + "/")
    # Google sitelinks search box: SearchAction with {search_term_string} placeholder.
    search_url = site_url.rstrip("/") + reverse("listing") + "?q={search_term_string}"
    destinations = sitelink_destinations(request)
    node: dict[str, Any] = {
        "@type": "WebSite",
        "@id": website_id(request, site),
        "url": site_url,
        "name": site.resolved_website_name(),
        "description": site.resolved_website_description() or None,
        "inLanguage": site.resolved_website_language(),
        "publisher": {"@id": organization_id(request, site)},
        "potentialAction": {
            "@type": "SearchAction",
            "target": {
                "@type": "EntryPoint",
                "urlTemplate": search_url,
            },
            "query-input": "required name=search_term_string",
        },
    }
    if destinations:
        node["hasPart"] = [
            {"@type": "WebPage", "name": row["name"], "url": row["url"]} for row in destinations
        ]
        node["mainEntity"] = {"@id": sitelinks_id(request, site)}
    if node.get("description") is None:
        node.pop("description", None)
    return node


def service_nodes(request, site: SiteSetting | None = None) -> list[dict]:
    """Automatic Service schema from global business settings (no per-page fill)."""
    site = _site(site)
    name = site.resolved_business_name()
    return [
        {
            "@type": "Service",
            "@id": service_id(request, "advisory", site),
            "name": "Property advisory",
            "serviceType": "Real estate brokerage",
            "provider": {"@id": organization_id(request, site)},
            "areaServed": {"@type": "Country", "name": "India"},
            "description": f"Guided property search and site visits with {name}.",
        },
        {
            "@type": "Service",
            "@id": service_id(request, "site-visit", site),
            "name": "Site visit scheduling",
            "serviceType": "Property tour",
            "provider": {"@id": organization_id(request, site)},
            "areaServed": {"@type": "Country", "name": "India"},
        },
    ]


def global_graph(request, site: SiteSetting | None = None) -> dict | None:
    site = _site(site)
    graph = []
    if site.organization_schema_enabled:
        graph.append(organization_node(request, site))
    if site.website_schema_enabled:
        graph.append(website_node(request, site))
        nav = site_navigation_node(request, site)
        if nav:
            graph.append(nav)
    if site.organization_schema_enabled:
        graph.extend(service_nodes(request, site))
    if not graph:
        return None
    return {"@context": "https://schema.org", "@graph": graph}


def breadcrumb_list(items: list[tuple[str, str | None]]) -> dict:
    """items: list of (name, absolute_url_or_None for current page)."""
    elements = []
    for index, (name, url) in enumerate(items, start=1):
        entry: dict[str, Any] = {"@type": "ListItem", "position": index, "name": name}
        if url:
            entry["item"] = url
        elements.append(entry)
    return {"@type": "BreadcrumbList", "itemListElement": elements}


def _custom_types(raw: str) -> set[str]:
    text = (raw or "").strip()
    if not text:
        return set()
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return set()
    nodes = parsed if isinstance(parsed, list) else [parsed]
    if isinstance(parsed, dict) and "@graph" in parsed:
        nodes = parsed["@graph"]
    types: set[str] = set()
    for node in nodes:
        if not isinstance(node, dict):
            continue
        value = node.get("@type")
        if isinstance(value, list):
            types.update(str(v) for v in value)
        elif value:
            types.add(str(value))
    return types


def _photo_url(request, photo) -> str:
    if not photo:
        return ""
    if isinstance(photo, dict):
        return absolute_media(request, photo.get("image"))
    return absolute_media(request, getattr(photo, "image", None))


def _photo_label(photo, fallback: str = "") -> str:
    if isinstance(photo, dict):
        return (photo.get("alt") or photo.get("caption") or photo.get("category_label") or fallback or "").strip()
    return (
        getattr(photo, "alt_text", "")
        or getattr(photo, "caption", "")
        or fallback
        or ""
    ).strip()


def image_objects(request, photos, *, limit: int = 12, fallback_name: str = "") -> list[dict]:
    """Automatic ImageObject nodes from gallery / cover photos."""
    nodes: list[dict] = []
    seen: set[str] = set()
    for photo in list(photos or [])[:limit]:
        url = _photo_url(request, photo)
        if not url or url in seen:
            continue
        seen.add(url)
        label = _photo_label(photo, fallback_name)
        node: dict[str, Any] = {"@type": "ImageObject", "contentUrl": url, "url": url}
        if label:
            node["name"] = label
            node["caption"] = label
        nodes.append(node)
    return nodes


def image_gallery_node(request, photos, *, canonical_url: str, name: str, limit: int = 12) -> dict | None:
    media = image_objects(request, photos, limit=limit, fallback_name=name)
    if len(media) < 2:
        return None
    return {
        "@type": "ImageGallery",
        "@id": f"{canonical_url}#gallery",
        "name": f"{name} photos",
        "url": f"{canonical_url}#gallery",
        "isPartOf": {"@id": f"{canonical_url}#listing"} if canonical_url else {"@id": website_id(request)},
        "associatedMedia": media,
    }


def video_object(
    *,
    name: str,
    description: str = "",
    content_url: str = "",
    embed_url: str = "",
    thumbnail_url: str = "",
    upload_date: str = "",
    canonical_url: str = "",
) -> dict | None:
    """Automatic VideoObject for YouTube/Vimeo walkthroughs or story slide videos."""
    content_url = (content_url or "").strip()
    embed_url = (embed_url or "").strip()
    if not content_url and not embed_url:
        return None
    node: dict[str, Any] = {
        "@type": "VideoObject",
        "name": name or "Video",
        "url": canonical_url or content_url or embed_url,
    }
    if description:
        node["description"] = description
    if content_url:
        node["contentUrl"] = content_url
    if embed_url:
        node["embedUrl"] = embed_url
    if thumbnail_url:
        node["thumbnailUrl"] = [thumbnail_url]
    if upload_date:
        node["uploadDate"] = upload_date
    if canonical_url:
        node["@id"] = f"{canonical_url}#video"
    return node


def project_graph(
    request,
    project,
    *,
    canonical_url: str,
    image_url: str = "",
    photos=None,
    video_url: str = "",
    video_embed_url: str = "",
) -> dict | None:
    """Auto residence + images + video + breadcrumb. Skips entity if custom JSON covers it."""
    custom_types = _custom_types(getattr(project, "custom_schema_json", "") or "")
    nodes: list[dict] = []
    photo_list = list(photos or [])
    gallery_images = image_objects(request, photo_list, limit=12, fallback_name=project.name)
    primary_image = image_url or (gallery_images[0]["contentUrl"] if gallery_images else "")

    if not custom_types.intersection({"Product", "Residence", "Apartment", "House", "RealEstateListing", "SingleFamilyResidence"}):
        if not (project.resolved_schema_json() or "").strip():
            entity: dict[str, Any] = {
                "@type": project.resolved_schema_type(),
                "@id": f"{canonical_url}#listing",
                "name": project.resolved_h1(),
                "url": canonical_url,
                "isPartOf": {"@id": website_id(request)},
                "provider": {"@id": organization_id(request)},
            }
            description = (getattr(project, "short_description", "") or "").strip()
            if not description and getattr(project, "description", None):
                description = str(project.description).strip()[:300]
            if description:
                entity["description"] = description
            if getattr(project, "location_id", None):
                loc = project.location
                entity["address"] = {
                    "@type": "PostalAddress",
                    "addressLocality": loc.name,
                    "addressRegion": loc.city,
                    "addressCountry": (loc.country or "India"),
                }
            if gallery_images:
                entity["image"] = [item["contentUrl"] for item in gallery_images]
            elif primary_image:
                entity["image"] = primary_image
            if project.has_coordinates:
                entity["geo"] = {
                    "@type": "GeoCoordinates",
                    "latitude": float(project.latitude),
                    "longitude": float(project.longitude),
                }
            nodes.append(entity)

    if "ImageGallery" not in custom_types:
        gallery = image_gallery_node(
            request, photo_list, canonical_url=canonical_url, name=project.name, limit=12
        )
        if gallery:
            nodes.append(gallery)

    if "VideoObject" not in custom_types:
        upload = ""
        if getattr(project, "updated_at", None):
            upload = project.updated_at.date().isoformat()
        video = video_object(
            name=f"{project.name} walkthrough",
            description=(getattr(project, "short_description", "") or project.name),
            content_url=video_url or getattr(project, "video_url", "") or "",
            embed_url=video_embed_url or getattr(project, "video_embed_url", "") or "",
            thumbnail_url=primary_image,
            upload_date=upload,
            canonical_url=canonical_url,
        )
        if video:
            nodes.append(video)

    if "BreadcrumbList" not in custom_types:
        host = origin(request)
        crumbs = [
            ("Home", host + reverse("home")),
            (project.get_category_display(), host + reverse("listing") + f"?category={project.category}"),
        ]
        if getattr(project, "location_id", None):
            crumbs.append((project.location.city, host + reverse("listing") + f"?city={project.location.city}"))
            crumbs.append((project.resolved_breadcrumb_parent(), host + project.location.get_absolute_url()))
        crumbs.append((project.resolved_breadcrumb_title(), None))
        nodes.append(breadcrumb_list(crumbs))

    if not nodes:
        return None
    return {"@context": "https://schema.org", "@graph": nodes}


def faq_graph(faqs) -> dict | None:
    items = []
    for faq in list(faqs or []):
        if isinstance(faq, dict):
            question = (faq.get("question") or faq.get("name") or "").strip()
            answer = (faq.get("answer") or faq.get("text") or "").strip()
        else:
            question = (getattr(faq, "question", "") or "").strip()
            answer = (getattr(faq, "answer", "") or "").strip()
        if question and answer:
            items.append((question, answer))
    if not items:
        return None
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": question,
                "acceptedAnswer": {"@type": "Answer", "text": answer},
            }
            for question, answer in items
        ],
    }


def article_nodes(
    request,
    article,
    *,
    canonical_url: str,
    image_url: str = "",
    faqs=None,
) -> list[dict]:
    node: dict[str, Any] = {
        "@type": "BlogPosting",
        "@id": f"{canonical_url}#article",
        "headline": article.seo_title or article.title,
        "description": article.seo_description or article.excerpt,
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_url},
        "url": canonical_url,
        "isPartOf": {"@id": website_id(request)},
        "publisher": {"@id": organization_id(request)},
        "dateModified": article.updated_at.date().isoformat(),
        "inLanguage": "en-IN",
    }
    if article.author_name:
        node["author"] = {"@type": "Person", "name": article.author_name}
    else:
        node["author"] = {"@id": organization_id(request)}
    if article.published_at:
        node["datePublished"] = article.published_at.isoformat()
    if image_url:
        node["image"] = [image_url]
    crumbs = breadcrumb_list(
        [
            ("Home", request.build_absolute_uri(reverse("home"))),
            ("Insights", request.build_absolute_uri(reverse("insights"))),
            (article.title, None),
        ]
    )
    nodes = [node, crumbs]
    faq = faq_graph(faqs)
    if faq:
        faq.pop("@context", None)
        nodes.append(faq)
    return nodes


def web_story_nodes(request, article, slides, *, canonical_url: str) -> list[dict]:
    """Automatic rich snippet for Web Stories: Article + images + any slide videos."""
    image_urls: list[str] = []
    video_nodes: list[dict] = []
    for index, slide in enumerate(list(slides or []), start=1):
        image = slide.get("image") if isinstance(slide, dict) else getattr(slide, "image", None)
        video = ""
        if isinstance(slide, dict):
            video = (slide.get("video") or "").strip()
            title = (slide.get("title") or article.title or f"Slide {index}").strip()
            text = (slide.get("text") or "").strip()
        else:
            video_field = getattr(slide, "video", None)
            try:
                video = video_field.url if video_field else ""
            except ValueError:
                video = ""
            title = (getattr(slide, "heading", "") or article.title or f"Slide {index}").strip()
            text = (getattr(slide, "text", "") or "").strip()
        img_url = absolute_media(request, image) if image else ""
        if not img_url and isinstance(slide, dict) and slide.get("static_image"):
            img_url = request.build_absolute_uri("/static/" + str(slide["static_image"]).lstrip("/"))
        if img_url and img_url not in image_urls:
            image_urls.append(img_url)
        if video:
            if video.startswith("/"):
                video = request.build_absolute_uri(video)
            clip = video_object(
                name=title,
                description=text or article.excerpt or article.title,
                content_url=video,
                thumbnail_url=img_url or (image_urls[0] if image_urls else ""),
                upload_date=article.updated_at.date().isoformat() if getattr(article, "updated_at", None) else "",
                canonical_url=f"{canonical_url}#slide-{index}",
            )
            if clip:
                video_nodes.append(clip)

    cover = absolute_media(request, getattr(article, "og_image", None) or getattr(article, "image", None))
    if cover and cover not in image_urls:
        image_urls.insert(0, cover)

    node: dict[str, Any] = {
        "@type": "Article",
        "@id": f"{canonical_url}#story",
        "headline": article.seo_title or article.title,
        "description": article.seo_description or article.excerpt or article.title,
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_url},
        "url": canonical_url,
        "isPartOf": {"@id": website_id(request)},
        "publisher": {"@id": organization_id(request)},
        "dateModified": article.updated_at.date().isoformat(),
        "inLanguage": "en-IN",
        "articleSection": "Web Stories",
    }
    if article.author_name:
        node["author"] = {"@type": "Person", "name": article.author_name}
    else:
        node["author"] = {"@id": organization_id(request)}
    if article.published_at:
        node["datePublished"] = article.published_at.isoformat()
    if image_urls:
        node["image"] = image_urls

    crumbs = breadcrumb_list(
        [
            ("Home", request.build_absolute_uri(reverse("home"))),
            ("Web Stories", request.build_absolute_uri(reverse("web_stories"))),
            (article.title, None),
        ]
    )
    nodes: list[dict] = [node, crumbs]
    if len(image_urls) >= 2:
        nodes.append(
            {
                "@type": "ImageGallery",
                "@id": f"{canonical_url}#slides",
                "name": f"{article.title} slides",
                "url": canonical_url,
                "associatedMedia": [
                    {"@type": "ImageObject", "contentUrl": url, "url": url, "name": f"{article.title} slide {i}"}
                    for i, url in enumerate(image_urls, start=1)
                ],
            }
        )
    nodes.extend(video_nodes)
    return nodes


def rich_snippet_graph(nodes: list[dict]) -> dict | None:
    cleaned = [node for node in nodes if node]
    if not cleaned:
        return None
    return {"@context": "https://schema.org", "@graph": cleaned}


def item_list_node(
    items: list[tuple[str, str]],
    *,
    list_id: str,
    name: str,
) -> dict | None:
    cleaned = [(title.strip(), url.strip()) for title, url in items if title and url]
    if not cleaned:
        return None
    return {
        "@type": "ItemList",
        "@id": list_id,
        "name": name,
        "numberOfItems": len(cleaned),
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": index,
                "name": title,
                "url": url,
            }
            for index, (title, url) in enumerate(cleaned, start=1)
        ],
    }


def collection_page_graph(
    request,
    *,
    name: str,
    canonical_url: str,
    description: str = "",
    crumbs: list[tuple[str, str | None]] | None = None,
    items: list[tuple[str, str]] | None = None,
    page_type: str = "CollectionPage",
) -> dict | None:
    """Automatic CollectionPage + ItemList + BreadcrumbList for listing hubs."""
    nodes: list[dict] = []
    page: dict[str, Any] = {
        "@type": page_type,
        "@id": f"{canonical_url}#webpage",
        "name": name,
        "url": canonical_url,
        "isPartOf": {"@id": website_id(request)},
        "about": {"@id": organization_id(request)},
        "inLanguage": _site().resolved_website_language(),
    }
    if description:
        page["description"] = description
    list_node = item_list_node(
        items or [],
        list_id=f"{canonical_url}#itemlist",
        name=f"{name} results",
    )
    if list_node:
        page["mainEntity"] = {"@id": list_node["@id"]}
        nodes.append(page)
        nodes.append(list_node)
    else:
        nodes.append(page)
    if crumbs:
        nodes.append(breadcrumb_list(crumbs))
    return rich_snippet_graph(nodes)


def web_page_graph(
    request,
    *,
    name: str,
    canonical_url: str,
    description: str = "",
    crumbs: list[tuple[str, str | None]] | None = None,
    page_type: str = "WebPage",
    extra_nodes: list[dict] | None = None,
) -> dict | None:
    page: dict[str, Any] = {
        "@type": page_type,
        "@id": f"{canonical_url}#webpage",
        "name": name,
        "url": canonical_url,
        "isPartOf": {"@id": website_id(request)},
        "about": {"@id": organization_id(request)},
        "inLanguage": _site().resolved_website_language(),
    }
    if description:
        page["description"] = description
    nodes: list[dict] = [page]
    if crumbs:
        nodes.append(breadcrumb_list(crumbs))
    if extra_nodes:
        nodes.extend(node for node in extra_nodes if node)
    return rich_snippet_graph(nodes)


def builder_graph(
    request,
    builder,
    *,
    canonical_url: str,
    projects=None,
    faqs=None,
) -> dict | None:
    """Automatic Organization + project ItemList + breadcrumb (+ FAQ) for builder pages."""
    nodes: list[dict] = []
    entity: dict[str, Any] = {
        "@type": "Organization",
        "@id": f"{canonical_url}#builder",
        "name": builder.name,
        "url": canonical_url,
        "isPartOf": {"@id": website_id(request)},
        "parentOrganization": {"@id": organization_id(request)},
    }
    about = (getattr(builder, "about", "") or getattr(builder, "description", "") or "").strip()
    if about:
        entity["description"] = about[:500]
    logo = absolute_media(request, getattr(builder, "logo", None))
    if logo:
        entity["logo"] = logo
        entity["image"] = logo
    if getattr(builder, "website", None):
        entity["sameAs"] = [builder.website]
    nodes.append(entity)

    project_items: list[tuple[str, str]] = []
    for project in list(projects or [])[:24]:
        try:
            project_items.append((project.name, request.build_absolute_uri(project.get_absolute_url())))
        except Exception:
            continue
    list_node = item_list_node(
        project_items,
        list_id=f"{canonical_url}#projects",
        name=f"{builder.name} projects",
    )
    if list_node:
        nodes.append(list_node)

    nodes.append(
        breadcrumb_list(
            [
                ("Home", request.build_absolute_uri(reverse("home"))),
                ("Builders", request.build_absolute_uri(reverse("builders"))),
                (builder.name, None),
            ]
        )
    )
    faq = faq_graph(faqs)
    if faq:
        faq.pop("@context", None)
        nodes.append(faq)
    return rich_snippet_graph(nodes)


def location_node(request, location, *, absolute_url: str = "") -> dict:
    data = json.loads(location.resolved_schema_json(absolute_url) or "{}")
    if not data:
        return {}
    data.pop("@context", None)
    data["@id"] = f"{absolute_url}#place" if absolute_url else organization_id(request)
    data["isPartOf"] = {"@id": website_id(request)}
    data["parentOrganization"] = {"@id": organization_id(request)}
    return data


def absolute_media(request, field) -> str:
    if not field:
        return ""
    try:
        return request.build_absolute_uri(field.url)
    except ValueError:
        return ""


def join_url(base: str, path: str) -> str:
    return urljoin(base if base.endswith("/") else base + "/", path.lstrip("/"))
