import re
from decimal import Decimal
from urllib.parse import quote_plus

from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, Max, Prefetch, Q, Sum
from django.template.loader import render_to_string
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from . import compare_data, insights_views, listing as listing_utils
from .company_data import features as company_features
from .forms import LeadForm, NewsletterForm, PropertySearchForm, SiteVisitForm
from .models import (
    Article, Builder, CompanyPage, ConstructionUpdate, InventoryUnit, Location, LocationAmenity, LocationFAQ,
    LocationImage, NewsletterSubscriber, PriceTrend, Project, ProjectFAQ, SiteSetting, Testimonial, Tower,
    banner_photos, build_project_photos, floorplan_section_photo, gallery_section_photos,
    overview_side_photo, photo_category_groups,
    section_photo, story_secondary_photo,
)


def _by_slug(request, qs, slug, viewname):
    """Object for this slug, or a 301 when the link is a unique shorter prefix."""
    from .slugs import get_slug_object

    return get_slug_object(request, qs, slug, viewname=viewname)


def _session_id_list(request, key):
    raw = request.session.get(key, [])
    cleaned = []
    for item in raw:
        try:
            cleaned.append(int(item))
        except (TypeError, ValueError):
            continue
    return cleaned


def _project_schema_context(request, project, *, canonical_url, photos=None, preview=False):
    """Auto residence/image/video/breadcrumb/FAQ JSON-LD. Skips types already in custom_schema_json."""
    from .schema import _custom_types, absolute_media, dumps_ld, faq_graph, project_graph

    photos = photos or []
    image_url = ""
    if project.og_image:
        image_url = absolute_media(request, project.og_image)
    elif photos:
        image_url = absolute_media(request, photos[0].get("image"))
    graph = project_graph(
        request,
        project,
        canonical_url=canonical_url,
        image_url=image_url,
        photos=photos,
        video_url=getattr(project, "video_url", "") or "",
        video_embed_url=getattr(project, "video_embed_url", "") or "",
    )
    custom_types = _custom_types(project.custom_schema_json or "")
    faq_json = ""
    if not preview and "FAQPage" not in custom_types:
        faqs = list(project.faqs.all()) if hasattr(project, "faqs") else []
        faq = faq_graph(faqs)
        if faq:
            faq_json = dumps_ld(faq)
    return {
        "project_schema_json": dumps_ld(graph) if graph else "",
        "project_faq_json": faq_json,
    }


def _location_schema_context(request, location, *, faqs=None):
    import json

    from .schema import breadcrumb_list, dumps_ld, faq_graph, organization_id, website_id

    canonical = request.build_absolute_uri(reverse("sector_page", kwargs={"slug": location.slug}))
    raw = location.resolved_schema_json(canonical)
    location_schema_json = ""
    if raw:
        data = json.loads(raw)
        data["isPartOf"] = {"@id": website_id(request)}
        data["parentOrganization"] = {"@id": organization_id(request)}
        location_schema_json = dumps_ld(data)
    crumbs = {
        "@context": "https://schema.org",
        **breadcrumb_list(
            [
                ("Home", request.build_absolute_uri(reverse("home"))),
                ("Locations", request.build_absolute_uri(reverse("home")) + "#locations"),
                (location.city, request.build_absolute_uri(reverse("listing") + f"?city={location.city}")),
                (location.name, None),
            ]
        ),
    }
    faq = faq_graph(faqs or [])
    return {
        "location_schema_json": location_schema_json,
        "location_breadcrumb_json": dumps_ld(crumbs),
        "location_faq_json": dumps_ld(faq) if faq else "",
    }


