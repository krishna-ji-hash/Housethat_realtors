"""About, contact and legal page helpers. Empty CMS fields stay empty — no invented stats or people."""

import re

from django.utils.html import strip_tags
from django.utils.text import slugify

from .sanitize import sanitize_html

DEFAULT_PILLARS = [
    ("Our Mission", "mission", "Empower people with the right real estate insights."),
    ("Our Vision", "vision", "A more informed, transparent and trusted real-estate platform."),
    ("Our Values", "values", "Transparency, integrity and client-first."),
    ("Our Commitment", "commitment", "Better homes, stronger communities."),
]

DEFAULT_FEATURES = [
    ("Verified Listings", "Curated and verified properties"),
    ("Expert Guidance", "Professional real estate advice"),
    ("Market Insights", "Data-driven research and trends"),
    ("End-to-End Support", "From search to site visit and beyond"),
]

DEFAULT_WHO = (
    "HouseThat is a real estate advisory platform designed to help homebuyers, investors "
    "and businesses make confident property decisions. We combine local market knowledge, "
    "verified data and a client-centric approach to simplify the real estate journey."
)

SAMPLE_STATS = [
    {"value": "10K+", "label": "Happy Families", "icon": "users", "sample": True},
    {"value": "500+", "label": "Projects Covered", "icon": "building", "sample": True},
    {"value": "50+", "label": "Expert Advisors", "icon": "guide", "sample": True},
    {"value": "15+", "label": "Cities", "icon": "pin", "sample": True},
]

SAMPLE_MILESTONES = [
    {"year": "2020", "title": "Foundation", "body": "HouseThat was founded with a vision to simplify real estate."},
    {"year": "2021", "title": "Expanded Reach", "body": "Started covering key cities across North India."},
    {"year": "2022", "title": "Data & Insights", "body": "Launched research and market insights."},
    {"year": "2023", "title": "Community Growth", "body": "Helped thousands of homebuyers and investors."},
    {"year": "2024", "title": "Stronger Together", "body": "Building a smarter and more transparent real estate future."},
]

SAMPLE_TEAM = [
    {"name": "Leadership", "role": "Founder and CEO", "initial": "L"},
    {"name": "Advisory", "role": "Chief Operating Officer", "initial": "A"},
    {"name": "Research", "role": "Head of Research", "initial": "R"},
    {"name": "Relations", "role": "Head of Client Relations", "initial": "C"},
]

SAMPLE_FAQS = [
    ("How can I schedule a site visit?", "Use the contact form or Call Us. An advisor confirms a visit against published inventory."),
    ("How can I list my property on HouseThat?", "Send listing details through this page. We publish a property only after it is recorded in our catalog."),
    ("Do you provide assistance with home loans?", "We can introduce you to lenders. EMI tools on this site are illustrations, not loan offers."),
    ("Do you charge any brokerage from buyers?", "Fees, if any, are agreed in writing. This website does not create a brokerage mandate by itself."),
    ("Are the property listings verified?", "RERA numbers and verification dates appear only when we have recorded them."),
    ("Can you help with commercial properties?", "Yes — commercial listings appear when they are published in the catalog."),
    ("Which areas do you cover?", "Noida, Greater Noida, Gurgaon and Yamuna Expressway, plus other cities recorded in Site Settings."),
    ("How soon can I get a response to my enquiry?", "Enquiries are stored for the team. Response time depends on working hours published in Site Settings."),
]

