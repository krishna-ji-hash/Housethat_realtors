import secrets

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from crm.intake import record_enquiry

from .company_data import (
    DEFAULT_WHO,
    fallback_map_src,
    features,
    legal_html,
    pillars,
    public_stats,
    sample_faqs,
    sample_milestones,
    sample_team,
)
from .forms import ContactForm
from .models import CompanyPage, ContactFAQ, Lead, SiteSetting, TeamMember
from .views import _enquiry_rate_limited


def _page():
    return CompanyPage.load()


def _staff_preview(request):
    user = request.user
    return (
        request.GET.get("preview") == "1"
        and user.is_authenticated
        and user.is_staff
        and (
            user.has_perm("realty.view_companypage")
            or user.has_perm("realty.change_companypage")
            or getattr(user, "is_superuser", False)
        )
    )


def _nonce(request, rotate=False):
    if rotate or not request.session.get("contact_nonce"):
        request.session["contact_nonce"] = secrets.token_urlsafe(24)
        request.session.modified = True
    return request.session["contact_nonce"]


@require_http_methods(["GET"])
def about_us(request):
    page = _page()
    settings = SiteSetting.load()
    preview = _staff_preview(request)
    team = TeamMember.objects.filter(page=page)
    milestones = page.milestones.all()
    if not preview:
        team = team.filter(is_published=True)
        milestones = milestones.filter(is_published=True)
    from .schema import dumps_ld, web_page_graph

    about_canonical = request.build_absolute_uri(reverse("about_us"))
    about_graph = web_page_graph(
        request,
        name="About Us",
        canonical_url=about_canonical,
        description=(getattr(page, "about_seo_description", "") or "").strip()
        or "About HouseThat Realtors — real estate advisory for buyers and investors.",
        crumbs=[
            ("Home", request.build_absolute_uri(reverse("home"))),
            ("About Us", None),
        ],
        page_type="AboutPage",
    )
    return render(
        request,
        "realty/company/about.html",
        {
            "page": page,
            "pillars": pillars(page),
            "features": features(page),
            "stats": public_stats(settings),
            "milestones": sample_milestones(milestones),
            "team": sample_team(team),
            "team_is_sample": not team.exists(),
            "who_body": page.who_we_are.strip() or DEFAULT_WHO,
            "canonical_url": about_canonical,
            "page_json_ld": dumps_ld(about_graph) if about_graph else "",
        },
    )


@require_http_methods(["GET", "POST"])
def contact_us(request):
    page = _page()
    settings = SiteSetting.load()
    preview = _staff_preview(request)
    faqs = ContactFAQ.objects.filter(page=page)
    if not preview:
        faqs = faqs.filter(is_published=True)
    form = ContactForm()
    if request.method == "POST":
        form = ContactForm(request.POST)
        posted_nonce = request.POST.get("form_nonce", "")
        expected = request.session.get("contact_nonce", "")
        if request.POST.get("company_website"):
            messages.success(request, "Thank you. Our team will contact you shortly.")
            _nonce(request, rotate=True)
            return redirect("contact_us")
        if posted_nonce and expected and posted_nonce != expected:
            messages.error(request, "This form was already sent. Refresh the page to send another message.")
        elif form.is_valid() and _enquiry_rate_limited(request):
            messages.error(request, "Please wait a few minutes before sending another message.")
        elif form.is_valid():
            data = form.cleaned_data
            subject = (data.get("subject") or "").strip()
            intent = "site_visit" if subject == "site-visit" else "inquiry"
            subject_label = dict(form.fields["subject"].choices).get(subject, subject)
            lead = Lead(
                name=data["full_name"],
                phone=data["phone"],
                email=data["email"],
                message=f"{subject_label}: {data['message']}".strip(": "),
                consent=True,
                intent=intent,
            )
            record_enquiry(lead, source="Contact Page", interest=subject_label or "", request=request)
            messages.success(request, "Thank you. Our team will contact you shortly.")
            _nonce(request, rotate=True)
            return redirect("contact_us")
    from .schema import dumps_ld, faq_graph, web_page_graph

    contact_canonical = request.build_absolute_uri(reverse("contact_us"))
    faq_list = sample_faqs(faqs)
    faq_nodes = faq_graph(faq_list)
    extra = []
    if faq_nodes:
        faq_nodes.pop("@context", None)
        extra.append(faq_nodes)
    contact_graph = web_page_graph(
        request,
        name="Contact Us",
        canonical_url=contact_canonical,
        description=(getattr(page, "contact_seo_description", "") or "").strip()
        or "Talk to the HouseThat Realtors advisory team.",
        crumbs=[
            ("Home", request.build_absolute_uri(reverse("home"))),
            ("Contact Us", None),
        ],
        page_type="ContactPage",
        extra_nodes=extra,
    )
    return render(
        request,
        "realty/company/contact.html",
        {
            "page": page,
            "settings": settings,
            "form": form,
            "faqs": faq_list,
            "map_src": fallback_map_src(settings, page),
            "form_nonce": _nonce(request),
            "canonical_url": contact_canonical,
            "page_json_ld": dumps_ld(contact_graph) if contact_graph else "",
        },
    )


