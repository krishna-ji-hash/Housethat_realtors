"""Public-site pages and the editable parts of each page."""

LISTING_CHROME_FIELDS = [
    "search_location_label", "search_location_placeholder",
    "search_bhk_label", "search_bhk_any",
    "search_min_price_label", "search_min_price_any",
    "search_max_price_label", "search_max_price_any",
    "search_type_label", "search_type_any",
    "search_possession_label", "search_possession_any",
    "search_button_label",
    "filters_title", "filters_clear_label", "filters_apply_label",
    "filter_groups", "sort_label",
    "empty_title", "empty_body",
    "empty_clear_label", "empty_cta_label",
]


def listing_filter_part(chrome_key, where):
    return {
        "slug": "filters",
        "label": "Search bar and filter drawer",
        "where": where,
        "kind": "listing_chrome",
        "chrome_key": chrome_key,
        "fields": list(LISTING_CHROME_FIELDS),
    }


def listing_cta_part(section_key, where):
    return {
        "slug": "cta",
        "label": "Bottom help banner",
        "where": where,
        "kind": "sections",
        "keys": [section_key],
    }

WEBSITE_PAGES = [
    {
        "slug": "home",
        "label": "Home",
        "group": "Header menu",
        "public_url": "/",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "hero", "label": "Top of page — photo and headline", "where": "First thing on /", "kind": "settings", "fields": ["hero_image", "hero_eyebrow", "hero_title", "hero_subtitle"]},
            {
                "slug": "search",
                "label": "Search bar under hero",
                "where": "Home search tabs, filters and popular chips",
                "kind": "settings",
                "fields": [
                    "search_tabs",
                    "search_location_label", "search_location_placeholder",
                    "search_bhk_label", "search_bhk_options",
                    "search_budget_label", "search_budget_options",
                    "search_type_label", "search_type_options",
                    "search_possession_label", "search_possession_options",
                    "search_button_label",
                    "search_popular_label", "search_popular_links",
                ],
            },
            {"slug": "trust", "label": "Four trust cards under search", "where": "Home /#trust", "kind": "sections", "keys": ["home_trust_1", "home_trust_2", "home_trust_3", "home_trust_4"]},
            {"slug": "featured", "label": "Featured Projects", "where": "Home /#projects", "kind": "sections", "keys": ["home_featured"]},
            {"slug": "project-sections", "label": "Homepage project sections manager", "where": "Home featured / launches / catalog — enable, order", "kind": "sections", "keys": ["home_featured", "home_launches", "home_catalog"]},
            {"slug": "locations", "label": "Explore by Location", "where": "Home /#locations", "kind": "sections", "keys": ["home_locations"]},
            {
                "slug": "why",
                "label": "Why Choose HouseThat",
                "where": "Home /#why",
                "kind": "sections",
                "keys": ["home_why"],
                "company_fields": [
                    "feature_1_title", "feature_1_text", "feature_1_image",
                    "feature_2_title", "feature_2_text", "feature_2_image",
                    "feature_3_title", "feature_3_text", "feature_3_image",
                    "feature_4_title", "feature_4_text", "feature_4_image",
                ],
                "company_title": "Four Why feature cards",
            },
            {
                "slug": "brief",
                "label": "Shortlist / rank / budget tools",
                "where": "Home /#brief",
                "kind": "sections",
                "keys": ["home_brief", "home_brief_swipe", "home_brief_rank", "home_brief_budget"],
            },
            {
                "slug": "tools",
                "label": "Map and calculators",
                "where": "Home /#tools",
                "kind": "sections",
                "keys": [
                    "home_tools",
                    "home_tools_panel",
                    "home_tool_emi",
                    "home_tool_trends",
                    "home_tool_compare",
                    "home_tool_roi",
                ],
            },
            {"slug": "launches", "label": "New launches banner", "where": "Home /#launches", "kind": "sections", "keys": ["home_launches"]},
            {"slug": "all-projects", "label": "All Projects under launches", "where": "Home /#all-projects", "kind": "sections", "keys": ["home_all_projects"]},
            {"slug": "catalog", "label": "Browse the catalog", "where": "Home /#catalog", "kind": "sections", "keys": ["home_catalog"]},
            {"slug": "metrics_heading", "label": "Numbers strip heading", "where": "Home /#credibility heading", "kind": "sections", "keys": ["home_metrics"]},
            {
                "slug": "metrics",
                "label": "Numbers strip figures",
                "where": "Home /#credibility numbers",
                "kind": "settings",
                "fields": [
                    "years_experience", "families_guided", "projects_covered", "sectors_covered",
                    "metric_label_years", "metric_label_families", "metric_label_projects", "metric_label_sectors",
                    "metrics_disclaimer",
                ],
            },
            {"slug": "reviews", "label": "Client reviews", "where": "Home /#testimonials", "kind": "sections", "keys": ["home_testimonials"]},
            {
                "slug": "insights",
                "label": "Insights, Guides and Stories",
                "where": "Home /#insights section + four cards",
                "kind": "home_insights",
                "keys": ["home_insights"],
            },
            {"slug": "visit", "label": "Schedule a visit band", "where": "Home /#visit", "kind": "sections", "keys": ["home_cta"]},
            {
                "slug": "brand",
                "label": "Company name in header and footer",
                "where": "Every public page",
                "kind": "settings",
                "fields": ["company_name", "tagline", "footer_blurb"],
            },
            {"slug": "seo", "label": "Browser tab for Home", "where": "Google snippet for /", "kind": "settings", "fields": ["seo_title", "seo_description"]},
            {"slug": "social", "label": "Map embed and social icons", "where": "Home map + footer icons", "kind": "settings", "fields": ["maps_embed_url", "instagram_url", "youtube_url", "facebook_url", "linkedin_url", "x_url"]},
        ],
    },
    {
        "slug": "properties",
        "label": "All Properties",
        "group": "Header ▸ Properties",
        "public_url": "/properties/",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "/properties/ top", "kind": "sections", "keys": ["listing_hero"]},
            listing_filter_part("listing_hero", "All Properties search + filter drawer only"),
            listing_cta_part("listing_hero_cta", "All Properties bottom banner only"),
        ],
    },
    {
        "slug": "buy",
        "label": "Buy Properties",
        "group": "Header ▸ Properties",
        "public_url": "/properties/?category=buy",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "Buy Properties page top", "kind": "sections", "keys": ["listing_buy"]},
            listing_filter_part("listing_buy", "Buy Properties search + filter drawer only"),
            listing_cta_part("listing_buy_cta", "Buy Properties bottom banner only"),
        ],
    },
    {
        "slug": "commercial",
        "label": "Commercial Properties",
        "group": "Header ▸ Properties",
        "public_url": "/properties/?category=commercial",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "Commercial Properties page top", "kind": "sections", "keys": ["listing_commercial"]},
            listing_filter_part("listing_commercial", "Commercial search + filter drawer only"),
            listing_cta_part("listing_commercial_cta", "Commercial bottom banner only"),
        ],
    },
    {
        "slug": "residencies",
        "label": "Luxury Residencies",
        "group": "Header ▸ Properties",
        "public_url": "/properties/?segment=residential",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "Luxury Residencies page top", "kind": "sections", "keys": ["listing_residencies"]},
            listing_filter_part("listing_residencies", "Luxury Residencies search + filter drawer only"),
            listing_cta_part("listing_residencies_cta", "Luxury Residencies bottom banner only"),
        ],
    },
    {
        "slug": "new-launch",
        "label": "New Launch",
        "group": "Header ▸ Projects",
        "public_url": "/properties/?possession=new",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "Projects ▸ New Launch", "kind": "sections", "keys": ["listing_new"]},
            listing_filter_part("listing_new", "New Launch search + filter drawer only"),
            listing_cta_part("listing_new_cta", "New Launch bottom banner only"),
        ],
    },
    {
        "slug": "pre-launch",
        "label": "Pre Launch",
        "group": "Header ▸ Projects",
        "public_url": "/properties/?possession=pre",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "Projects ▸ Pre Launch", "kind": "sections", "keys": ["listing_pre"]},
            listing_filter_part("listing_pre", "Pre Launch search + filter drawer only"),
            listing_cta_part("listing_pre_cta", "Pre Launch bottom banner only"),
        ],
    },
    {
        "slug": "ready",
        "label": "Ready to Move",
        "group": "Header ▸ Projects",
        "public_url": "/properties/?possession=ready",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "Projects ▸ Ready to Move", "kind": "sections", "keys": ["listing_ready"]},
            listing_filter_part("listing_ready", "Ready to Move search + filter drawer only"),
            listing_cta_part("listing_ready_cta", "Ready to Move bottom banner only"),
        ],
    },
    {
        "slug": "insights",
        "label": "Blogs and Insights",
        "group": "Header ▸ Insights",
        "public_url": "/insights/",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "/insights/ top", "kind": "sections", "keys": ["insights_hero"]},
            {"slug": "featured", "label": "Featured story heading", "where": "/insights/ featured", "kind": "sections", "keys": ["insights_featured"]},
            {"slug": "latest", "label": "Latest insights heading", "where": "/insights/ latest list", "kind": "sections", "keys": ["insights_latest"]},
            {"slug": "newsletter", "label": "Newsletter band", "where": "/insights/ newsletter", "kind": "sections", "keys": ["insights_newsletter"]},
        ],
    },
    {
        "slug": "market",
        "label": "Market Updates",
        "group": "Header ▸ Insights",
        "public_url": "/insights/?category=market-updates",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "Market Updates page top", "kind": "sections", "keys": ["insights_market"]},
            {"slug": "featured", "label": "Featured story heading", "where": "Market Updates featured", "kind": "sections", "keys": ["insights_market_featured"]},
            {"slug": "latest", "label": "Latest insights heading", "where": "Market Updates latest", "kind": "sections", "keys": ["insights_market_latest"]},
            {"slug": "newsletter", "label": "Newsletter band", "where": "Market Updates newsletter", "kind": "sections", "keys": ["insights_market_newsletter"]},
        ],
    },
    {
        "slug": "case-study",
        "label": "Case Study",
        "group": "Header ▸ Insights",
        "public_url": "/insights/?category=case-study",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "Case Study page top", "kind": "sections", "keys": ["insights_case"]},
            {"slug": "featured", "label": "Featured story heading", "where": "Case Study featured", "kind": "sections", "keys": ["insights_case_featured"]},
            {"slug": "latest", "label": "Latest insights heading", "where": "Case Study latest", "kind": "sections", "keys": ["insights_case_latest"]},
            {"slug": "newsletter", "label": "Newsletter band", "where": "Case Study newsletter", "kind": "sections", "keys": ["insights_case_newsletter"]},
        ],
    },
    {
        "slug": "stories",
        "label": "Web Stories",
        "group": "Header ▸ Insights",
        "public_url": "/web-stories/",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "/web-stories/ top", "kind": "sections", "keys": ["stories_hero"]},
            {"slug": "featured", "label": "Featured stories heading", "where": "/web-stories/ featured", "kind": "sections", "keys": ["stories_featured"]},
            {"slug": "all", "label": "All stories heading", "where": "/web-stories/ grid", "kind": "sections", "keys": ["stories_all"]},
        ],
    },
    {
        "slug": "about",
        "label": "About Us",
        "group": "Header ▸ About Us",
        "public_url": "/about-us/",
        "perm": "realty.change_companypage",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and headline", "where": "/about-us/ top", "kind": "company", "fields": ["about_hero_image", "about_hero_title", "about_hero_subtitle"]},
            {"slug": "mission", "label": "Mission, vision, values, commitment", "where": "About, four cards near the top", "kind": "company", "fields": ["mission", "vision", "values_text", "commitment"]},
            {"slug": "who", "label": "Who we are", "where": "About story block", "kind": "company", "fields": ["who_heading", "who_video_label", "who_we_are", "who_image", "who_video_url"]},
            {"slug": "why", "label": "Why HouseThat cards", "where": "About and Home /#why", "kind": "company", "fields": [
                "feature_1_title", "feature_1_text", "feature_1_image",
                "feature_2_title", "feature_2_text", "feature_2_image",
                "feature_3_title", "feature_3_text", "feature_3_image",
                "feature_4_title", "feature_4_text", "feature_4_image",
            ]},
            {"slug": "journey", "label": "Our Journey timeline", "where": "/about-us/ timeline", "kind": "milestones", "company_fields": ["journey_heading", "journey_lead"], "company_title": "Journey section heading"},
            {"slug": "team", "label": "Leadership team", "where": "/about-us/ team", "kind": "team", "company_fields": ["team_heading", "team_lead"], "company_title": "Team section heading"},
            {
                "slug": "stats",
                "label": "Stats strip labels (shared with Home)",
                "where": "About stats + Home /#credibility",
                "kind": "settings",
                "fields": [
                    "years_experience", "families_guided", "projects_covered", "sectors_covered",
                    "metric_label_years", "metric_label_families", "metric_label_projects", "metric_label_sectors",
                ],
            },
            {"slug": "seo", "label": "Browser tab for About", "where": "Google snippet for /about-us/", "kind": "company", "fields": ["about_seo_title", "about_seo_description"]},
        ],
    },
    {
        "slug": "contact",
        "label": "Contact Us",
        "group": "Header ▸ About Us",
        "public_url": "/contact-us/",
        "perm": "realty.change_companypage",
        "parts": [
            {"slug": "details", "label": "Phone, email, address, WhatsApp", "where": "Contact page, header and footer", "kind": "contact_site", "fields": ["phone", "email", "address", "whatsapp_number", "maps_embed_url"]},
            {"slug": "banner", "label": "Contact banner, hours and map pin", "where": "/contact-us/ only", "kind": "contact_page", "fields": ["contact_hero_image", "contact_hero_title", "contact_hero_subtitle", "office_hours", "latitude", "longitude", "contact_seo_title", "contact_seo_description"]},
            {"slug": "chrome", "label": "Reach cards, form, FAQ and map chrome", "where": "/contact-us/ cards + form + map", "kind": "company", "fields": [
                "contact_call_title", "contact_email_title", "contact_visit_title",
                "contact_chat_title", "contact_chat_text", "contact_form_title",
                "contact_faq_title", "contact_faq_lead",
                "contact_map_title", "contact_map_link_label",
            ]},
            {"slug": "faqs", "label": "FAQs", "where": "/contact-us/ questions", "kind": "faqs"},
        ],
    },
    {
        "slug": "builders",
        "label": "Builders list",
        "group": "Other public pages",
        "public_url": "/builders/",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "/builders/ top", "kind": "sections", "keys": ["builders_hero"]},
            {"slug": "featured", "label": "Featured builders heading", "where": "/builders/ featured", "kind": "sections", "keys": ["builders_featured"]},
            {"slug": "directory", "label": "All builders heading", "where": "/builders/ directory", "kind": "sections", "keys": ["builders_directory"]},
            {"slug": "cta", "label": "Bottom banner", "where": "Builders pages bottom", "kind": "sections", "keys": ["builders_cta"]},
        ],
    },
    {
        "slug": "compare",
        "label": "Compare Properties",
        "group": "Other public pages",
        "public_url": "/compare/",
        "perm": "realty.change_sitesetting",
        "parts": [
            {"slug": "banner", "label": "Top banner — photo and heading", "where": "/compare/ top", "kind": "sections", "keys": ["compare_hero"]},
            {"slug": "points", "label": "Hero benefit chips", "where": "/compare/ chips", "kind": "sections", "keys": ["compare_points"]},
            {"slug": "picker", "label": "Add properties block", "where": "/compare/ picker", "kind": "sections", "keys": ["compare_picker"]},
            {"slug": "highlights", "label": "Key highlights", "where": "/compare/ highlights", "kind": "sections", "keys": ["compare_highlights"]},
            {"slug": "advice", "label": "Still deciding aside", "where": "/compare/ advice", "kind": "sections", "keys": ["compare_advice"]},
            {"slug": "cta", "label": "Bottom banner", "where": "/compare/ bottom", "kind": "sections", "keys": ["compare_cta"]},
        ],
    },
    {
        "slug": "terms",
        "label": "Terms and Conditions",
        "group": "Other public pages",
        "public_url": "/terms-and-conditions/",
        "perm": "realty.change_companypage",
        "parts": [
            {"slug": "banner", "label": "Hero title and subtitle", "where": "/terms-and-conditions/ top", "kind": "company", "fields": ["terms_hero_title", "terms_hero_subtitle"]},
            {"slug": "copy", "label": "Legal copy", "where": "/terms-and-conditions/", "kind": "company", "fields": ["terms_body", "terms_effective", "terms_updated", "terms_seo_title", "terms_seo_description"]},
        ],
    },
    {
        "slug": "privacy",
        "label": "Privacy Policy",
        "group": "Other public pages",
        "public_url": "/privacy-policy/",
        "perm": "realty.change_companypage",
        "parts": [
            {"slug": "banner", "label": "Hero title and subtitle", "where": "/privacy-policy/ top", "kind": "company", "fields": ["privacy_hero_title", "privacy_hero_subtitle"]},
            {"slug": "copy", "label": "Legal copy", "where": "/privacy-policy/", "kind": "company", "fields": ["privacy_body", "privacy_effective", "privacy_updated", "privacy_seo_title", "privacy_seo_description"]},
        ],
    },
    {
        "slug": "disclaimer",
        "label": "Disclaimer",
        "group": "Other public pages",
        "public_url": "/disclaimer/",
        "perm": "realty.change_companypage",
        "parts": [
            {"slug": "banner", "label": "Hero title and subtitle", "where": "/disclaimer/ top", "kind": "company", "fields": ["disclaimer_hero_title", "disclaimer_hero_subtitle"]},
            {"slug": "copy", "label": "Legal copy", "where": "/disclaimer/", "kind": "company", "fields": ["disclaimer_body", "disclaimer_effective", "disclaimer_updated", "disclaimer_seo_title", "disclaimer_seo_description"]},
        ],
    },
]