def _safe_next(request, fallback="home"):
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    if nxt and url_has_allowed_host_and_scheme(
        nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return nxt
    return reverse(fallback)


def home(request):
    from .placement import projects_for_section, projects_for_section_qs, section_enabled

    projects = listing_utils.published_projects()
    show_featured = section_enabled("home_featured")
    show_launches = section_enabled("home_launches")
    show_catalog = section_enabled("home_catalog")
    show_all_projects = show_launches and section_enabled("home_all_projects")
    show_locations = section_enabled("home_locations")
    show_trust = any(section_enabled(f"home_trust_{i}") for i in range(1, 5))
    show_why = section_enabled("home_why")
    show_brief = section_enabled("home_brief")
    show_tools = section_enabled("home_tools") or section_enabled("home_tools_panel")
    show_metrics = section_enabled("home_metrics")
    show_testimonials = section_enabled("home_testimonials")
    show_insights = section_enabled("home_insights")
    show_cta = section_enabled("home_cta")
    featured = projects_for_section("home_featured", limit=4) if show_featured else []
    new_launches = projects_for_section("home_launches", limit=4) if show_launches else []
    catalog_qs = projects_for_section_qs("home_catalog") if show_catalog else projects.none()
    locations = []
    if show_locations:
        from django.db.models import Count, Q

        live_projects = Q(
            projects__publication_status=Project.PUBLISHED,
            projects__is_published=True,
            projects__archived_at__isnull=True,
        )
        # Only explicitly featured locations — no fallback to junk/test rows.
        locations = list(
            Location.objects.filter(is_featured=True)
            .annotate(live_count=Count("projects", filter=live_projects, distinct=True))
            .order_by("display_order", "-live_count", "name")[:4]
        )
    from .insight_categories import homepage_insight_cards

    insight_cards = homepage_insight_cards() if show_insights else []
    articles = []  # Homepage uses managed insight_cards; keep key for older templates.
    testimonials = (
        Testimonial.objects.filter(is_approved=True).select_related("project")[:6]
        if show_testimonials
        else []
    )
    amenities = []
    if show_tools:
        for loc in locations:
            amenities.extend(list(loc.amenities.filter(is_published=True)[:3]))
    price_trends = (
        PriceTrend.objects.filter(is_published=True).select_related("location")[:4]
        if show_tools
        else []
    )
    settings = SiteSetting.load()
    company_page = CompanyPage.load()
    # Shortlist swipe = every project with Catalog & shortlist swipe checked.
    swipe_projects = list(catalog_qs[:24]) if show_catalog else []
    return render(
        request,
        "realty/home.html",
        {
            "featured": featured,
            "new_launches": new_launches,
            "show_home_featured": show_featured,
            "show_home_launches": show_launches,
            "show_home_all_projects": show_all_projects,
            "show_home_catalog": show_catalog,
            "show_home_locations": show_locations,
            "show_home_trust": show_trust,
            "show_home_why": show_why,
            "show_home_brief": show_brief,
            "show_home_tools": show_tools,
            "show_home_metrics": show_metrics,
            "show_home_testimonials": show_testimonials,
            "show_home_insights": show_insights,
            "show_home_cta": show_cta,
            "locations": locations,
            "articles": articles,
            "insight_cards": insight_cards,
            "testimonials": testimonials,
            "amenities": amenities,
            "price_trends": price_trends,
            "lead_form": LeadForm(initial={"intent": "callback"}),
            "visit_form": SiteVisitForm(initial={"intent": "site_visit"}),
            "search_form": PropertySearchForm(),
            "settings": settings,
            "company_page": company_page,
            "why_features": company_features(company_page) if show_why else [],
            "swipe_projects": swipe_projects,
            "property_types": Project.PROPERTY_TYPES,
            "catalog_total": catalog_qs.count() if show_catalog else 0,
            "catalog_projects": list(catalog_qs[:FEED_PAGE_SIZE]) if show_catalog else [],
            "catalog_has_more": (catalog_qs.count() > FEED_PAGE_SIZE) if show_catalog else False,
            "feed_page_size": FEED_PAGE_SIZE,
        },
    )


FEED_PAGE_SIZE = 4
FEED_MAX_PAGES = 5


def projects_feed(request):
    from .placement import projects_for_section_qs, section_enabled

    try:
        page_number = max(1, int(request.GET.get("page", 1)))
    except (TypeError, ValueError):
        page_number = 1
    if not section_enabled("home_catalog"):
        return JsonResponse({"html": "", "has_next": False, "total": 0})
    qs = projects_for_section_qs("home_catalog")
    paginator = Paginator(qs, FEED_PAGE_SIZE)
    if page_number > paginator.num_pages:
        return JsonResponse({"html": "", "has_next": False, "total": paginator.count})
    page = paginator.page(page_number)
    html = "".join(
        render_to_string("realty/partials/property_card.html", {"project": project}, request=request)
        for project in page.object_list
    )
    has_next = page.has_next() and page_number < FEED_MAX_PAGES
    return JsonResponse(
        {
            "html": html,
            "has_next": has_next,
            "next_page": page_number + 1 if has_next else None,
            "total": paginator.count,
            "capped": page.has_next() and not has_next,
        }
    )


def listing(request):
    from .placement import projects_for_section_qs

    state = listing_utils.read_filters(request.GET)
    base = projects_for_section_qs("properties")
    results = listing_utils.apply_filters(base, state)
    paginator = Paginator(results, listing_utils.PAGE_SIZE)
    page = paginator.get_page(request.GET.get("page"))
    facets = listing_utils.facet_options(base)
    hero = listing_utils.apply_listing_cms(listing_utils.hero_copy(state, facets), state)
    listing_chrome = hero.get("listing_chrome")
    residential_q = listing_utils._residential_type_q() | (
        ~Q(category="commercial") & ~listing_utils._commercial_type_q()
    )
    commercial_q = (Q(category="commercial") | listing_utils._commercial_type_q()) & ~listing_utils._residential_type_q()
    stats = {
        "published": base.count(),
        "verified": base.filter(verified_at__isnull=False).count(),
        "builders": base.values("builder_id").distinct().count(),
        "residential": results.filter(residential_q).exclude(listing_utils._commercial_type_q()).count(),
        "commercial": results.filter(commercial_q).count(),
        "filtered_total": paginator.count,
    }
    preset_values = {value for value, _ in listing_utils.PRICE_PRESETS}
    custom_price = {
        key: state[key] if state[key] and state[key] not in preset_values else None
        for key in ("min_price", "max_price")
    }
    sidebar_only = sorted(listing_utils.SIDEBAR_FIELDS - listing_utils.SEARCHBAR_FIELDS)
    searchbar_only = sorted(listing_utils.SEARCHBAR_FIELDS - listing_utils.SIDEBAR_FIELDS)
    from .schema import collection_page_graph, dumps_ld

    listing_title = (hero or {}).get("title") or "Properties"
    listing_desc = (hero or {}).get("subtitle") or (hero or {}).get("description") or ""
    canonical = request.build_absolute_uri(request.path)
    crumb_home = request.build_absolute_uri(reverse("home"))
    crumbs = [("Home", crumb_home), (listing_title, None)]
    items = []
    for project in page.object_list:
        try:
            items.append((project.name, request.build_absolute_uri(project.get_absolute_url())))
        except Exception:
            continue
    page_graph = collection_page_graph(
        request,
        name=listing_title,
        canonical_url=canonical,
        description=listing_desc,
        crumbs=crumbs,
        items=items,
    )
    return render(
        request,
        "realty/listing.html",
        {
            "page_obj": page,
            "projects": page.object_list,
            "page_range": paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1),
            "result_count": paginator.count,
            "state": state,
            "facets": facets,
            "hero": hero,
            "listing_chrome": listing_chrome,
            "stats": stats,
            "carry_to_searchbar": listing_utils.carry_params(state, sidebar_only + listing_utils.ALWAYS_CARRIED),
            "carry_to_sidebar": listing_utils.carry_params(state, searchbar_only + listing_utils.ALWAYS_CARRIED),
            "carry_to_sort": listing_utils.carry_params(
                state,
                sorted(listing_utils.SIDEBAR_FIELDS | listing_utils.SEARCHBAR_FIELDS) + ["q", "view"],
            ),
            "active_filters": listing_utils.active_filter_count(state),
            "favorite_ids": set(_session_id_list(request, "favorites")),
            "custom_price": custom_price,
            "enquiry_form": LeadForm(auto_id="enq_%s"),
            "page_json_ld": dumps_ld(page_graph) if page_graph else "",
        },
    )


