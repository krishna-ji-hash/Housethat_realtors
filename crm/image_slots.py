"""Where each CRM image upload appears on the public website.

Single-slot images (blog cover, OG, logo…) get a category chip + destination.
Property multi-gallery uses ProjectImage.category separately.
"""

# field_name -> (category label, where it shows)
DEFAULT_IMAGE_SLOTS = {
    "image": ("Featured image", "Public card / page hero"),
    "og_image": ("SEO · OG image", "WhatsApp / Facebook / Twitter share preview"),
    "logo": ("Brand · Logo", "Site header + Organization schema"),
    "favicon": ("Brand · Favicon", "Browser tab icon"),
    "default_og_image": ("SEO · Default OG", "Share image when a page has no custom OG"),
    "hero_image": ("Home · Hero banner", "Homepage top banner"),
    "cover": ("Cover / hero", "Public page hero"),
    "photo": ("Profile photo", "Public testimonial / team card"),
    "brochure": ("Brochure PDF", "Download on public page"),
    "master_plan": ("Master Plan", "Property page → #master-plan"),
    "about_hero_image": ("About · Banner", "/about-us/ top banner"),
    "who_image": ("About · Who we are", "/about-us/ + home Why HouseThat"),
    "feature_1_image": ("About · Feature 1", "/about-us/ feature cards"),
    "feature_2_image": ("About · Feature 2", "/about-us/ feature cards"),
    "feature_3_image": ("About · Feature 3", "/about-us/ feature cards"),
    "feature_4_image": ("About · Feature 4", "/about-us/ feature cards"),
    "contact_hero_image": ("Contact · Banner", "/contact-us/ top banner"),
}

# Form class name -> overrides (more precise destinations)
FORM_IMAGE_SLOTS = {
    "ProjectForm": {
        "og_image": ("SEO · OG image", "Property share preview; blank → Cover / gallery"),
    },
    "ArticleForm": {
        "banner_image": ("Banner (WebP)", "Article page top hero banner only"),
        "image": ("Article image", "Insights listing cards + image above article body"),
        "og_image": ("SEO · OG image", "WhatsApp / Facebook / Twitter share; blank → Article image"),
    },
    "BuilderForm": {
        "logo": ("Builder · Logo", "Builder cards + /builders/… page"),
        "cover": ("Builder · Cover", "Builder page hero banner"),
    },
    "LocationForm": {
        "image": ("Sector · Cover", "/locations/… hero + home location cards"),
    },
    "LocationAmenityForm": {
        "image": ("Nearby place photo", "Sector page → Nearby places"),
    },
    "FloorPlanForm": {
        "image": ("Price & Plans", "Property page → #pricing floor-plan card"),
    },
    "ConstructionUpdateForm": {
        "image": ("Construction update", "Project page → construction updates"),
    },
    "StorySlideForm": {
        "image": ("Story slide", "/web-stories/… full-screen slide"),
    },
    "TestimonialForm": {
        "photo": ("Reviewer photo", "Homepage testimonials"),
    },
    "TeamMemberForm": {
        "photo": ("Team photo", "/about-us/ leadership"),
    },
    "SiteSettingForm": {
        "hero_image": ("Home · Hero banner", "Homepage top banner"),
    },
    "GlobalSEOSettingsForm": {
        "logo": ("Brand · Logo", "Header + Organization schema"),
        "favicon": ("Brand · Favicon", "Browser tab icon"),
        "default_og_image": ("SEO · Default OG", "Fallback share image sitewide"),
        "hero_image": ("Home · Hero banner", "Homepage top banner"),
    },
    "CompanyPageForm": {
        "about_hero_image": ("About · Banner", "/about-us/ top"),
        "who_image": ("About · Who we are", "/about-us/ + home"),
        "feature_1_image": ("About · Feature 1", "/about-us/ features"),
        "feature_2_image": ("About · Feature 2", "/about-us/ features"),
        "feature_3_image": ("About · Feature 3", "/about-us/ features"),
        "feature_4_image": ("About · Feature 4", "/about-us/ features"),
        "contact_hero_image": ("Contact · Banner", "/contact-us/ top"),
    },
    "ContactPageForm": {
        "contact_hero_image": ("Contact · Banner", "/contact-us/ top"),
    },
    "SiteSectionForm": {
        "image": ("Website block image", "CMS section on the matching public page"),
    },
    "ProjectSiteForm": {
        "master_plan": ("Master Plan", "Property / project page → #master-plan"),
    },
}


def slot_for(form, field_name):
    """Return (label, where) for an image field on this form, or None."""
    form_name = form.__class__.__name__
    overrides = FORM_IMAGE_SLOTS.get(form_name) or {}
    if field_name in overrides:
        return overrides[field_name]
    return DEFAULT_IMAGE_SLOTS.get(field_name)