def _letter(index):
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    if index < 26:
        return alphabet[index]
    return alphabet[index // 26 - 1] + alphabet[index % 26]


def _labeled(index, name):
    return f"{_letter(index)}. {name}"


def _category_website_pages():
    """Per-category marketing pages (independent of Home and main Insights)."""
    try:
        from realty.models import InsightCategory

        InsightCategory.ensure_defaults()
        pages = []
        for cat in InsightCategory.objects.filter(is_enabled=True).order_by("display_order", "name"):
            if cat.slug == "all":
                continue
            if cat.kind == InsightCategory.KIND_STORY:
                continue
            pages.append(
                {
                    "slug": f"insight-cat-{cat.slug}",
                    "label": f"Category · {cat.name}",
                    "group": "Insights ▸ Categories",
                    "public_url": cat.public_list_path(),
                    "perm": "realty.change_sitesetting",
                    "parts": [
                        {
                            "slug": "banner",
                            "label": "Category banner and empty state",
                            "where": f"{cat.public_list_path()} marketing chrome",
                            "kind": "insight_category",
                            "category_id": cat.pk,
                        },
                    ],
                }
            )
        return pages
    except Exception:
        return []


def all_website_pages():
    return list(WEBSITE_PAGES) + _category_website_pages()


def page_by_slug(slug):
    pages = all_website_pages()
    match = next((item for item in pages if item["slug"] == slug), None)
    return match or next(item for item in pages if item["slug"] == "home")


def part_by_slug(page, slug):
    parts = page["parts"]
    match = next((item for item in parts if item["slug"] == slug), None)
    return match or parts[0]


def website_href(page_slug, part_slug):
    from django.urls import reverse

    return f"{reverse('crm:website_content')}?page={page_slug}&part={part_slug}"


def _chunk_text(*values):
    parts = []
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            parts.append(text)
    return " ".join(parts)


def part_search_text(part_def):
    """Build a searchable blob of labels + live CMS content for one page part."""
    from realty.models import CompanyPage, ListingPageChrome, SiteSection, SiteSetting

    bits = [
        part_def.get("slug", ""),
        part_def.get("label", ""),
        part_def.get("where", ""),
        part_def.get("kind", ""),
        part_def.get("chrome_key", ""),
    ]
    fields = part_def.get("fields") or []
    keys = part_def.get("keys") or []
    company_fields = part_def.get("company_fields") or []
    bits.extend(fields)
    bits.extend(keys)
    bits.extend(company_fields)
    bits.append(part_def.get("company_title") or "")

    kind = part_def.get("kind")
    try:
        if kind in {"settings", "contact_site"} and fields:
            settings = SiteSetting.load()
            for name in fields:
                bits.append(_chunk_text(getattr(settings, name, "")))
        if kind == "listing_chrome":
            chrome = ListingPageChrome.load(part_def.get("chrome_key") or "listing_hero")
            bits.append(str(chrome))
            for name in fields or LISTING_CHROME_FIELDS:
                bits.append(_chunk_text(getattr(chrome, name, "")))
        if kind == "home_insights":
            from realty.models import HomeInsightCard

            HomeInsightCard.ensure_defaults()
            for card in HomeInsightCard.objects.all()[:12]:
                bits.append(_chunk_text(card.label, card.title, card.description, card.cta_label))
            if keys:
                for section in SiteSection.objects.filter(key__in=keys):
                    bits.append(_chunk_text(section.eyebrow, section.title, section.body, section.link_label))
        if kind == "insight_category":
            from realty.models import InsightCategory

            cat = InsightCategory.objects.filter(pk=part_def.get("category_id")).first()
            if cat:
                bits.append(
                    _chunk_text(
                        cat.name,
                        cat.slug,
                        cat.hero_title,
                        cat.hero_subtitle,
                        cat.empty_title,
                        cat.empty_body,
                        cat.cta_label,
                    )
                )
        if kind == "sections" and keys:
            for section in SiteSection.objects.filter(key__in=keys):
                bits.append(
                    _chunk_text(
                        section.key,
                        section.get_key_display(),
                        section.eyebrow,
                        section.title,
                        section.body,
                        getattr(section, "link_label", ""),
                    )
                )
        if (kind == "company" or company_fields) and (fields or company_fields):
            company = CompanyPage.load()
            for name in fields + company_fields:
                bits.append(_chunk_text(getattr(company, name, "")))
        if kind == "contact_page" and fields:
            company = CompanyPage.load()
            for name in fields:
                bits.append(_chunk_text(getattr(company, name, "")))
    except Exception:
        # Picker must still render if DB is mid-migrate.
        pass

    blob = " ".join(bit for bit in bits if bit)
    return " ".join(blob.casefold().split())


def page_search_text(page_def):
    """Aggregate searchable content for one Website pages entry."""
    bits = [page_def.get("slug", ""), page_def.get("label", ""), page_def.get("group", "")]
    for part in page_def.get("parts") or []:
        bits.append(part_search_text(part))
    return " ".join(bit for bit in bits if bit)


def picker_context(page, part):
    pages_az = sorted(all_website_pages(), key=lambda item: item["label"].casefold())
    page_options = [
        {
            "slug": item["slug"],
            "label": _labeled(index, item["label"]),
            "href": website_href(item["slug"], item["parts"][0]["slug"]),
            "active": item["slug"] == page["slug"],
            "search_text": page_search_text(item),
        }
        for index, item in enumerate(pages_az)
    ]
    page_index = next(i for i, item in enumerate(pages_az) if item["slug"] == page["slug"])
    part_index = next(i for i, item in enumerate(page["parts"]) if item["slug"] == part["slug"])
    parts = [
        {
            "slug": item["slug"],
            "label": _labeled(index, item["label"]),
            "href": website_href(page["slug"], item["slug"]),
            "active": item["slug"] == part["slug"],
            "search_text": part_search_text(item),
        }
        for index, item in enumerate(page["parts"])
    ]
    return {
        "page_label": _labeled(page_index, page["label"]),
        "part_label": _labeled(part_index, part["label"]),
        "where": part["where"],
        "public_url": page["public_url"],
        "form_action": website_href(page["slug"], part["slug"]),
        "page_slug": page["slug"],
        "part_slug": part["slug"],
        "groups": [{"label": "All pages A–Z", "pages": page_options}],
        "parts": parts,
    }