SIMILAR_LIMIT = 8


def _similar_projects(project):
    base = listing_utils.published_projects().exclude(pk=project.pk)
    picked = []
    for scope in (
        {"location": project.location},
        {"location__city": project.location.city},
        {"category": project.category, "property_type": project.property_type},
    ):
        if len(picked) >= SIMILAR_LIMIT:
            break
        picked += list(base.filter(**scope).exclude(pk__in=[p.pk for p in picked])[: SIMILAR_LIMIT - len(picked)])
    return picked


def _interest_options(project, floor_plans):
    options = list(dict.fromkeys(plan.configuration for plan in floor_plans))
    if not options and project.bhk:
        numbers = re.findall(r"\d+\+?", project.bhk)
        if numbers and "bhk" in project.bhk.lower():
            options = [f"{n} BHK" for n in numbers]
        else:
            options = [project.bhk]
    return options


def detail(request, slug):
    queryset = Project.objects.select_related("builder", "location").prefetch_related(
        "gallery",
        "floor_plans",
        "project_amenities",
        "specifications",
        Prefetch("faqs", queryset=ProjectFAQ.objects.filter(is_published=True)),
        Prefetch("location__amenities", queryset=LocationAmenity.objects.filter(is_published=True)),
    )
    preview = request.GET.get("preview") == "1" and request.user.is_staff and request.user.has_perm("realty.change_project")
    project = _by_slug(request, queryset if preview else queryset.public(), slug, "project_detail")
    if isinstance(project, HttpResponse):
        return project
    preview = preview and project.publication_status != Project.PUBLISHED
    if project.redirect_url and not preview:
        return redirect(project.redirect_url, permanent=True)
    photos = build_project_photos(project)
    hero_photos = banner_photos(photos)
    gallery_photos = gallery_section_photos(photos)
    photo_groups = photo_category_groups(gallery_photos)
    overview_photo = overview_side_photo(photos)
    overview_photo_index = overview_photo["index"] if overview_photo and "index" in overview_photo else (
        photos.index(overview_photo) if overview_photo in photos else 0
    )
    story_photo_secondary = story_secondary_photo(photos, overview_photo)
    story_photo_secondary_index = (
        story_photo_secondary["index"]
        if story_photo_secondary and "index" in story_photo_secondary
        else (photos.index(story_photo_secondary) if story_photo_secondary in photos else None)
    )
    floorplan_photo = floorplan_section_photo(photos)
    details_photo = section_photo(photos, "details", "exterior")
    location_photo = section_photo(photos, "location")
    amenities_photo = section_photo(photos, "amenities", "clubhouse", "pool", "gym", "garden")
    floor_plans = list(project.floor_plans.all())
    plan_groups = {}
    for plan in floor_plans:
        plan_groups.setdefault(plan.configuration, []).append(plan)
    builder_projects = listing_utils.published_projects().filter(builder=project.builder).exclude(pk=project.pk)
    similar = _similar_projects(project)
    map_embed_url = project.google_maps_embed_url
    if project.has_coordinates:
        lat, lon = float(project.latitude), float(project.longitude)
        if not map_embed_url:
            map_embed_url = (
                "https://www.openstreetmap.org/export/embed.html?bbox="
                f"{lon - 0.02:.6f}%2C{lat - 0.012:.6f}%2C{lon + 0.02:.6f}%2C{lat + 0.012:.6f}"
                f"&layer=mapnik&marker={lat:.6f}%2C{lon:.6f}"
            )
        maps_url = f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lon:.6f}"
    else:
        maps_url = "https://www.google.com/maps/search/?api=1&query=" + quote_plus(
            f"{project.name}, {project.location.name}, {project.location.city}"
        )
    amenities = list(project.project_amenities.all())
    specifications = list(project.specifications.all())
    faqs = list(project.faqs.all())
    reviews = list(Testimonial.objects.filter(project=project, is_approved=True)[:6])
    # Prefetched via location__amenities (published only) on the detail queryset.
    connectivity = list(project.location.amenities.all())
    return render(
        request,
        "realty/detail.html",
        {
            "project": project,
            "photos": photos,
            "banner_photos": hero_photos,
            "gallery_photos": gallery_photos,
            "photo_groups": photo_groups,
            "overview_photo": overview_photo,
            "overview_photo_index": overview_photo_index,
            "story_photo_secondary": story_photo_secondary,
            "story_photo_secondary_index": story_photo_secondary_index,
            "floorplan_photo": floorplan_photo,
            "details_photo": details_photo,
            "location_photo": location_photo,
            "amenities_photo": amenities_photo,
            "plan_groups": plan_groups,
            "interest_options": _interest_options(project, floor_plans),
            "amenities": amenities,
            "specifications": specifications,
            "faqs": faqs,
            "connectivity": connectivity,
            "map_embed_url": map_embed_url,
            "maps_url": maps_url,
            "builder_projects": builder_projects[:4],
            "builder_project_count": builder_projects.count(),
            "reviews": reviews,
            "similar": similar,
            "similar_city": project.location.city if all(p.location.city == project.location.city for p in similar) else "",
            "favorite_ids": set(_session_id_list(request, "favorites")),
            "lead_form": LeadForm(auto_id="pd_%s", initial={"project": project}),
            "enquiry_form": LeadForm(auto_id="enq_%s"),
            "canonical_url": project.resolved_canonical(request.build_absolute_uri(project.get_absolute_url())),
            "preview": preview,
            **_project_schema_context(
                request,
                project,
                canonical_url=project.resolved_canonical(request.build_absolute_uri(project.get_absolute_url())),
                photos=photos,
                preview=preview,
            ),
        },
    )