def _legal(request, kind):
    page = _page()
    html, toc = legal_html(page, kind)
    if kind == "terms":
        context = {
            "page": page,
            "kind": "terms",
            "heading": page.terms_hero_title or "Terms & Conditions",
            "hero_kicker": "Home › Terms & Conditions",
            "subhead": page.terms_hero_subtitle
            or "Please read these notes carefully before using the HouseThat website and services.",
            "effective": page.terms_effective,
            "updated": page.terms_updated,
            "seo_title": page.terms_seo_title or "Terms and Conditions | HouseThat",
            "seo_description": page.terms_seo_description
            or "How this HouseThat website currently works. An operational notice, not a substitute for a reviewed client agreement.",
            "canonical_url": request.build_absolute_uri(reverse("terms_and_conditions")),
            "crumb": "Terms & Conditions",
        }
    elif kind == "privacy":
        context = {
            "page": page,
            "kind": "privacy",
            "heading": page.privacy_hero_title or "Privacy Policy",
            "hero_kicker": "Home › Privacy Policy",
            "subhead": page.privacy_hero_subtitle
            or "Privacy is important to us. This notice explains how we collect, use and protect your information.",
            "effective": page.privacy_effective,
            "updated": page.privacy_updated,
            "seo_title": page.privacy_seo_title or "Privacy Policy | HouseThat",
            "seo_description": page.privacy_seo_description
            or "How HouseThat collects and uses enquiry details you submit on this website.",
            "canonical_url": request.build_absolute_uri(reverse("privacy_policy")),
            "crumb": "Privacy Policy",
        }
    else:
        context = {
            "page": page,
            "kind": "disclaimer",
            "heading": page.disclaimer_hero_title or "Disclaimer",
            "hero_kicker": "Home › Disclaimer",
            "subhead": page.disclaimer_hero_subtitle
            or "Important information about property listings, prices and website tools.",
            "effective": page.disclaimer_effective,
            "updated": page.disclaimer_updated,
            "seo_title": page.disclaimer_seo_title or "Disclaimer | HouseThat",
            "seo_description": page.disclaimer_seo_description
            or "Important limitations and verification guidance for HouseThat property information.",
            "canonical_url": request.build_absolute_uri(reverse("disclaimer")),
            "crumb": "Disclaimer",
        }
    context.update({"body_html": html, "toc": toc})
    return render(request, "realty/company/legal_doc.html", context)


@require_http_methods(["GET"])
def terms_and_conditions(request):
    return _legal(request, "terms")


@require_http_methods(["GET"])
def privacy_policy(request):
    return _legal(request, "privacy")


@require_http_methods(["GET"])
def disclaimer(request):
    return _legal(request, "disclaimer")