DEFAULT_TERMS = """
<h2 id="introduction">1. Introduction</h2>
<p>These notes describe how this HouseThat website currently works. They are an operational notice, not a substitute for a reviewed client agreement. Have counsel review them before treating them as binding terms of business.</p>
<h2 id="use-of-website">2. Use of Website</h2>
<p>Use of this website does not create a brokerage mandate until it is agreed separately in writing.</p>
<h2 id="property-information">3. Property Information</h2>
<p>Project information, prices, RERA numbers and verification dates are published only when recorded in our catalog. They can change and should be reconfirmed before any transaction. Images may be artistic impressions.</p>
<h2 id="user-responsibilities">4. User Responsibilities</h2>
<p>Do not submit another person's details without their consent. Do not use the enquiry forms for unlawful or automated abuse.</p>
<h2 id="enquiries-and-communication">5. Enquiries and Communication</h2>
<p>Enquiries you submit (name, mobile number, optional email, project interest and consent) are stored so the team can respond. Testimonials appear only after approval. EMI and comparison tools are illustrations, not loan offers or return guarantees.</p>
<h2 id="intellectual-property">6. Intellectual Property</h2>
<p>Site design, copy and photographs remain HouseThat or their respective owners. Do not copy them for other commercial sites without permission.</p>
<h2 id="limitation-of-liability">7. Limitation of Liability</h2>
<p>HouseThat Realtors is not responsible for decisions made solely on the basis of website content. Confirm every detail with the developer and the relevant RERA authority before you transact.</p>
<h2 id="governing-law">8. Governing Law</h2>
<p>Disputes connected with use of this website are subject to the laws of India. The competent courts will be those that have jurisdiction over the company's recorded office, once that address is published in Site Settings.</p>
<h2 id="contact-information">9. Contact Information</h2>
<p>Write to the phone number or email published in Site Settings, or use the Contact page enquiry form.</p>
"""

DEFAULT_PRIVACY = """
<h2 id="information-we-collect">1. Information We Collect</h2>
<p>HouseThat Realtors collects inquiry details that you submit — name, mobile number, optional email, project interest, visit preferences and consent — so our team can respond. These leads are stored in our Django database and visible only in the private staff workspace.</p>
<h2 id="how-we-use-information">2. How We Use Information</h2>
<p>We use these details to respond to your enquiry, schedule site visits you request and keep a record of consent. We do not sell personal data.</p>
<h2 id="cookies-and-tracking">3. Cookies and Tracking Technologies</h2>
<p>Session favorites and comparison lists stay on your device session. We do not describe additional analytics vendors here because none are configured as a named third-party tracker on this deployment.</p>
<h2 id="data-sharing">4. Data Sharing</h2>
<p>Staff who are authorised to work a lead can see it in the CRM. We do not share enquiry data with advertisers.</p>
<h2 id="data-security">5. Data Security</h2>
<p>Access to the staff workspace is limited to authorised accounts. This page does not claim a specific certification.</p>
<h2 id="data-retention">6. Data Retention</h2>
<p>Leads remain until a staff member archives or deletes them, or until you ask for correction or deletion using the published contact email.</p>
<h2 id="your-rights">7. Your Rights</h2>
<p>You may request correction or deletion of a lead by writing to the email published in Site Settings.</p>
<h2 id="third-party-services">8. Third-Party Services</h2>
<p>Maps, WhatsApp and social icons appear only when URLs are configured in Site Settings. Those services have their own policies.</p>
<h2 id="childrens-privacy">9. Children's Privacy</h2>
<p>This website is intended for adults evaluating property. We do not knowingly collect enquiries from children.</p>
<h2 id="policy-updates">10. Policy Updates</h2>
<p>The dates on this page are the effective and last-updated dates stored for this notice. Have counsel review this page before public launch.</p>
<h2 id="contact-information">11. Contact Information</h2>
<p>Use the Contact page or the email and phone published in Site Settings.</p>
"""

DEFAULT_DISCLAIMER = """
<h2 id="property-information">1. Property Information</h2>
<p>Listings on this website describe projects as recorded in our catalog. Prices, configurations, areas, possession timelines, RERA numbers and images are indicative and may change without notice. Please confirm every detail with the developer and the relevant RERA authority before making a decision.</p>
<h2 id="images-and-tools">2. Images and Website Tools</h2>
<p>Images may be artistic impressions and are not an offer, contract or guarantee. EMI, comparison and ROI tools give illustrations only and are not financial advice.</p>
<h2 id="independent-verification">3. Independent Verification</h2>
<p>HouseThat Realtors is not responsible for decisions made solely on the basis of website content. Have counsel review this disclaimer before public launch.</p>
"""