def project_page(request, slug):
    """Project showcase. Separate from the property detail page, and only published records are public."""
    queryset = Project.objects.select_related("builder", "location").prefetch_related(
        "gallery",
        "floor_plans",
        "project_amenities",
        Prefetch("towers", queryset=Tower.objects.filter(is_published=True)),
        Prefetch("units", queryset=InventoryUnit.objects.filter(is_public=True).select_related("tower", "floor_plan")),
        Prefetch("construction_updates", queryset=ConstructionUpdate.objects.filter(is_published=True)),
        Prefetch("faqs", queryset=ProjectFAQ.objects.filter(is_published=True)),
    )
    preview = request.GET.get("preview") == "1" and request.user.is_staff and request.user.has_perm("realty.change_project")
    project = _by_slug(request, queryset if preview else queryset.public(), slug, "project_page")
    if isinstance(project, HttpResponse):
        return project
    preview = preview and project.publication_status != Project.PUBLISHED
    if project.redirect_url and not preview:
        return redirect(project.redirect_url, permanent=True)
    photos = build_project_photos(project)
    plans = list(project.floor_plans.all())
    plan_groups = {}
    for plan in plans:
        plan_groups.setdefault(plan.configuration, []).append(plan)
    units = list(project.units.all())
    selected = {
        "configuration": request.GET.get("configuration", ""),
        "tower": request.GET.get("tower", ""),
        "floor": request.GET.get("floor", ""),
        "status": request.GET.get("status", ""),
    }
    shown = units
    if selected["configuration"]:
        shown = [unit for unit in shown if unit.configuration_label == selected["configuration"]]
    if selected["tower"].isdigit():
        shown = [unit for unit in shown if unit.tower_id == int(selected["tower"])]
    if selected["floor"]:
        shown = [unit for unit in shown if unit.floor == selected["floor"]]
    if selected["status"] in dict(InventoryUnit.STATUS):
        shown = [unit for unit in shown if unit.status == selected["status"]]
    towers = list(project.towers.all())
    map_embed_url = project.google_maps_embed_url
    if project.has_coordinates:
        lat, lon = float(project.latitude), float(project.longitude)
        if not map_embed_url:
            map_embed_url = (
                "https://www.openstreetmap.org/export/embed.html?bbox="
                f"{lon - 0.02:.6f}%2C{lat - 0.012:.6f}%2C{lon + 0.02:.6f}%2C{lat + 0.012:.6f}"
                f"&layer=mapnik&marker={lat:.6f}%2C{lon:.6f}"
            )
        maps_url = f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lon:.6f}"
    else:
        maps_url = "https://www.google.com/maps/search/?api=1&query=" + quote_plus(
            f"{project.name}, {project.location.name}, {project.location.city}"
        )
    connectivity = {}
    for place in project.location.amenities.filter(is_published=True):
        connectivity.setdefault(place.get_category_display(), []).append(place)
    builder_projects = list(listing_utils.published_projects().filter(builder=project.builder).exclude(pk=project.pk)[:4])
    shown_ids = [project.pk, *(item.pk for item in builder_projects)]
    similar = list(listing_utils.published_projects().filter(location=project.location).exclude(pk__in=shown_ids)[:4])
    if len(similar) < 4:
        shown_ids.extend(item.pk for item in similar)
        similar += list(listing_utils.published_projects().exclude(pk__in=shown_ids)[: 4 - len(similar)])
    interest = []
    for plan in plans:
        if plan.configuration not in interest:
            interest.append(plan.configuration)
    for unit in units:
        if unit.configuration_label and unit.configuration_label not in interest:
            interest.append(unit.configuration_label)
    return render(request, "realty/project_page.html", {
        "project": project,
        "preview": preview,
        "photos": photos,
        "plan_groups": plan_groups,
        "towers": towers,
        "units": shown,
        "unit_total": len(units),
        "unit_filters": selected,
        "unit_configurations": sorted({unit.configuration_label for unit in units if unit.configuration_label}),
        "unit_floors": sorted({unit.floor for unit in units if unit.floor}),
        "unit_statuses": InventoryUnit.STATUS,
        "updates": list(project.construction_updates.all()),
        "connectivity": connectivity,
        "map_embed_url": map_embed_url,
        "maps_url": maps_url,
        "similar": similar,
        "builder_projects": builder_projects,
        "interest_options": interest,
        "favorite_ids": set(_session_id_list(request, "favorites")),
        "canonical_url": project.resolved_canonical(
            request.build_absolute_uri(project.get_absolute_url())
        ),
        "robots": "noindex,follow",
        **_project_schema_context(
            request,
            project,
            canonical_url=project.resolved_canonical(
                request.build_absolute_uri(project.get_absolute_url())
            ),
            photos=photos,
            preview=preview,
        ),
    })


def _price_chart(points):
    """Plot only sourced price points. Two points are required before a line is drawn."""
    if len(points) < 2:
        return None
    prices = [point.price_per_sqft for point in points]
    low, high = min(prices), max(prices)
    span = high - low or Decimal("1")
    width, height, pad_x, pad_y = 560, 220, 28, 22
    coords = []
    last = len(points) - 1
    for index, point in enumerate(points):
        x = pad_x + (width - pad_x * 2) * (index / last)
        y = pad_y + (height - pad_y * 2) * (1 - float((point.price_per_sqft - low) / span))
        coords.append({
            "x": round(x, 1),
            "y": round(y, 1),
            "label": str(point.year or point.period_label),
        })
    return {
        "width": width,
        "height": height,
        "polyline": " ".join(f"{item['x']},{item['y']}" for item in coords),
        "coords": coords,
        "low": f"{low:,.0f}",
        "high": f"{high:,.0f}",
    }


def _map_links(lat, lon, query):
    if lat is None or lon is None:
        return "", "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)
    embed = (
        "https://www.openstreetmap.org/export/embed.html?bbox="
        f"{lon - 0.03:.6f}%2C{lat - 0.018:.6f}%2C{lon + 0.03:.6f}%2C{lat + 0.018:.6f}"
        f"&layer=mapnik&marker={lat:.6f}%2C{lon:.6f}"
    )
    return embed, f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lon:.6f}"


