"""Generate Phase 3 markdown/CSV reports from phase3_audit.json. Read-only."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

RAW = Path(__file__).resolve().parent
ROOT = RAW.parent
DATA = json.loads((RAW / "phase3_audit.json").read_text(encoding="utf-8"))


def w(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def project_missing(p):
    fs = p["field_status"]
    missing_req = []
    missing_opt = []
    for k, v in fs.items():
        if v in {"Missing", "Incomplete", "Invalid"}:
            if k in {"cover_image", "description", "rera_number", "floor_plans", "amenities", "seo_title", "seo_description", "gallery_images", "brochure", "master_plan", "possession_date"}:
                missing_opt.append(f"{k} ({v})")
            if k in {"name", "slug", "builder", "location", "price_from", "configuration_bhk"}:
                missing_req.append(f"{k} ({v})")
    if not (p.get("rera_number") or "").strip():
        missing_opt.append("rera_number (Missing)")
    if p["rera_number"] and not p["rera_verified_at"]:
        missing_opt.append("rera_verified_at (Requires verification)")
    if p["description_len"] < 40:
        missing_opt.append("description (Incomplete/short)")
    if p["image_count"] == 0:
        missing_opt.append("gallery_images (Missing)")
    if p["floor_plan_count"] == 0:
        missing_opt.append("floor_plans (Missing)")
    if p["amenity_count"] == 0:
        missing_opt.append("amenities (Missing)")
    if not (p.get("seo_title") or "").strip():
        missing_opt.append("seo_title (Missing)")
    if not (p.get("seo_description") or "").strip():
        missing_opt.append("seo_description (Missing)")
    return missing_req, missing_opt


def looks_test_or_junk(name: str) -> bool:
    n = (name or "").strip().lower()
    if not n:
        return True
    if n in {"live", "l", "b", "probb", "probl", "gtrghtr"}:
        return True
    if n.startswith("test "):
        return True
    if "test project" in n or "test green" in n or "test developer" in n:
        return True
    if "lorem" in n or "ipsum" in n:
        return True
    if len(n) > 80 and " " in n and any(x in n for x in ("quidem", "voluptas", "molestiae", "animi", "facil is", "facilis")):
        return True
    if any(x in n for x in ("quidem", "voluptas", "molestiae", "animi et", "tempor quia", "cupiditate", "cum quibusdam")):
        return True
    return False


def readiness_label(p):
    if looks_test_or_junk(p["name"]) or looks_test_or_junk(p["builder"]) or looks_test_or_junk(p["location"]):
        return "REQUIRES VERIFICATION / LIKELY TEST DATA"
    _, opt = project_missing(p)
    if not (p.get("rera_number") or "").strip():
        return "CONTENT AVAILABLE BUT REQUIRES VERIFICATION"
    if p["rera_number"] and not p["rera_verified_at"]:
        return "CONTENT AVAILABLE BUT REQUIRES VERIFICATION"
    if p["description_len"] < 40 or not p.get("cover") or p["image_count"] == 0:
        return "PARTIALLY COMPLETE"
    if opt:
        return "PARTIALLY COMPLETE"
    return "APPROVAL REQUIRED"  # still needs human publish approval even if full


def master_csv():
    path = ROOT / "CONTENT_INVENTORY_MASTER.csv"
    rows = []
    for p in DATA["projects"]:
        req, opt = project_missing(p)
        media_miss = []
        if not p.get("cover"):
            media_miss.append("cover")
        if p["image_count"] == 0:
            media_miss.append("gallery")
        if p["floor_plan_count"] == 0:
            media_miss.append("floor_plans")
        if not p.get("brochure"):
            media_miss.append("brochure")
        seo = "OK" if (p.get("seo_title") and p.get("seo_description")) else "Missing metadata"
        rows.append({
            "Record ID": p["id"],
            "Module": "Project",
            "Record name": p["name"],
            "Slug": p["slug"],
            "Existing publication status": p["publication_status"],
            "Content completeness": readiness_label(p),
            "Missing required information": "; ".join(req) or "",
            "Missing optional information": "; ".join(opt) or "",
            "Missing media": "; ".join(media_miss) or "",
            "SEO status": seo,
            "Verification status": "RERA unverified" if (p.get("rera_number") and not p.get("rera_verified_at")) else ("No RERA on file" if not p.get("rera_number") else "Has RERA date"),
            "Recommended action": "Review in CRM; do not invent data; approve placements separately",
            "Priority": "High" if not looks_test_or_junk(p["name"]) else "Low (test/junk candidate)",
            "Approval required": "Yes",
        })
    for b in DATA["builders"]:
        miss = []
        if b["about_len"] < 40:
            miss.append("about")
        if b["logo_status"] != "Available":
            miss.append("logo")
        if b["cover_status"] != "Available":
            miss.append("cover")
        if not (b.get("seo_title") or "").strip():
            miss.append("seo_title")
        rows.append({
            "Record ID": b["id"],
            "Module": "Builder",
            "Record name": b["name"],
            "Slug": b["slug"],
            "Existing publication status": "published" if b["is_published"] else "unpublished",
            "Content completeness": "REQUIRES VERIFICATION / LIKELY TEST DATA" if looks_test_or_junk(b["name"]) else ("PARTIALLY COMPLETE" if miss else "APPROVAL REQUIRED"),
            "Missing required information": "",
            "Missing optional information": "; ".join(miss),
            "Missing media": "; ".join([x for x in miss if x in {"logo", "cover"}]),
            "SEO status": "OK" if b.get("seo_title") and b.get("seo_description") else "Missing metadata",
            "Verification status": "Stats unverified" if (b["years_in_business"] or b["projects_delivered"]) and not b.get("stats_source") else "No fabricated stats present",
            "Recommended action": "Complete profile from verified developer materials only",
            "Priority": "High" if b["associated_projects"] and not looks_test_or_junk(b["name"]) else "Low",
            "Approval required": "Yes",
        })
    for loc in DATA["locations"]:
        miss = []
        for key in ("about", "highlights", "reasons", "infrastructure", "landmarks", "hero_image", "gallery", "seo_title", "seo_description"):
            st = loc["field_status"].get(key)
            if st in {"Missing", "Not applicable", "Incomplete"}:
                # treat empty sector CMS as missing content
                if key in {"about", "highlights", "reasons", "infrastructure", "landmarks", "hero_image", "gallery", "seo_title", "seo_description"}:
                    if loc.get("about_len", 0) == 0 and key == "about":
                        miss.append("about")
                    elif key == "hero_image" and loc["image_status"] != "Available":
                        miss.append("hero_image")
                    elif key == "gallery" and loc["gallery_count"] == 0:
                        miss.append("gallery")
                    elif key == "seo_title" and not (loc.get("seo_title") or "").strip():
                        miss.append("seo_title")
                    elif key == "seo_description" and not (loc.get("seo_description") or "").strip():
                        miss.append("seo_description")
                    elif key in {"highlights", "reasons", "infrastructure", "landmarks"} and loc.get(f"{key}_len", 0) == 0:
                        miss.append(key)
        rows.append({
            "Record ID": loc["id"],
            "Module": "Location/Sector",
            "Record name": loc["name"],
            "Slug": loc["slug"],
            "Existing publication status": "featured" if loc["is_featured"] else "listed",
            "Content completeness": "REQUIRES VERIFICATION / LIKELY TEST DATA" if looks_test_or_junk(loc["name"]) else ("MISSING CONTENT" if miss else "PARTIALLY COMPLETE"),
            "Missing required information": "",
            "Missing optional information": "; ".join(sorted(set(miss))),
            "Missing media": "; ".join([m for m in miss if m in {"hero_image", "gallery"}]),
            "SEO status": "OK" if loc.get("seo_title") and loc.get("seo_description") else "Missing metadata",
            "Verification status": "No invented distances/metro claims present in DB fields (mostly empty)",
            "Recommended action": "Populate Sector CMS from verified local research only",
            "Priority": "High" if loc["is_featured"] or loc["project_count"] else "Low",
            "Approval required": "Yes",
        })
    for a in DATA["articles"]:
        miss = []
        if a["excerpt_len"] < 20:
            miss.append("excerpt")
        if a["body_len"] < 100 and not a["is_story"]:
            miss.append("body")
        if a["cover_status"] != "Available":
            miss.append("cover")
        if a["is_story"] and a["slide_count"] == 0:
            miss.append("slides")
        if not a["author_name"]:
            miss.append("author")
        if not (a.get("seo_title") or "").strip():
            miss.append("seo_title")
        rows.append({
            "Record ID": a["id"],
            "Module": "Web Story" if a["is_story"] else "Article",
            "Record name": a["title"],
            "Slug": a["slug"],
            "Existing publication status": a["status"] + ("/published_flag" if a["published"] else "/unpublished_flag"),
            "Content completeness": "MISSING CONTENT" if looks_test_or_junk(a["title"]) or a["title"] == "fddfbffbvd" else ("PARTIALLY COMPLETE" if miss else "CONTENT AVAILABLE BUT REQUIRES VERIFICATION"),
            "Missing required information": "; ".join(miss),
            "Missing optional information": "",
            "Missing media": "; ".join([m for m in miss if m in {"cover", "slides"}]),
            "SEO status": "OK" if a.get("seo_title") and a.get("seo_description") else "Missing metadata",
            "Verification status": "Review factual claims before promoting",
            "Recommended action": "Keep draft junk unpublished; verify luxury/market claims on published pieces",
            "Priority": "Medium" if a["published"] else "Low",
            "Approval required": "Yes",
        })
    rows.append({
        "Record ID": "N/A",
        "Module": "Testimonials",
        "Record name": "(none)",
        "Slug": "",
        "Existing publication status": "empty",
        "Content completeness": "MISSING CONTENT",
        "Missing required information": "No testimonial records",
        "Missing optional information": "",
        "Missing media": "",
        "SEO status": "Not applicable",
        "Verification status": "Do not invent testimonials",
        "Recommended action": "Keep homepage testimonials hidden via existing empty-state behaviour",
        "Priority": "Medium",
        "Approval required": "Yes before publishing any real reviews",
    })
    cp = DATA["company"]["company_page"]
    rows.append({
        "Record ID": "CompanyPage",
        "Module": "Company pages",
        "Record name": "About/Contact/Legal",
        "Slug": "",
        "Existing publication status": "live pages",
        "Content completeness": "PARTIALLY COMPLETE",
        "Missing required information": "",
        "Missing optional information": "; ".join(
            [x for x, ok in [
                ("privacy_body empty", cp["privacy_len"] == 0),
                ("terms_body empty", cp["terms_len"] == 0),
                ("about_seo_title empty", not (cp.get("about_seo_title") or "").strip()),
                ("contact_seo_title empty", not (cp.get("contact_seo_title") or "").strip()),
            ] if ok]
        ),
        "Missing media": "",
        "SEO status": "Partial",
        "Verification status": "Disclaimer present; privacy/terms empty — legal approval required before drafting",
        "Recommended action": "Do not auto-fill legal pages",
        "Priority": "High",
        "Approval required": "Yes",
    })
    for sec in DATA["company"]["site_sections"]:
        rows.append({
            "Record ID": sec.get("key"),
            "Module": "Website section",
            "Record name": sec.get("title") or sec.get("key"),
            "Slug": sec.get("key"),
            "Existing publication status": "enabled" if sec.get("is_enabled") else "disabled",
            "Content completeness": "APPROVAL REQUIRED",
            "Missing required information": "",
            "Missing optional information": "Review copy vs inventory reality",
            "Missing media": "",
            "SEO status": "Not applicable",
            "Verification status": "CMS section exists",
            "Recommended action": "Confirm section enabled state matches available inventory",
            "Priority": "Medium",
            "Approval required": "Yes before changing visibility",
        })

    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return path, len(rows)


def project_checklist():
    lines = [
        "# Project Content Checklist",
        "",
        "Generated from live database (read-only audit). **No content was modified.**",
        "",
        "CRM update path for each project: Dashboard → Properties → open project → section tabs "
        "(`/dashboard/projects/<slug>/`).",
        "",
    ]
    for p in DATA["projects"]:
        req, opt = project_missing(p)
        lines += [
            f"## {p['name']}",
            "",
            f"- **Slug:** `{p['slug']}`",
            f"- **Builder / Location:** {p['builder']} / {p['location']}",
            f"- **Category / status:** {p['category']} / {p['status']} / type `{p['property_type']}`",
            f"- **Publication:** `{p['publication_status']}` (is_published={p['is_published']})",
            f"- **Price from:** {p['price_from']} | **BHK:** {p['bhk']} | **Area:** {p['area_sqft']}",
            f"- **RERA:** `{p['rera_number'] or '(blank)'}` | verified_at: `{p['rera_verified_at'] or '(blank)'}`",
            f"- **Possession:** date `{p['possession_date'] or '(blank)'}` note `{p['possession_note'] or '(blank)'}`",
            f"- **Media:** cover `{'yes' if p.get('cover') else 'no'}`; gallery {p['image_count']} (broken {p['image_files_broken']}); floor plans {p['floor_plan_count']}; brochure `{'yes' if p.get('brochure') else 'no'}`",
            f"- **Amenities / specs:** {p['amenity_count']} / {p['spec_count']}",
            f"- **Placements:** {p['placements'] or 'none'}",
            f"- **SEO title/desc set:** {bool(p.get('seo_title'))} / {bool(p.get('seo_description'))}",
            f"- **Readiness:** {readiness_label(p)}",
            f"- **CRM:** `{p['crm_edit_url']}`",
            "",
            "### Available information",
            f"- Title, slug, builder, location, transaction category, construction status, price_from, configuration present in DB.",
            f"- Description length: {p['description_len']} chars; short_description: `{ (p.get('short_description') or '')[:120] }`",
            "",
            "### Missing / incomplete",
        ]
        for item in (req + opt) or ["(none flagged beyond verification needs)"]:
            lines.append(f"- {item}")
        lines += [
            "",
            "### Required from HouseThat team (manual)",
            "- Verified RERA number + portal confirmation date (do not invent).",
            "- Approved brochure PDF and floor plans if marketed publicly.",
            "- Confirmed possession window from developer docs.",
            "- Professional long description only if sourced from approved collateral.",
            "- Alt text for cover/gallery where missing.",
            "",
            "### Homepage placement recommendation",
        ]
        if looks_test_or_junk(p["name"]):
            lines.append("- **Recommend:** remove from `home_featured` / `home_launches` (test/junk candidate). Keep off homepage until replaced with real inventory. **Approval required.**")
        elif p["name"].startswith("Prestige Bougainvillea"):
            lines.append("- **Recommend:** keep `home_featured` + `properties` + `sector` + `builder`; consider `home_launches` only if officially a launch. Priority ~10–20. **Approval required.**")
        else:
            lines.append("- **Recommend:** prefer `properties` + `sector` (+ `builder` if builder page is ready). Avoid homepage featured until RERA/media verified. **Approval required.**")
        lines.append("")
    w(ROOT / "PROJECT_CONTENT_CHECKLIST.md", "\n".join(lines))


def builder_audit():
    lines = [
        "# Builder Content Audit",
        "",
        "Read-only. Do not fabricate developer statistics.",
        "",
        f"Builders in DB: **{len(DATA['builders'])}**",
        "",
    ]
    for b in DATA["builders"]:
        lines += [
            f"## {b['name']}",
            f"- Slug: `{b['slug']}` | published={b['is_published']} | featured={b['is_featured']} | linked projects={b['associated_projects']}",
            f"- About length: {b['about_len']} | tagline: `{b.get('tagline') or ''}`",
            f"- Logo: {b['logo_status']} | Cover: {b['cover_status']}",
            f"- Stats: years={b['years_in_business']} delivered_projects={b['projects_delivered']} homes={b['homes_delivered']} source=`{b.get('stats_source') or ''}`",
            f"- SEO title/desc: `{b.get('seo_title') or ''}` / `{b.get('seo_description') or ''}`",
            f"- Junk/test name heuristic: {looks_test_or_junk(b['name'])}",
            f"- CRM: `{b['crm_edit_url']}`",
            f"- Gaps: complete about, logo, cover, SEO from verified materials only; leave stats blank unless sourced.",
            "",
        ]
    w(ROOT / "BUILDER_CONTENT_AUDIT.md", "\n".join(lines))


def location_audit():
    lines = [
        "# Location / Sector CMS Content Audit",
        "",
        "Sector CMS is Location-based. Empty sections are acceptable until verified copy exists.",
        "",
        f"Locations: **{len(DATA['locations'])}**",
        "",
    ]
    # detect duplicate empty patterns
    lines.append("## Cross-location note")
    lines.append("- Most locations currently share the same empty CMS profile (no about/highlights/infrastructure). That is duplication of *emptiness*, not duplicated prose.")
    lines.append("- Do not copy one sector's invented connectivity text to another.")
    lines.append("")
    for loc in DATA["locations"]:
        lines += [
            f"## {loc['name']} ({loc['city']})",
            f"- Slug `{loc['slug']}` | featured={loc['is_featured']} | order={loc['display_order']} | projects={loc['project_count']}",
            f"- Hero title: `{loc.get('hero_title') or ''}` | image: {loc['image_status']}",
            f"- about/highlights/reasons/infrastructure/landmarks lengths: {loc['about_len']}/{loc['highlights_len']}/{loc['reasons_len']}/{loc['infrastructure_len']}/{loc['landmarks_len']}",
            f"- gallery={loc['gallery_count']} faqs={loc['faq_count']}",
            f"- SEO title/desc: `{loc.get('seo_title') or ''}` / `{loc.get('seo_description') or ''}`",
            f"- Section visibility flags: {loc['section_flags']}",
            f"- Junk/test heuristic: {looks_test_or_junk(loc['name'])}",
            f"- CRM Sector Page Manager: `{loc['crm_edit_url']}`",
            "- **Manual requirements:** verified overview, infrastructure (label existing vs proposed), landmarks without invented distances, hero image, SEO fields.",
            "",
        ]
    w(ROOT / "LOCATION_CONTENT_AUDIT.md", "\n".join(lines))


def homepage_plan():
    lines = [
        "# Homepage Placement Plan (Recommendations Only)",
        "",
        "**No placements were changed.** Approval required before CRM updates.",
        "",
        "## Current enabled placements by section",
        "",
    ]
    for section, items in sorted(DATA["placements"].items()):
        lines.append(f"### `{section}` ({len(items)})")
        for it in items:
            lines.append(f"- {it['project']} (`{it['slug']}`) priority={it['priority']} status={it['publication_status']}")
        if not items:
            lines.append("- (empty)")
        lines.append("")
    lines += [
        "## Recommended placement matrix",
        "",
        "| Project | Existing enabled | Recommended | Priority | Reason | Pub status | Approval |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in DATA["projects"]:
        enabled = [pl["section"] for pl in p["placements"] if pl["enabled"]]
        if looks_test_or_junk(p["name"]):
            rec = "none on homepage (properties only if retained for QA)"
            reason = "Name/builder/location looks like test or placeholder inventory"
            pri = "n/a"
        elif "Bougainvillea" in p["name"]:
            rec = "home_featured, properties, builder, sector"
            reason = "Most complete real inventory candidate; still needs RERA verification"
            pri = "10–20"
        else:
            rec = "properties, sector (+ builder if profile ready); avoid featured until verified"
            reason = "Published but incomplete media/RERA/description risk"
            pri = "50–100"
        lines.append(
            f"| {p['name']} | {', '.join(enabled) or '—'} | {rec} | {pri} | {reason} | {p['publication_status']} | **Yes** |"
        )
    lines += [
        "",
        "## Empty / risk sections",
        "- `home_launches` currently includes test-like projects — clear after approval.",
        "- Do not invent rent/pre-launch inventory to fill empty public filters.",
        "- Testimonials: **0 records** — keep empty-state hidden (existing behaviour).",
        "",
    ]
    w(ROOT / "HOMEPAGE_PLACEMENT_PLAN.md", "\n".join(lines))


def media_audit():
    m = DATA["media"]
    lines = [
        "# Media Audit",
        "",
        "Original media was **not** resized, deleted, or replaced.",
        "",
        f"- Total files under MEDIA_ROOT: **{m['total_media_files']}**",
        f"- Broken referenced files: **{len(m['broken_references'])}**",
        f"- Unreferenced files (orphans, not deleted): **{m['unreferenced_count']}**",
        f"- Duplicate hash groups: **{m['duplicate_hash_groups']}**",
        f"- Oversized files ≥ 2.5 MB: **{m['oversized_count']}** (recommend separate optimized copies later)",
        "",
        "## Broken references",
    ]
    if not m["broken_references"]:
        lines.append("- None detected for scanned model fields.")
    else:
        for b in m["broken_references"][:50]:
            lines.append(f"- {b}")
    lines += ["", "## Oversized sample (recommend optional WebP derivatives — approval required)"]
    for o in m["oversized_ge_2_5mb"][:25]:
        lines.append(f"- {o['path']} ({o['mb']} MB)")
    lines += ["", "## Duplicate sample groups"]
    for group in m["duplicate_samples"][:10]:
        lines.append(f"- {group}")
    lines += [
        "",
        "## Notes",
        "- High unreferenced count may include historical uploads and backups inside media; do not bulk-delete.",
        "- AI-generated imagery must not replace project photography without explicit approval + disclosure.",
        "",
    ]
    w(ROOT / "MEDIA_AUDIT.md", "\n".join(lines))


def seo_audit():
    lines = [
        "# SEO Content Audit",
        "",
        "URL architecture preserved: canonical `/properties/<slug>/`, showcase `/project/<slug>/` (noindex + canonical). **No slug changes proposed for auto-apply.**",
        "",
        "## Projects",
        "",
        "| Project | SEO title | Meta description | Focus KW | Canonical override | Recommendation |",
        "|---|---|---|---|---|---|",
    ]
    for p in DATA["projects"]:
        lines.append(
            f"| {p['name']} | {'Yes' if p.get('seo_title') else 'Missing'} | {'Yes' if p.get('seo_description') else 'Missing'} | `{p.get('focus_keyword') or ''}` | `{p.get('canonical_url') or '(auto)'}` | Draft natural title/desc after RERA/location verified; do not keyword-stuff |"
        )
    lines += ["", "## Builders", ""]
    for b in DATA["builders"]:
        lines.append(f"- **{b['name']}**: seo_title={'set' if b.get('seo_title') else 'missing'}, seo_description={'set' if b.get('seo_description') else 'missing'}")
    lines += ["", "## Locations", ""]
    for loc in DATA["locations"]:
        lines.append(f"- **{loc['name']}**: seo_title={'set' if loc.get('seo_title') else 'missing'}, seo_description={'set' if loc.get('seo_description') else 'missing'}, canonical=`{loc.get('canonical_url') or '(auto)'}`")
    lines += ["", "## Articles / stories", ""]
    for a in DATA["articles"]:
        lines.append(f"- **{a['title']}**: seo_title={'set' if a.get('seo_title') else 'missing'}, seo_description={'set' if a.get('seo_description') else 'missing'}, status={a['status']}")
    lines += [
        "",
        "## Company / site",
        f"- About SEO title: `{DATA['company']['company_page'].get('about_seo_title') or 'missing'}`",
        f"- Contact SEO title: `{DATA['company']['company_page'].get('contact_seo_title') or 'missing'}`",
        "",
        "## Technical reminders (no code changes)",
        "- Confirm sitemap only lists published canonical property URLs.",
        "- Showcase pages remain noindex.",
        "- Fill OG fields only when cover images are final.",
        "",
    ]
    w(ROOT / "SEO_CONTENT_AUDIT.md", "\n".join(lines))


def articles_stories():
    lines = [
        "# Articles and Web Stories Audit",
        "",
        f"Articles: **{DATA['counts']['articles']}** | Web stories: **{DATA['counts']['web_stories']}**",
        "",
    ]
    for a in DATA["articles"]:
        kind = "Web Story" if a["is_story"] else "Article"
        lines += [
            f"## [{kind}] {a['title']}",
            f"- Slug `{a['slug']}` | category `{a['category']}` | insight `{a['insight_category']}`",
            f"- Status `{a['status']}` published_flag={a['published']} date={a['published_at']}",
            f"- Author: `{a['author_name']}` / `{a['author_role']}` bio_len={a['author_bio_len']}",
            f"- Excerpt/body lengths: {a['excerpt_len']} / {a['body_len']}",
            f"- Cover: {a['cover_status']} | Banner: {a['banner_status']}",
            f"- Slides: {a['slide_count']} (images ok {a['slide_images_ok']}, missing {a['slide_images_missing']})",
            f"- SEO title/desc set: {bool(a.get('seo_title'))}/{bool(a.get('seo_description'))}",
            f"- CRM: {a['crm_hint']}",
            "",
            "### Completion checklist",
            f"- [ ] Title professional (current junk? {a['title'] in {'fddfbffbvd'} or looks_test_or_junk(a['title'])})",
            "- [ ] Excerpt present",
            "- [ ] Body complete (articles) / slides complete (stories)",
            "- [ ] Cover (+ banner for articles)",
            "- [ ] Author name/role/bio",
            "- [ ] SEO title & meta description",
            "- [ ] Factual claims reviewed (no invented appreciation %)",
            "- [ ] Approval before publish/republish",
            "",
        ]
    w(ROOT / "ARTICLES_AND_WEB_STORIES_AUDIT.md", "\n".join(lines))


def approval_queue():
    lines = [
        "# Content Approval Queue",
        "",
        "Proposed changes are **not applied**. Each item needs HouseThat approval.",
        "",
        "| ID | Affected record | Existing value | Proposed value | Reason | Supporting source | Approval |",
        "|---|---|---|---|---|---|---|",
    ]
    n = 0
    for p in DATA["projects"]:
        if looks_test_or_junk(p["name"]) and any(pl["enabled"] and pl["section"].startswith("home_") for pl in p["placements"]):
            n += 1
            enabled = [pl["section"] for pl in p["placements"] if pl["enabled"]]
            lines.append(
                f"| A{n:03d} | Project `{p['slug']}` placements | {', '.join(enabled)} | Disable homepage placements (`home_featured`/`home_launches`/`home_catalog`) | Likely test/placeholder inventory on homepage | DB name/builder heuristics; no external brochure cited | Required |"
            )
        if not (p.get("rera_number") or "").strip() and p["publication_status"] == "published":
            n += 1
            lines.append(
                f"| A{n:03d} | Project `{p['slug']}` RERA | (blank) | Keep blank until official number provided; optionally move to draft/pending if marketing implies registration | Compliance — do not invent RERA | No portal verification on file | Required |"
            )
        if p.get("rera_number") and not p.get("rera_verified_at"):
            n += 1
            lines.append(
                f"| A{n:03d} | Project `{p['slug']}` RERA verification | number `{p['rera_number']}` without verified_at | Set `rera_verified_at` only after state portal check OR clear number if invalid | Compliance | Team must check RERA portal | Required |"
            )
    for b in DATA["builders"]:
        if looks_test_or_junk(b["name"]) and b["is_published"]:
            n += 1
            lines.append(
                f"| A{n:03d} | Builder `{b['slug']}` | is_published=True | Unpublish or rename after confirming not production builder | Lorem/test-like name | Name heuristic only | Required |"
            )
        if b["associated_projects"] and b["about_len"] < 40 and not looks_test_or_junk(b["name"]):
            n += 1
            lines.append(
                f"| A{n:03d} | Builder `{b['slug']}` about | length {b['about_len']} | Draft about from official developer site/brochure (not invented) | Profile incomplete | Need official source URL/PDF from team | Required |"
            )
    for loc in DATA["locations"]:
        if loc["is_featured"] and loc["about_len"] == 0:
            n += 1
            lines.append(
                f"| A{n:03d} | Location `{loc['slug']}` Sector CMS | empty about/CMS | Either supply verified sector copy or remove homepage featured until ready | Featured with empty CMS | No verified sector copy in DB | Required |"
            )
    for a in DATA["articles"]:
        if a["title"] == "fddfbffbvd":
            n += 1
            lines.append(
                f"| A{n:03d} | Article `{a['slug']}` | draft junk title | Keep unpublished or delete after approval | Non-content placeholder | Obvious test title | Required |"
            )
        if a["published"] and a["is_story"]:
            n += 1
            lines.append(
                f"| A{n:03d} | Web story `{a['slug']}` claims | published luxury/location narrative | Editorial review for accuracy; mark indicative where needed | Compliance / marketing accuracy | Existing story body in CRM | Required |"
            )
    cp = DATA["company"]["company_page"]
    if cp["privacy_len"] == 0 or cp["terms_len"] == 0:
        n += 1
        lines.append(
            f"| A{n:03d} | CompanyPage legal | privacy_len={cp['privacy_len']} terms_len={cp['terms_len']} | Legal counsel draft only; do not auto-generate | Legal compliance | None in DB | Required |"
        )
    n += 1
    lines.append(
        f"| A{n:03d} | Testimonials module | 0 records | Keep empty; collect genuine reviews later | Trust — no fake testimonials | Count=0 | Required before any publish |"
    )
    n += 1
    lines.append(
        f"| A{n:03d} | AmenityCatalog | 0 catalog rows (project kinds exist) | Optionally seed catalog names to match existing kinds — no project reassignment without source | Consistency | project_amenity kind counts in audit JSON | Required |"
    )
    lines += [
        "",
        f"**Total queued proposals:** {n}",
        "",
        "Stop condition met: queue ready; **no proposed content changes were applied.**",
        "",
    ]
    w(ROOT / "CONTENT_APPROVAL_QUEUE.md", "\n".join(lines))
    return n


def phase3_summary(csv_rows: int, queue_n: int):
    c = DATA["counts"]
    lines = [
        "# Phase 3 Content Readiness",
        "",
        "## Scope confirmation",
        "",
        "- Content audit + reports only.",
        "- **No** application source-code changes.",
        "- **No** published content auto-updates.",
        "- **No** placement changes applied.",
        "- Phase 2 backup untouched; Phase 3 DB backup created separately.",
        "",
        "## Inventory counts (actual DB)",
        "",
        f"- Projects total: **{c['projects_total']}** (published **{c['projects_published']}**, draft **{c['projects_draft']}**, archived **{c['projects_archived']}**)",
        f"- Builders: **{c['builders']}**",
        f"- Locations: **{c['locations']}**",
        f"- Articles: **{c['articles']}** | Web stories: **{c['web_stories']}**",
        f"- Testimonials: **{c['testimonials']}** (approved **{c['testimonials_approved']}**)",
        f"- Amenity catalog rows: **{c['amenity_catalog']}** (project amenity kind assignments still exist)",
        "",
        "## Readiness classification (summary)",
        "",
        "| Area | Classification |",
        "|---|---|",
        "| Overall publication readiness | **PARTIALLY COMPLETE** — real Prestige inventory mixed with test/junk records |",
        "| RERA compliance posture | **CONTENT AVAILABLE BUT REQUIRES VERIFICATION** |",
        "| Homepage placements | **APPROVAL REQUIRED** before cleanup |",
        "| Sector CMS | **MISSING CONTENT** on most locations |",
        "| Builder profiles | **PARTIALLY COMPLETE** / many junk names |",
        "| Testimonials | **MISSING CONTENT** (acceptable empty) |",
        "| Legal privacy/terms | **MISSING CONTENT** + **APPROVAL REQUIRED** |",
        "| Articles/stories | **CONTENT AVAILABLE BUT REQUIRES VERIFICATION** (plus 1 junk draft) |",
        "",
        "## Distinction",
        "",
        "| Stage | Status |",
        "|---|---|",
        "| Content audit completion | **DONE** (reports generated from live DB) |",
        "| Approved content updates | **NOT STARTED** (queue awaiting approval) |",
        "| Final publication readiness | **NOT READY** for clean production content freeze |",
        "",
        f"Master CSV rows: {csv_rows}. Approval queue items: {queue_n}.",
        "",
        "## Reports",
        "",
        "- `docs/content/CONTENT_INVENTORY_MASTER.csv`",
        "- `docs/content/PROJECT_CONTENT_CHECKLIST.md`",
        "- `docs/content/BUILDER_CONTENT_AUDIT.md`",
        "- `docs/content/LOCATION_CONTENT_AUDIT.md`",
        "- `docs/content/HOMEPAGE_PLACEMENT_PLAN.md`",
        "- `docs/content/MEDIA_AUDIT.md`",
        "- `docs/content/SEO_CONTENT_AUDIT.md`",
        "- `docs/content/ARTICLES_AND_WEB_STORIES_AUDIT.md`",
        "- `docs/content/CONTENT_APPROVAL_QUEUE.md`",
        "- Raw export: `docs/content/_raw/phase3_audit.json`",
        "",
    ]
    w(ROOT.parent / "PHASE_3_CONTENT_READINESS.md", "\n".join(lines))


def main():
    path, n = master_csv()
    project_checklist()
    builder_audit()
    location_audit()
    homepage_plan()
    media_audit()
    seo_audit()
    articles_stories()
    queue_n = approval_queue()
    phase3_summary(n, queue_n)
    print(json.dumps({"csv_rows": n, "approval_items": queue_n, "master_csv": str(path)}, indent=2))


if __name__ == "__main__":
    main()