def toc_from_html(html):
    items = []
    lower = html or ""
    start = 0
    while True:
        idx = lower.find("<h2", start)
        if idx == -1:
            break
        close = lower.find(">", idx)
        end = lower.find("</h2>", close)
        if close == -1 or end == -1:
            break
        heading = strip_tags(lower[close + 1:end]).strip()
        ident = ""
        id_at = lower[idx:close].find('id="')
        if id_at != -1:
            ident = lower[idx:close][id_at + 4:].split('"', 1)[0]
        if heading:
            ident = ident or slugify(heading)[:80]
            short = re.sub(r"^\d+\.\s*", "", heading)
            short = {
                "Cookies and Tracking Technologies": "Cookies and Tracking",
                "Third-Party Services": "Third-Party Links",
                "Contact Information": "Contact Information",
            }.get(short, short)
            items.append({"id": ident, "label": heading, "nav": short})
        start = end + 5
    return items


def pillars(page):
    values = [page.mission, page.vision, page.values_text, page.commitment]
    if any(values):
        return [
            (title, key, text)
            for (title, key, _fallback), text in zip(DEFAULT_PILLARS, values)
            if text
        ]
    return DEFAULT_PILLARS


def features(page):
    rows = []
    for index in range(1, 5):
        title = getattr(page, f"feature_{index}_title", "")
        text = getattr(page, f"feature_{index}_text", "")
        image = getattr(page, f"feature_{index}_image", None)
        if title or text or (image and getattr(image, "name", "")):
            rows.append({"title": title, "text": text, "image": image})
    if rows:
        return rows
    return [{"title": title, "text": text, "image": None} for title, text in DEFAULT_FEATURES]


def legal_html(page, kind):
    if kind == "terms":
        raw, fallback = page.terms_body, DEFAULT_TERMS
    elif kind == "privacy":
        raw, fallback = page.privacy_body, DEFAULT_PRIVACY
    else:
        raw, fallback = page.disclaimer_body, DEFAULT_DISCLAIMER
    html = sanitize_html(raw) if raw.strip() else fallback
    return html, toc_from_html(html)


def map_embed_src(settings, page):
    if settings.maps_embed_url:
        return settings.maps_embed_url
    if page.latitude is not None and page.longitude is not None:
        return f"https://maps.google.com/maps?q={page.latitude},{page.longitude}&z=15&output=embed"
    return ""


def public_stats(settings):
    cards = []
    mapping = [
        (
            settings.families_guided,
            getattr(settings, "metric_label_families", None) or "Families guided",
            "users",
            "families_guided",
        ),
        (
            settings.projects_covered,
            getattr(settings, "metric_label_projects", None) or "Projects covered",
            "building",
            "projects_covered",
        ),
        (
            settings.years_experience,
            getattr(settings, "metric_label_years", None) or "Years of practice",
            "guide",
            "years_experience",
        ),
        (
            settings.sectors_covered,
            getattr(settings, "metric_label_sectors", None) or "Sectors covered",
            "pin",
            "sectors_covered",
        ),
    ]
    for value, label, icon, key in mapping:
        if value is not None:
            suffix = "+" if key in ("families_guided", "projects_covered", "sectors_covered", "years_experience") else ""
            cards.append({"value": f"{value}{suffix}", "label": label, "icon": icon, "sample": False})
    return cards


def sample_milestones(qs):
    rows = list(qs)
    if rows:
        return [{"year": m.year, "title": m.title, "body": m.body, "sample": False} for m in rows]
    return []


def sample_team(qs):
    rows = list(qs)
    if rows:
        return rows
    return []


def sample_faqs(qs):
    rows = list(qs)
    if rows:
        return [{"question": f.question, "answer": f.answer, "sample": False} for f in rows]
    return []


def fallback_map_src(settings, page):
    return map_embed_src(settings, page)