def sector_page(request, slug):
    from .placement import projects_for_section

    location = _by_slug(
        request,
        Location.objects.prefetch_related(
            Prefetch("amenities", queryset=LocationAmenity.objects.filter(is_published=True)),
            Prefetch("faqs", queryset=LocationFAQ.objects.filter(is_published=True)),
            Prefetch("gallery", queryset=LocationImage.objects.filter(is_published=True)),
            Prefetch(
                "price_trends",
                queryset=PriceTrend.objects.filter(is_published=True).exclude(source_note="").order_by("year", "pk"),
            ),
        ),
        slug,
        "sector_page",
    )
    if isinstance(location, HttpResponse):
        return location
    projects = projects_for_section("sector", location=location)
    launches = [project for project in projects if project.status in {"new", "construction"}][:4]
    amenities = list(location.amenities.all())
    social_categories = {"school", "hospital", "mall", "park"}
    trends = list(location.price_trends.all())
    series = [trend for trend in trends if trend.price_per_sqft is not None]
    gallery = list(location.gallery.all())
    faqs = list(location.faqs.all())
    pinned = [project for project in projects if project.has_coordinates]
    if location.has_coordinates:
        lat, lon = float(location.latitude), float(location.longitude)
    elif pinned:
        lat, lon = float(pinned[0].latitude), float(pinned[0].longitude)
    else:
        lat = lon = None
    map_embed_url, maps_url = _map_links(lat, lon, f"{location.name}, {location.city}")
    nearby = list(
        Location.objects.filter(city__iexact=location.city).exclude(pk=location.pk).order_by("display_order", "name")[:8]
    )
    if not nearby:
        nearby = list(Location.objects.exclude(pk=location.pk).order_by("display_order", "name")[:8])
    growth = trends[-1] if trends else None
    hero_image = location.image
    if not hero_image:
        for item in projects:
            if item.image:
                hero_image = item.image
                break
    chart = _price_chart(series)
    latest_price = series[-1] if series else None
    connectivity = amenities[:6]
    social = [place for place in amenities if place.category in social_categories][:4]
    has_content = {
        "overview": bool(
            location.about or location.summary or location.highlight_list or location.image or location.video_embed_url
        ),
        "projects": True,  # always render when enabled (honest empty state)
        "faqs": bool(faqs),
        "prices": bool(chart or latest_price),
        "connectivity": bool(connectivity),
        "map": bool(map_embed_url or pinned or social),
        "advantages": bool(location.reason_list or (nearby and location.show_nearby)),
        "launches": bool(launches),
        "gallery": bool(gallery),
        "infrastructure": bool(location.infrastructure_list),
        "landmarks": bool(location.landmark_list),
    }
    sector_sections = [
        key
        for key in location.parsed_sections_order()
        if location.section_enabled(key) and has_content.get(key)
    ]
    auto_canonical = request.build_absolute_uri(reverse("sector_page", kwargs={"slug": location.slug}))
    return render(request, "realty/sector_page.html", {
        "location": location,
        "projects": projects[:12],
        "project_count": len(projects),
        "launches": launches,
        "connectivity": connectivity,
        "social": social,
        "faqs": faqs,
        "gallery": gallery,
        "chart": chart,
        "latest_price": latest_price,
        "price_points": len(series),
        "growth": growth,
        "map_embed_url": map_embed_url,
        "maps_url": maps_url,
        "map_places": pinned[:8],
        "nearby": nearby if location.show_nearby else [],
        "hero_image": hero_image,
        "search_locations": Location.objects.order_by("city", "display_order", "name"),
        "property_types": Project.PROPERTY_TYPES,
        "bhk_options": listing_utils.BHK_OPTIONS,
        "price_presets": listing_utils.PRICE_PRESETS,
        "favorite_ids": set(_session_id_list(request, "favorites")),
        "sector_projects": projects,
        "sector_sections": sector_sections,
        "canonical_url": location.resolved_canonical(auto_canonical),
        **_location_schema_context(request, location, faqs=faqs),
    })


BUILDER_PAGE_SIZE = 8
_LIVE_PROJECTS = Q(projects__publication_status=Project.PUBLISHED, projects__is_published=True, projects__archived_at__isnull=True)


def _live_projects():
    return Project.objects.public().select_related("location", "builder")


def _decorate_builders(builders):
    for builder in builders:
        projects = list(builder.live_projects)
        builder.live_count = len(projects)
        cities = []
        for project in projects:
            if project.location.city not in cities:
                cities.append(project.location.city)
        builder.city_label = ", ".join(cities)
        builder.card_image = builder.cover or next((project.image for project in projects if project.image), None)
    return builders


def _builder_queryset():
    live = _live_projects()
    return (
        Builder.objects.public()
        .annotate(project_count=Count("projects", filter=_LIVE_PROJECTS, distinct=True))
        .prefetch_related(Prefetch("projects", queryset=live, to_attr="live_projects"))
    )


def _filtered_builders(request):
    state = _read_builder_state(request)
    q, city, status, property_type, sort = state["q"], state["city"], state["status"], state["property_type"], state["sort"]
    matching = _live_projects()
    if city:
        matching = matching.filter(location__city__iexact=city)
    if status:
        matching = matching.filter(status=status)
    if property_type:
        matching = matching.filter(property_type=property_type)
    qs = _builder_queryset()
    if q:
        qs = qs.filter(name__icontains=q)
    if city or status or property_type:
        qs = qs.filter(pk__in=matching.values("builder_id"))
    ordering = {"name": ("name",), "newest": ("-created_at",), "projects": ("-project_count", "name")}[sort]
    return qs.order_by(*ordering), state


