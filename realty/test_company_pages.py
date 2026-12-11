from django.contrib.auth.models import Permission, User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from crm.intake import record_enquiry
from realty.models import CompanyMilestone, CompanyPage, ContactFAQ, Lead, SiteSection, SiteSetting, TeamMember


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class CompanyPageTests(TestCase):
    def setUp(self):
        cache.clear()
        self.page = CompanyPage.load()
        self.settings = SiteSetting.load()
        self.settings.phone = "01204000000"
        self.settings.email = "desk@example.com"
        self.settings.address = "Noida, Uttar Pradesh"
        self.settings.save()

    def test_four_urls_render(self):
        about = self.client.get(reverse("about_us"))
        self.assertContains(about, "About HouseThat")
        home = self.client.get(reverse("home"))
        self.assertContains(home, "Verified Listings")
        self.assertContains(home, "Expert Guidance")
        self.assertNotContains(about, "10K+")
        contact = self.client.get(reverse("contact_us"))
        self.assertContains(contact, "Get in Touch")
        self.assertNotContains(contact, "How can I schedule a site visit?")
        self.assertContains(self.client.get(reverse("terms_and_conditions")), "Terms &amp; Conditions")
        self.assertContains(self.client.get(reverse("privacy_policy")), "Privacy Policy")

    def test_legacy_legal_urls_redirect(self):
        self.assertRedirects(self.client.get(reverse("privacy")), reverse("privacy_policy"), status_code=301)
        self.assertRedirects(self.client.get(reverse("terms")), reverse("terms_and_conditions"), status_code=301)

    def test_unpublished_team_and_stats_are_hidden(self):
        TeamMember.objects.create(page=self.page, name="Draft Person", role="Advisor", is_published=False)
        CompanyMilestone.objects.create(page=self.page, year=2020, title="Draft year", is_published=False)
        response = self.client.get(reverse("about_us"))
        self.assertNotContains(response, "Draft Person")
        self.assertNotContains(response, "Rahul Mehta")
        self.assertNotContains(response, "Our Journey")
        self.assertNotContains(response, "Meet Our Leadership")

    def test_published_team_and_milestone_appear(self):
        TeamMember.objects.create(page=self.page, name="Approved Advisor", role="Head of Advisory", is_published=True)
        CompanyMilestone.objects.create(page=self.page, year=2021, title="Opened advisory desk", is_published=True)
        response = self.client.get(reverse("about_us"))
        self.assertContains(response, "Approved Advisor")
        self.assertContains(response, "Opened advisory desk")

    def test_staff_preview_shows_draft_team(self):
        TeamMember.objects.create(page=self.page, name="Preview Only", role="Editor", is_published=False)
        staff = User.objects.create_user("editor", "e@example.com", "x", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="view_companypage"))
        self.client.force_login(staff)
        hidden = self.client.get(reverse("about_us"))
        self.assertNotContains(hidden, "Preview Only")
        shown = self.client.get(reverse("about_us") + "?preview=1")
        self.assertContains(shown, "Preview Only")

    def test_contact_form_creates_crm_lead(self):
        get = self.client.get(reverse("contact_us"))
        nonce = get.context["form_nonce"]
        response = self.client.post(
            reverse("contact_us"),
            {
                "full_name": "Asha Rao",
                "email": "asha@example.com",
                "phone": "9876543210",
                "subject": "project",
                "message": "Need notes on published inventory.",
                "consent": "on",
                "form_nonce": nonce,
            },
        )
        self.assertRedirects(response, reverse("contact_us"))
        lead = Lead.objects.get()
        self.assertEqual(lead.source, "Contact Page")
        self.assertEqual(lead.phone, "9876543210")
        self.assertEqual(lead.email, "asha@example.com")
        self.assertEqual(lead.intent, "inquiry")

    def test_contact_site_visit_subject_sets_intent(self):
        get = self.client.get(reverse("contact_us"))
        nonce = get.context["form_nonce"]
        response = self.client.post(
            reverse("contact_us"),
            {
                "full_name": "Visit Seeker",
                "email": "visit@example.com",
                "phone": "9988776655",
                "subject": "site-visit",
                "message": "Prefer a weekend walkthrough.",
                "consent": "on",
                "form_nonce": nonce,
            },
        )
        self.assertRedirects(response, reverse("contact_us"))
        lead = Lead.objects.get(email="visit@example.com")
        self.assertEqual(lead.intent, "site_visit")
        self.assertIn("Schedule a site visit", lead.message)

    def test_contact_validation_and_honeypot(self):
        get = self.client.get(reverse("contact_us"))
        nonce = get.context["form_nonce"]
        bad = self.client.post(
            reverse("contact_us"),
            {"full_name": "", "email": "not-an-email", "phone": "123", "subject": "", "message": "", "form_nonce": nonce},
        )
        self.assertEqual(bad.status_code, 200)
        self.assertFalse(Lead.objects.exists())
        self.assertContains(bad, "Enter a valid")
        honey = self.client.post(
            reverse("contact_us"),
            {
                "full_name": "Bot",
                "email": "bot@example.com",
                "phone": "9876543210",
                "subject": "other",
                "message": "spam",
                "consent": "on",
                "company_website": "http://spam.example",
                "form_nonce": nonce,
            },
        )
        self.assertRedirects(honey, reverse("contact_us"))
        self.assertFalse(Lead.objects.exists())

    def test_unpublished_faq_hidden(self):
        ContactFAQ.objects.create(page=self.page, question="Hidden question?", answer="No.", is_published=False)
        ContactFAQ.objects.create(page=self.page, question="How do I request a visit?", answer="Use the form.", is_published=True)
        response = self.client.get(reverse("contact_us"))
        self.assertContains(response, "How do I request a visit?")
        self.assertNotContains(response, "Hidden question?")

    def test_sitemap_lists_company_urls(self):
        index = self.client.get(reverse("sitemap"))
        self.assertContains(index, "sitemap-static.xml")
        sitemap = self.client.get("/sitemap-static.xml")
        self.assertContains(sitemap, "/about-us/")
        self.assertContains(sitemap, "/contact-us/")
        self.assertContains(sitemap, "/privacy-policy/")
        self.assertContains(sitemap, "/terms-and-conditions/")

    def test_duplicate_contact_merges(self):
        get = self.client.get(reverse("contact_us"))
        nonce = get.context["form_nonce"]
        payload = {
            "full_name": "Asha Rao",
            "email": "asha@example.com",
            "phone": "9876543210",
            "subject": "project",
            "message": "First",
            "consent": "on",
            "form_nonce": nonce,
        }
        self.client.post(reverse("contact_us"), payload)
        get2 = self.client.get(reverse("contact_us"))
        payload["form_nonce"] = get2.context["form_nonce"]
        payload["message"] = "Second"
        self.client.post(reverse("contact_us"), payload)
        self.assertEqual(Lead.objects.count(), 1)

    def test_record_enquiry_source_attribution(self):
        lead = Lead(name="Pat", phone="9876543211", email="p@example.com", message="Hello", consent=True)
        record_enquiry(lead, source="Contact Page", interest="buying")
        saved = Lead.objects.get()
        self.assertEqual(saved.source, "Contact Page")
        self.assertEqual(saved.interested_configuration, "buying")

    def test_crm_editor_can_save_company_copy(self):
        from django.contrib.auth.models import Group

        from crm.roles import CONTENT_EDITOR, SALES_AGENT, ensure_roles

        ensure_roles()
        editor = User.objects.create_user("esha", "esha@example.com", "Str0ng-pass!", is_staff=True)
        editor.groups.add(Group.objects.get(name=CONTENT_EDITOR))
        agent = User.objects.create_user("arjun", "arjun@example.com", "Str0ng-pass!", is_staff=True)
        agent.groups.add(Group.objects.get(name=SALES_AGENT))
        self.client.force_login(agent)
        session = self.client.session
        session["crm_mfa_verified"] = True
        session.save()
        self.assertEqual(self.client.get(reverse("crm:company_page")).status_code, 403)
        self.client.logout()
        self.client.force_login(editor)
        session = self.client.session
        session["crm_mfa_verified"] = True
        session.save()
        website = reverse("crm:website_content")
        about = self.client.get(website, {"page": "about", "part": "banner"})
        self.assertEqual(about.status_code, 200)
        self.assertContains(about, "About Us")
        self.assertContains(about, "You are editing")
        self.assertRedirects(self.client.get(reverse("crm:home_page_settings")), website + "?page=home&part=hero")
        home_form = self.client.get(website, {"page": "home", "part": "hero"})
        self.assertContains(home_form, 'name="hero_title"')
        self.assertContains(home_form, "Find a Home That Moves You.")
        self.assertContains(home_form, "You are editing")
        self.assertContains(home_form, "Top of page")
        self.assertContains(home_form, "d-img-preview")
        self.assertContains(home_form, "Replace photo")
        self.assertNotContains(home_form, "/admin/realty/sitesetting/")
        SiteSection.ensure_defaults()
        home_post = self.client.post(
            website + "?page=home&part=hero",
            {
                "_page": "home",
                "_part": "hero",
                "hero_title": "Find a Home That Moves You Today.",
                "hero_subtitle": "Updated home lead from CRM.",
                "hero_eyebrow": "Premium properties",
            },
        )
        self.assertRedirects(home_post, website + "?page=home&part=hero")
        self.assertEqual(SiteSetting.load().hero_title, "Find a Home That Moves You Today.")
        self.assertContains(self.client.get(reverse("home")), "Find a Home That Moves You Today.")
        buy = self.client.get(website, {"page": "buy", "part": "banner"})
        self.assertEqual(buy.status_code, 200)
        self.assertContains(buy, "Buy Properties")
        self.assertContains(buy, "Replace photo")
        buy_row = SiteSection.objects.get(key="listing_buy")
        buy_post = self.client.post(
            website + "?page=buy&part=banner",
            {
                "_page": "buy",
                "_part": "banner",
                "sections-TOTAL_FORMS": "1",
                "sections-INITIAL_FORMS": "1",
                "sections-MIN_NUM_FORMS": "0",
                "sections-MAX_NUM_FORMS": "1000",
                "sections-0-id": str(buy_row.pk),
                "sections-0-eyebrow": buy_row.eyebrow,
                "sections-0-title": "Buy homes with HouseThat",
                "sections-0-body": buy_row.body,
            },
        )
        self.assertRedirects(buy_post, website + "?page=buy&part=banner")
        self.assertEqual(SiteSection.objects.get(key="listing_buy").title, "Buy homes with HouseThat")
        self.assertContains(self.client.get("/properties/?category=buy"), "Buy homes with HouseThat")
        case = self.client.get(website, {"page": "case-study", "part": "banner"})
        self.assertContains(case, "Case Study")
        case_row = SiteSection.objects.get(key="insights_case")
        case_post = self.client.post(
            website + "?page=case-study&part=banner",
            {
                "_page": "case-study",
                "_part": "banner",
                "sections-TOTAL_FORMS": "1",
                "sections-INITIAL_FORMS": "1",
                "sections-MIN_NUM_FORMS": "0",
                "sections-MAX_NUM_FORMS": "1000",
                "sections-0-id": str(case_row.pk),
                "sections-0-eyebrow": case_row.eyebrow,
                "sections-0-title": "Buyer case notes",
                "sections-0-body": case_row.body,
            },
        )
        self.assertRedirects(case_post, website + "?page=case-study&part=banner")
        self.assertContains(self.client.get("/insights/?category=case-study"), "Buyer case notes")
        contact_get = self.client.get(website, {"page": "contact", "part": "details"})
        self.assertContains(contact_get, 'name="phone"')
        self.assertRedirects(
            self.client.post(
                website + "?page=contact&part=details",
                {
                    "_page": "contact",
                    "_part": "details",
                    "phone": "01209998888",
                    "email": "hello@example.com",
                    "address": "Sector 62, Noida",
                    "whatsapp_number": "919876543210",
                },
            ),
            website + "?page=contact&part=details",
        )
        self.assertRedirects(
            self.client.post(
                website + "?page=contact&part=banner",
                {
                    "_page": "contact",
                    "_part": "banner",
                    "contact_hero_title": "Talk to HouseThat",
                    "contact_hero_subtitle": "Desk hours updated from CRM.",
                    "office_hours": "Mon–Sat 10:00–18:00",
                },
            ),
            website + "?page=contact&part=banner",
        )
        self.assertRedirects(
            self.client.post(
                website + "?page=contact&part=faqs",
                {
                    "_page": "contact",
                    "_part": "faqs",
                    "faqs-TOTAL_FORMS": "1",
                    "faqs-INITIAL_FORMS": "0",
                    "faqs-MIN_NUM_FORMS": "0",
                    "faqs-MAX_NUM_FORMS": "1000",
                    "faqs-0-question": "Can I visit this week?",
                    "faqs-0-answer": "Yes, use the form.",
                    "faqs-0-display_order": "0",
                    "faqs-0-is_published": "on",
                },
            ),
            website + "?page=contact&part=faqs",
        )
        self.assertEqual(SiteSetting.load().phone, "01209998888")
        self.assertEqual(CompanyPage.load().office_hours, "Mon–Sat 10:00–18:00")
        self.assertEqual(CompanyPage.load().contact_hero_title, "Talk to HouseThat")
        live_contact = self.client.get(reverse("contact_us"))
        self.assertContains(live_contact, "Talk to HouseThat")
        self.assertContains(live_contact, "01209998888")
        self.assertContains(live_contact, "Can I visit this week?")
        self.client.logout()
        self.client.force_login(agent)
        session = self.client.session
        session["crm_mfa_verified"] = True
        session.save()
        self.assertEqual(self.client.get(reverse("crm:home_page_settings")).status_code, 403)
        self.assertEqual(self.client.get(reverse("crm:website_content")).status_code, 403)
        self.assertEqual(self.client.get(reverse("crm:contact_page_settings")).status_code, 403)
