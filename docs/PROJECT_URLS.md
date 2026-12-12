# Project URL architecture

## Primary canonical URL

- Public detail (canonical): `/properties/<slug>/` — route name `project_detail`
- `Project.get_absolute_url()` returns this path
- Property cards, listing, favorites, compare, breadcrumbs and CRM “view on website” links use `get_absolute_url()`

## Showcase URL

- Showcase experience: `/project/<slug>/` — route name `project_page`
- Distinct template (`realty/project_page.html`) with inventory towers/units, construction updates and a different layout from the property detail page
- Serves `rel="canonical"` pointing at `/properties/<slug>/`
- Serves `robots: noindex,follow` so the showcase is not indexed as a duplicate

## Recommendation

Do **not** hard-301 `/project/` → `/properties/` while the showcase remains a distinct experience. Keeping noindex + canonical preserves backlinks and avoids removing useful inventory/showcase UI.

A hard 301 is a **business decision** only if product owners decide the showcase should be retired.

## Sitemap and visibility

- Sitemaps include published, non-archived projects at the canonical `/properties/<slug>/` URL only
- Unpublished, draft, archived and deleted projects stay out of public listing, search and sitemap