def _read_builder_state(request):
    q = (request.GET.get("q") or "").strip()[:160]
    city = (request.GET.get("city") or "").strip()[:100]
    status = request.GET.get("status") or ""
    property_type = request.GET.get("property_type") or ""
    sort = request.GET.get("sort") or "projects"
    if status not in dict(Project.STATUS):
        status = ""
    if property_type not in dict(Project.PROPERTY_TYPES):
        property_type = ""
    if sort not in {"projects", "name", "newest"}:
        sort = "projects"
    return {"q": q, "city": city, "status": status, "property_type": property_type, "sort": sort}


def builders(request):
    qs, state = _filtered_builders(request)
    paginator = Paginator(qs, BUILDER_PAGE_SIZE)
    page = paginator.get_page(request.GET.get("page") or 1)
    _decorate_builders(page.object_list)
    featured_qs = Builder.objects.public().filter(is_featured=True)
    if not featured_qs.exists():
        featured_qs = Builder.objects.public()
    featured = _decorate_builders(list(
        featured_qs.annotate(project_count=Count("projects", filter=_LIVE_PROJECTS, distinct=True))
        .prefetch_related(Prefetch("projects", queryset=_live_projects(), to_attr="live_projects"))
        .order_by("-project_count", "name")[:4]
    )) if not any(state[key] for key in ("q", "city", "status", "property_type")) else []
    public_builders = Builder.objects.public()
    longest = public_builders.aggregate(years=Max("years_in_business"))["years"]
    homes = public_builders.aggregate(homes=Sum("homes_delivered"))["homes"]
    metrics = []
    builder_total = public_builders.count()
    project_total = Project.objects.public().count()
    if builder_total:
        metrics.append((builder_total, "Builders listed"))
    if project_total:
        metrics.append((project_total, "Published projects"))
    if longest:
        metrics.append((longest, "Years in business"))
    if homes:
        metrics.append((homes, "Homes delivered"))
    cities = list(
        Location.objects.filter(projects__in=Project.objects.public()).order_by("city").values_list("city", flat=True).distinct()
    )
    params = request.GET.copy()
    params.pop("page", None)
    from .schema import collection_page_graph, dumps_ld

    builders_canonical = request.build_absolute_uri(reverse("builders"))
    builder_items = []
    for row in page.object_list:
        try:
            builder_items.append(
                (row.name, request.build_absolute_uri(reverse("builder_page", kwargs={"slug": row.slug})))
            )
        except Exception:
            continue
    builders_graph = collection_page_graph(
        request,
        name="Builders",
        canonical_url=builders_canonical,
        description="Verified developers and their published projects.",
        crumbs=[
            ("Home", request.build_absolute_uri(reverse("home"))),
            ("Builders", None),
        ],
        items=builder_items,
    )
    return render(request, "realty/builders.html", {
        "page": page,
        "builders": page.object_list,
        "featured": featured,
        "state": state,
        "metrics": metrics,
        "cities": cities,
        "statuses": Project.STATUS,
        "property_types": Project.PROPERTY_TYPES,
        "querystring": params.urlencode(),
        "canonical_url": request.build_absolute_uri(reverse("builders")),
        "page_json_ld": dumps_ld(builders_graph) if builders_graph else "",
    })


def builder_page(request, slug):
    from .placement import projects_for_section

    preview = request.GET.get("preview") == "1" and request.user.is_staff and request.user.has_perm("realty.change_builder")
    queryset = Builder.objects.all() if preview else Builder.objects.public()
    builder = _by_slug(request, queryset, slug, "builder_page")
    if isinstance(builder, HttpResponse):
        return builder
    preview = preview and not builder.is_published
    projects = projects_for_section("builder", builder=builder)
    cities = []
    places = []
    configurations = []
    for project in projects:
        if project.location.city not in cities:
            cities.append(project.location.city)
        if project.has_coordinates:
            places.append({
                "name": project.name,
                "city": project.location.city,
                "lat": float(project.latitude),
                "lon": float(project.longitude),
                "url": project.get_absolute_url(),
            })
        label = project.bhk.strip()
        if label and label not in configurations:
            configurations.append(label)
    articles = list(
        Article.objects.insights().filter(
            Q(title__icontains=builder.name) | Q(excerpt__icontains=builder.name) | Q(body__icontains=builder.name)
        )[:4]
    )
    if not articles:
        articles = list(Article.objects.insights()[:4])
    counts = {
        "total": len(projects),
        "ongoing": sum(project.status == "construction" for project in projects),
        "completed": sum(project.status == "ready" for project in projects),
        "launches": sum(project.status == "new" for project in projects),
    }
    stats = []
    if builder.years_in_business:
        stats.append((builder.years_in_business, "Years in business"))
    stats.append((counts["total"], "Published projects"))
    stats.append((counts["ongoing"], "Ongoing projects"))
    stats.append((counts["completed"], "Completed projects"))
    if builder.homes_delivered:
        stats.append((builder.homes_delivered, "Homes delivered"))
    lat = lon = None
    if places:
        lat = sum(place["lat"] for place in places) / len(places)
        lon = sum(place["lon"] for place in places) / len(places)
    _, maps_url = _map_links(lat, lon, builder.name) if lat is not None else ("", "")
    from .schema import builder_graph, dumps_ld

    faqs = list(builder.faqs.filter(is_published=True))
    canonical_url = request.build_absolute_uri(reverse("builder_page", kwargs={"slug": builder.slug}))
    page_graph = builder_graph(
        request,
        builder,
        canonical_url=canonical_url,
        projects=projects,
        faqs=faqs,
    )
    return render(request, "realty/builder_page.html", {
        "builder": builder,
        "projects": projects,
        "counts": counts,
        "stats": stats,
        "cities": cities,
        "places": places,
        "maps_url": maps_url,
        "configurations": configurations,
        "articles": articles,
        "faqs": faqs,
        "highlights": builder.highlight_pairs,
        "favorite_ids": set(_session_id_list(request, "favorites")),
        "preview": preview,
        "lead_form": LeadForm(),
        "canonical_url": canonical_url,
        "page_json_ld": dumps_ld(page_graph) if page_graph else "",
    })


insights = insights_views.insights
insights_category = insights_views.insights_category
article_detail = insights_views.article_detail
web_stories = insights_views.web_stories
web_story = insights_views.web_story
insights_feed = insights_views.insights_feed
newsletter_unsubscribe = insights_views.newsletter_unsubscribe


def _compare_path(slugs):
    if not slugs:
        return reverse("compare") + "?p="
    return reverse("compare") + "?p=" + ",".join(slugs)


def _split_compare_tokens(raw):
    seen = []
    for part in (raw or "").split(","):
        token = part.strip()
        if token and token not in seen:
            seen.append(token)
        if len(seen) >= compare_data.COMPARE_LIMIT:
            break
    return seen


def _resolve_compare_columns(tokens, public):
    columns = []
    found = {project.slug: project for project in public.filter(slug__in=tokens)}
    for token in tokens:
        project = found.get(token)
        if project:
            columns.append(compare_data.column_from_project(project))
    return columns


def compare(request):
    public = compare_data.public_compare_queryset()
    adding = "add" in request.GET
    if "p" in request.GET or adding:
        tokens = _split_compare_tokens(request.GET.get("p"))
    else:
        ids = _session_id_list(request, "compare")
        by_id = {project.pk: project.slug for project in public.filter(pk__in=ids)}
        tokens = [by_id[pk] for pk in ids if pk in by_id]

    if adding:
        add = (request.GET.get("add") or "").strip()
        known = public.filter(slug=add).exists()
        if not add or (add not in tokens and not known):
            messages.error(request, "Choose a property from the list." if not add else "That property is not available to compare.")
        elif add in tokens:
            pass
        elif len(tokens) >= compare_data.COMPARE_LIMIT:
            messages.error(request, "You can compare up to 4 properties.")
        else:
            tokens.append(add)
        return redirect(_compare_path(tokens))

    if "p" not in request.GET and tokens:
        return redirect(_compare_path(tokens))

    columns = _resolve_compare_columns(tokens, public)
    for column in columns:
        remaining = [item["slug"] for item in columns if item["slug"] != column["slug"]]
        column["remove_url"] = _compare_path(remaining)
    request.session["compare"] = [column["pk"] for column in columns if column.get("pk")]
    request.session.modified = True

    names = [column["name"] for column in columns]
    places = [
        {"slug": column["slug"], "name": column["name"], "lat": column["lat"], "lon": column["lon"], "url": column["url"]}
        for column in columns
        if column.get("lat") is not None and column.get("lon") is not None
    ]
    plans = {column["slug"]: column["plans"] for column in columns}
    if places:
        maps_query = " ".join(column["name"] for column in columns)
    elif columns:
        maps_query = " ".join(column["place"] or column["name"] for column in columns)
    else:
        maps_query = "Delhi NCR"
    canonical = request.build_absolute_uri(reverse("compare"))
    if columns:
        canonical = request.build_absolute_uri(_compare_path([column["slug"] for column in columns]))
    from .schema import collection_page_graph, dumps_ld, web_page_graph

    compare_items = []
    for column in columns:
        name = column.get("name") or ""
        url = column.get("url") or ""
        if not name or not url:
            continue
        if str(url).startswith("/"):
            url = request.build_absolute_uri(url)
        compare_items.append((name, url))
    compare_crumbs = [
        ("Home", request.build_absolute_uri(reverse("home"))),
        ("Compare Properties", None),
    ]
    if compare_items:
        compare_graph = collection_page_graph(
            request,
            name="Compare Properties",
            canonical_url=canonical,
            description="Side-by-side comparison of published projects.",
            crumbs=compare_crumbs,
            items=compare_items,
            page_type="WebPage",
        )
    else:
        compare_graph = web_page_graph(
            request,
            name="Compare Properties",
            canonical_url=canonical,
            description="Side-by-side comparison of published projects.",
            crumbs=compare_crumbs,
        )
    return render(request, "realty/compare.html", {
        "columns": columns,
        "design_mode": False,
        "selected_param": ",".join(column["slug"] for column in columns),
        "selected_count": len(columns),
        "compare_limit": compare_data.COMPARE_LIMIT,
        "compare_names": ", ".join(names),
        "compare_interest": ", ".join(names)[:80],
        "lead_project_id": next((column["pk"] for column in columns if column.get("pk")), None),
        "places": places,
        "plans": plans,
        "maps_url": "https://www.google.com/maps/search/?api=1&query=" + quote_plus(maps_query),
        "favorite_ids": set(_session_id_list(request, "favorites")),
        "canonical_url": canonical,
        "search_url": reverse("compare_search"),
        "page_json_ld": dumps_ld(compare_graph) if compare_graph else "",
    })


def compare_search(request):
    query = (request.GET.get("q") or "").strip()
    if len(query) < 1:
        return JsonResponse({"results": []})
    projects = (
        Project.objects.public()
        .select_related("builder", "location")
        .filter(
            Q(name__icontains=query)
            | Q(project_name__icontains=query)
            | Q(location__name__icontains=query)
            | Q(location__city__icontains=query)
            | Q(rera_number__icontains=query)
            | Q(builder__name__icontains=query)
            | Q(slug__iexact=query)
        )
        .order_by("name")[:8]
    )
    return JsonResponse({"results": [
        {
            "slug": project.slug,
            "name": project.name,
            "place": f"{project.location.name}, {project.location.city}",
            "rera": (project.rera_number or "").strip(),
        }
        for project in projects
    ]})


def favorites(request):
    ids = _session_id_list(request, "favorites")
    if not ids:
        return render(request, "realty/favorites.html", {"projects": []})
    by_id = {
        project.pk: project
        for project in listing_utils.published_projects().filter(pk__in=ids)
    }
    projects = [by_id[pk] for pk in ids if pk in by_id]
    return render(request, "realty/favorites.html", {"projects": projects})


ENQUIRY_LIMIT = 6
ENQUIRY_WINDOW_SECONDS = 600


def _enquiry_rate_limited(request):
    ip = request.META.get("REMOTE_ADDR", "unknown")
    key = f"enquiry-rate:{ip}"
    count = cache.get(key, 0)
    if count >= ENQUIRY_LIMIT:
        return True
    cache.set(key, count + 1, ENQUIRY_WINDOW_SECONDS)
    return False


@require_POST
def inquiry(request):
    intent = request.POST.get("intent") or "inquiry"
    form_class = SiteVisitForm if intent == "site_visit" else LeadForm
    form = form_class(request.POST)
    wants_json = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    received = "Your inquiry has been received. Our team will contact you soon."
    if request.POST.get("company_website"):
        if wants_json:
            return JsonResponse({"ok": True, "message": received})
        messages.success(request, received)
        return redirect(_safe_next(request))
    if form.is_valid() and _enquiry_rate_limited(request):
        text = "We have already received several requests from you. Please wait a few minutes or call us."
        if wants_json:
            return JsonResponse({"ok": False, "errors": {"__all__": [text]}}, status=429)
        messages.error(request, text)
        return redirect(_safe_next(request))
    if form.is_valid():
        from crm.intake import record_enquiry

        lead = form.save(commit=False)
        if not lead.intent:
            lead.intent = intent
        record_enquiry(
            lead,
            source=(request.POST.get("source") or "Website").strip()[:60],
            interest=(request.POST.get("interest") or "").strip()[:80],
            request=request,
        )
        if lead.intent == "site_visit":
            text = "Your site visit request has been received. Our team will confirm shortly."
        else:
            text = received
        if wants_json:
            return JsonResponse({"ok": True, "message": text})
        messages.success(request, text)
    else:
        if wants_json:
            errors = {name: [str(e) for e in errs] for name, errs in form.errors.items()}
            return JsonResponse({"ok": False, "errors": errors}, status=400)
        messages.error(request, "Please check your name, mobile number and consent, then try again.")
    return redirect(_safe_next(request))


@require_POST
def newsletter_subscribe(request):
    form = NewsletterForm(request.POST)
    if form.is_valid():
        subscriber, created = NewsletterSubscriber.objects.get_or_create(
            email=form.cleaned_data["email"],
            defaults={"consent": True, "is_active": True},
        )
        if not created:
            subscriber.consent = True
            subscriber.is_active = True
            subscriber.save(update_fields=["consent", "is_active", "updated_at"])
        if "console" in getattr(settings, "EMAIL_BACKEND", "") or "dummy" in getattr(settings, "EMAIL_BACKEND", ""):
            messages.success(request, "You are subscribed. Email delivery is not configured on this server yet, so messages will not be sent until SMTP is set.")
        else:
            messages.success(request, "You are subscribed to HouseThat updates.")
    else:
        messages.error(request, "Enter a valid email and confirm consent to subscribe.")
    return redirect(_safe_next(request))


@require_http_methods(["POST"])
def toggle_favorite(request, project_id):
    get_object_or_404(Project.objects.public(), pk=project_id)
    favorites = _session_id_list(request, "favorites")
    if project_id in favorites:
        favorites.remove(project_id)
        added = False
    else:
        favorites.append(project_id)
        added = True
    request.session["favorites"] = favorites
    request.session.modified = True
    if request.headers.get("HX-Request") or request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"added": added, "count": len(favorites)})
    return redirect(_safe_next(request))


@require_http_methods(["POST"])
def toggle_compare(request, project_id):
    get_object_or_404(Project.objects.public(), pk=project_id)
    compare_ids = _session_id_list(request, "compare")
    if project_id in compare_ids:
        compare_ids.remove(project_id)
        added = False
    elif len(compare_ids) >= compare_data.COMPARE_LIMIT:
        messages.error(request, "You can compare up to 4 properties.")
        added = False
    else:
        compare_ids.append(project_id)
        added = True
    request.session["compare"] = compare_ids
    request.session.modified = True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"added": added, "count": len(compare_ids)})
    return redirect(_safe_next(request, "compare"))


def privacy(request):
    return render(request, "realty/legal.html", {"page": "privacy"})


def terms(request):
    return render(request, "realty/legal.html", {"page": "terms"})


def disclaimer(request):
    return render(request, "realty/legal.html", {"page": "disclaimer"})


def favicon_ico(request):
    """Browsers always probe /favicon.ico — avoid Best Practices console 404s."""
    from django.contrib.staticfiles.storage import staticfiles_storage
    from django.http import HttpResponseNotFound

    try:
        site = SiteSetting.load()
    except Exception:
        site = None
    for field in ("favicon", "logo"):
        file_field = getattr(site, field, None) if site else None
        try:
            if file_field and getattr(file_field, "name", ""):
                return redirect(file_field.url)
        except ValueError:
            continue
    try:
        return redirect(staticfiles_storage.url("realty/img/favicon.svg"))
    except Exception:
        return HttpResponseNotFound()


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("sitemap"))
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /dashboard/",
        "Disallow: /favorites/",
        "Disallow: /inquiry/",
        "Disallow: /newsletter/",
    ]
    try:
        site = SiteSetting.load()
        extra = (site.robots_extra or "").strip()
        ai_rules = (site.ai_crawler_rules or "").strip()
        sitemap_on = site.sitemap_enabled
    except Exception:
        extra = ""
        ai_rules = ""
        sitemap_on = True
    if extra:
        lines.extend(line.strip() for line in extra.splitlines() if line.strip())
    if ai_rules:
        lines.append("")
        lines.extend(line.rstrip() for line in ai_rules.splitlines())
    if sitemap_on:
        lines.append(f"Sitemap: {sitemap_url}")
    lines.append("")
    return HttpResponse("\n".join(lines), content_type="text/plain")


def llms_txt(request):
    from .ai_content import build_llms_txt

    body = build_llms_txt(request=request)
    return HttpResponse(body, content_type="text/plain; charset=utf-8")
