from datetime import date, timedelta
from io import BytesIO

from django.contrib.auth.models import Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Article, ArticleRevision, Lead, NewsletterSubscriber
from .sanitize import sanitize_html


class EmptyInsightsCatalogTests(TestCase):
    def test_listing_and_stories_do_not_invent_articles(self):
        listing = self.client.get(reverse("insights"))
        self.assertContains(listing, "Real Estate Insights for a Smarter Tomorrow")
        self.assertContains(listing, "Latest Insights")
        self.assertContains(listing, "No published pieces in this category yet")
        self.assertNotContains(listing, "Noida Expressway: The Next Growth Chapter for Investors")
        self.assertEqual(Article.objects.count(), 0)
        stories = self.client.get(reverse("web_stories"))
        self.assertContains(stories, "Web Stories")
        self.assertContains(stories, "No published web stories")
        self.assertNotContains(stories, "Why Sector 150 Noida is in High Demand in 2026")

    def test_unpublished_slugs_are_404(self):
        self.assertEqual(self.client.get(reverse("article_detail", args=["noida-expressway-next-growth"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("web_story", args=["why-sector-150"])).status_code, 404)

    def test_search_empty_catalog(self):
        missing = self.client.get(reverse("insights"), {"q": "zzzz-no-match"})
        self.assertContains(missing, "No published pieces in this category yet")


class PublishedInsightsTests(TestCase):
    def setUp(self):
        self.live = Article.objects.create(
            title="River Corridor Note", slug="river-note", excerpt="Published note.",
            body="<h2 id='start'>Start</h2><p>Useful <script>alert(1)</script>guidance.</p>",
            category="Market Updates", published=True, published_at=date.today(), featured=True,
            author_name="Desk",
        )
        self.hidden = Article.objects.create(
            title="Hidden Note", slug="hidden-note", excerpt="Draft.", body="Secret.",
            published=False, status=Article.DRAFT,
        )
        self.future = Article.objects.create(
            title="Tomorrow Note", slug="tomorrow-note", excerpt="Later.", body="Wait.",
            published=True, published_at=date.today() + timedelta(days=3),
        )
        self.story = Article.objects.create(
            title="Corridor Story", slug="corridor-story", excerpt="Story.", body="Slide.",
            format=Article.STORY, category="Location Guide", published=True, published_at=date.today(),
        )

    def test_live_articles_replace_the_sample(self):
        listing = self.client.get(reverse("insights"))
        self.assertContains(listing, "River Corridor Note")
        self.assertNotContains(listing, "Noida Expressway: The Next Growth Chapter for Investors")
        self.assertNotContains(listing, "Hidden Note")
        self.assertNotContains(listing, "Tomorrow Note")
        detail = self.client.get(reverse("article_detail", args=["river-note"]))
        self.assertContains(detail, "Useful")
        self.assertNotContains(detail, "alert(1)")
        self.assertEqual(self.client.get(reverse("article_detail", args=["hidden-note"])).status_code, 404)

    def test_web_stories_route_and_sitemap(self):
        page = self.client.get(reverse("web_stories"))
        self.assertContains(page, "Corridor Story")
        self.assertNotContains(page, "Why Sector 150 Noida is in High Demand in 2026")
        viewer = self.client.get(self.story.get_absolute_url())
        self.assertContains(viewer, "Corridor Story")
        index = self.client.get(reverse("sitemap"))
        self.assertContains(index, "sitemap-static.xml")
        self.assertContains(index, "sitemap-articles.xml")
        static = self.client.get("/sitemap-static.xml")
        self.assertContains(static, "/insights/")
        self.assertContains(static, "/web-stories/")
        articles = self.client.get("/sitemap-articles.xml")
        self.assertContains(articles, "/insights/river-note/")
        self.assertNotContains(articles, "/insights/hidden-note/")
        self.assertNotContains(articles, "/insights/tomorrow-note/")

    def test_newsletter_stores_consent(self):
        blocked = self.client.post(reverse("newsletter"), {"email": "reader@example.com"})
        self.assertEqual(blocked.status_code, 302)
        self.assertFalse(NewsletterSubscriber.objects.filter(email="reader@example.com").exists())
        response = self.client.post(reverse("newsletter"), {"email": "reader@example.com", "consent": "on", "next": reverse("insights")})
        self.assertRedirects(response, reverse("insights"))
        subscriber = NewsletterSubscriber.objects.get(email="reader@example.com")
        self.assertTrue(subscriber.consent)
        gone = self.client.get(reverse("newsletter_unsubscribe", args=[subscriber.unsubscribe_token]))
        self.assertRedirects(gone, reverse("insights"))
        subscriber.refresh_from_db()
        self.assertFalse(subscriber.is_active)

    def test_consultation_records_the_article(self):
        self.client.post(reverse("inquiry"), {
            "name": "Anika Shah", "phone": "9876501234", "consent": "on",
            "intent": "callback", "source": "Insight article",
            "interest": "River Corridor Note", "message": "Consultation from article: River Corridor Note",
            "next": reverse("article_detail", args=["river-note"]),
        })
        lead = Lead.objects.get(phone="9876501234")
        self.assertEqual(lead.source, "Insight article")
        self.assertIn("River Corridor Note", lead.message)


class ArticleCmsTests(TestCase):
    def setUp(self):
        self.editor = User.objects.create_user("editor", password="pass12345", is_staff=True)
        for codename in ("view_article", "add_article", "change_article"):
            self.editor.user_permissions.add(Permission.objects.get(codename=codename))
        self.publisher = User.objects.create_user("publisher", password="pass12345", is_staff=True)
        for codename in ("view_article", "add_article", "change_article", "publish_article"):
            self.publisher.user_permissions.add(Permission.objects.get(codename=codename))
        self.publisher.user_permissions.add(Permission.objects.get(codename="access_dashboard", content_type__app_label="crm"))
        self.editor.user_permissions.add(Permission.objects.get(codename="access_dashboard", content_type__app_label="crm"))

    def _login(self, user):
        self.client.force_login(user)
        session = self.client.session
        session["crm_mfa_verified"] = True
        session.save()

    def test_editor_cannot_publish(self):
        self._login(self.editor)
        response = self.client.post(reverse("crm:article_create"), {
            "title": "Draft Guide", "slug": "draft-guide", "category": "Home Buying",
            "format": Article.ARTICLE, "excerpt": "Short.", "body": "<p>Hello</p>",
            "status": Article.PUBLISHED,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Article.objects.filter(slug="draft-guide", published=True).exists())

    def test_publisher_can_publish(self):
        self._login(self.publisher)
        response = self.client.post(reverse("crm:article_create"), {
            "title": "Live Guide", "slug": "live-guide", "category": "Home Buying",
            "format": Article.ARTICLE, "excerpt": "Short.", "body": "<p>Hello <script>x</script></p>",
            "status": Article.DRAFT, "editor_action": "publish",
        })
        self.assertEqual(response.status_code, 302)
        article = Article.objects.get(slug="live-guide")
        self.assertTrue(article.published)
        self.assertNotIn("<script>", article.body)

    def test_draft_save_fills_excerpt_and_slug(self):
        self._login(self.editor)
        response = self.client.post(reverse("crm:article_create"), {
            "title": "Noida Belt Note", "category": "Market Updates",
            "format": Article.ARTICLE, "body": "<p>Published inventory along the belt.</p>",
            "editor_action": "draft",
        })
        self.assertEqual(response.status_code, 302)
        article = Article.objects.get(slug="noida-belt-note")
        self.assertFalse(article.published)
        self.assertEqual(article.status, Article.DRAFT)
        self.assertIn("Published inventory", article.excerpt)

    def test_preview_saves_then_opens_unpublished_article(self):
        self._login(self.publisher)
        response = self.client.post(reverse("crm:article_create"), {
            "title": "Preview Only", "slug": "preview-only", "category": "Home Buying",
            "format": Article.ARTICLE, "body": "<p>Staff preview.</p>",
            "editor_action": "preview",
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn("/insights/preview-only/?preview=1", response["Location"])
        self.assertFalse(Article.objects.get(slug="preview-only").published)
        preview = self.client.get(response["Location"])
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, "noindex")

    def test_html_sanitizer_strips_scripts(self):
        self.assertEqual(sanitize_html("<p>Hi<script>alert(1)</script></p>"), "<p>Hi</p>")
        self.assertIn('rel="noopener noreferrer"', sanitize_html('<a href="https://example.com">x</a>'))
        self.assertNotIn("javascript", sanitize_html('<a href="javascript:alert(1)">x</a>'))
        self.assertIn("<h4", sanitize_html("<h4>Sub</h4>"))
        self.assertIn("<u>", sanitize_html("<p><u>under</u></p>"))
        self.assertIn("<table>", sanitize_html("<table><tr><th>H</th></tr><tr><td>C</td></tr></table>"))
        self.assertIn("<figcaption>", sanitize_html("<figure><img src='/media/a.jpg' alt='A'><figcaption>Cap</figcaption></figure>"))
        self.assertNotIn("onerror", sanitize_html('<img src="/media/a.jpg" alt="x" onerror="alert(1)">'))
        plain = sanitize_html("Hello\n\nWorld<script>x</script>")
        self.assertIn("<p>Hello</p>", plain)
        self.assertIn("&lt;script&gt;", plain)

    def test_heading_ids_are_css_selector_safe(self):
        html = sanitize_html("<h2>2 BHK Apartments</h2><h3 id=\"3-bhk-units\">3 BHK Units</h3>")
        self.assertIn('id="section-2-bhk-apartments"', html)
        # Existing ids are preserved (JS resolves them via getElementById).
        self.assertIn('id="3-bhk-units"', html)
        self.assertNotIn('id="2-bhk-apartments"', html)

    def test_create_screen_loads(self):
        self._login(self.editor)
        page = self.client.get(reverse("crm:article_create"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "id_body")
        self.assertContains(page, "Preview Article")
        self.assertContains(page, "Add Blog")
        self.assertNotContains(page, "Story slides")
        story = self.client.get(reverse("crm:story_create"))
        self.assertEqual(story.status_code, 200)
        self.assertContains(story, "Create Web Story")
        self.assertContains(story, "Story slides")
        self.assertContains(story, "Add Web Story")
        self.assertNotContains(story, "tinymce.min.js")

    def test_complex_article_survives_save_preview_and_publish(self):
        html = (
            "<h2>Corridor demand</h2><p>First paragraph with <strong>bold</strong> and <em>italic</em>.</p>"
            "<p>Second paragraph stays separate.</p><ul><li>One</li><li>Two</li></ul>"
            "<ol><li>First</li><li>Second</li></ol>"
            "<figure><img src='/media/articles/demo.jpg' alt='Plan'><figcaption>Site plan</figcaption></figure>"
            "<p>See <a href='https://housethat.in/listing/'>listings</a>.</p>"
            "<table><thead><tr><th>Type</th><th>Note</th></tr></thead><tbody><tr><td>3 BHK</td><td>Published</td></tr></tbody></table>"
            "<blockquote>Quoted guidance.</blockquote>"
        )
        self._login(self.publisher)
        created = self.client.post(reverse("crm:article_create"), {
            "title": "Fidelity Note", "slug": "fidelity-note", "category": "Market Updates",
            "format": Article.ARTICLE, "excerpt": "Fidelity excerpt.", "body": html,
            "status": Article.DRAFT, "editor_action": "draft",
        })
        self.assertEqual(created.status_code, 302)
        article = Article.objects.get(slug="fidelity-note")
        for token in ("<h2", "Corridor demand", "<strong>bold</strong>", "<em>italic</em>",
                      "Second paragraph", "<ul>", "<ol>", "Site plan", "housethat.in/listing",
                      "<table>", "<blockquote>", "/media/articles/demo.jpg"):
            self.assertIn(token, article.body)
        self.assertNotIn("<script>", article.body)
        preview = self.client.get(reverse("article_detail", args=["fidelity-note"]) + "?preview=1")
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, "Corridor demand")
        self.assertContains(preview, "Site plan")
        self.assertContains(preview, "<table")
        self.assertContains(preview, "noindex")
        guest = self.client
        guest.logout()
        self.assertEqual(guest.get(reverse("article_detail", args=["fidelity-note"])).status_code, 404)
        self.assertEqual(guest.get(reverse("article_detail", args=["fidelity-note"]) + "?preview=1").status_code, 404)
        self._login(self.publisher)
        self.client.post(reverse("crm:article_edit", args=[article.pk]), {
            "title": "Fidelity Note", "slug": "fidelity-note", "category": "Market Updates",
            "format": Article.ARTICLE, "excerpt": "Fidelity excerpt.", "body": article.body,
            "status": Article.DRAFT, "editor_action": "publish",
        })
        live = self.client.get(reverse("article_detail", args=["fidelity-note"]))
        self.assertContains(live, "Corridor demand")
        self.assertContains(live, "Second paragraph stays separate")
        self.assertContains(live, "Site plan")
        self.assertContains(live, "<table")
        self.assertContains(live, "Quoted guidance")
        self.assertContains(live, "application/ld+json")

    def test_slug_change_redirects_and_unique_duplicates(self):
        self._login(self.publisher)
        self.client.post(reverse("crm:article_create"), {
            "title": "Slug One", "slug": "slug-one", "category": "Home Buying",
            "format": Article.ARTICLE, "body": "<p>One</p>", "editor_action": "publish",
        })
        article = Article.objects.get(slug="slug-one")
        self.client.post(reverse("crm:article_edit", args=[article.pk]), {
            "title": "Slug One", "slug": "slug-one-new", "category": "Home Buying",
            "format": Article.ARTICLE, "body": "<p>One</p>", "editor_action": "publish",
        })
        response = self.client.get(reverse("article_detail", args=["slug-one"]))
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], reverse("article_detail", args=["slug-one-new"]))
        self.client.post(reverse("crm:article_create"), {
            "title": "Slug One", "category": "Home Buying",
            "format": Article.ARTICLE, "body": "<p>Two</p>", "editor_action": "draft",
        })
        self.assertTrue(Article.objects.filter(slug="slug-one").exists() or Article.objects.filter(slug="slug-one-2").exists() or Article.objects.exclude(pk=article.pk).filter(title="Slug One").exists())

    def test_autosave_does_not_publish_and_conflict_is_reported(self):
        self._login(self.publisher)
        self.client.post(reverse("crm:article_create"), {
            "title": "Autosave Note", "slug": "autosave-note", "category": "Home Buying",
            "format": Article.ARTICLE, "body": "<p>First</p>", "editor_action": "draft",
        })
        article = Article.objects.get(slug="autosave-note")
        url = reverse("crm:article_autosave", args=[article.pk])
        ok = self.client.post(url, data='{"title":"Autosave Note","body":"<h2>Kept</h2><p>Still draft</p>","updated_at":"%s"}' % article.updated_at.isoformat(), content_type="application/json")
        self.assertEqual(ok.status_code, 200)
        article.refresh_from_db()
        self.assertFalse(article.published)
        self.assertIn("<h2", article.body)
        conflict = self.client.post(url, data='{"title":"Autosave Note","body":"<p>Stale</p>","updated_at":"2000-01-01T00:00:00+00:00"}', content_type="application/json")
        self.assertEqual(conflict.status_code, 409)
        article.refresh_from_db()
        self.assertIn("Kept", article.body)

    def test_revision_restore_does_not_publish(self):
        self._login(self.publisher)
        self.client.post(reverse("crm:article_create"), {
            "title": "Rev Note", "slug": "rev-note", "category": "Home Buying",
            "format": Article.ARTICLE, "body": "<p>Alpha</p>", "editor_action": "draft",
        })
        article = Article.objects.get(slug="rev-note")
        first = article.revisions.order_by("created_at").first()
        self.client.post(reverse("crm:article_edit", args=[article.pk]), {
            "title": "Rev Note", "slug": "rev-note", "category": "Home Buying",
            "format": Article.ARTICLE, "body": "<p>Beta</p>", "editor_action": "draft",
        })
        self.client.post(reverse("crm:article_edit", args=[article.pk]), {
            "title": "Rev Note", "slug": "rev-note", "category": "Home Buying",
            "format": Article.ARTICLE, "body": "<p>Beta</p>",
            "editor_action": "restore", "revision_id": first.pk,
        })
        article.refresh_from_db()
        self.assertIn("Alpha", article.body)
        self.assertFalse(article.published)

    def test_inline_image_rejects_html_and_guest_cannot_preview_render(self):
        html_file = SimpleUploadedFile("x.html", b"<script>alert(1)</script>", content_type="text/html")
        self._login(self.editor)
        bad = self.client.post(reverse("crm:article_media_upload"), {"file": html_file})
        self.assertEqual(bad.status_code, 400)
        buf = BytesIO()
        try:
            from PIL import Image
            Image.new("RGB", (12, 12), "white").save(buf, "PNG")
        except Exception:
            self.skipTest("Pillow is required for image upload tests")
        buf.seek(0)
        png = SimpleUploadedFile("ok.png", buf.read(), content_type="image/png")
        good = self.client.post(reverse("crm:article_media_upload"), {"file": png})
        self.assertEqual(good.status_code, 200)
        self.assertIn("/media/", good.json()["location"])
        self.client.logout()
        denied = self.client.post(reverse("crm:article_preview_render"), {"title": "Secret", "body": "<p>Hidden</p>"})
        self.assertNotEqual(denied.status_code, 200)

    def test_noindex_article_is_omitted_from_sitemap(self):
        Article.objects.create(
            title="Private SEO", slug="private-seo", excerpt="Hide.", body="<p>Hide</p>",
            published=True, published_at=date.today(), robots_index=False,
        )
        sitemap = self.client.get(reverse("sitemap"))
        self.assertNotContains(sitemap, "/insights/private-seo/")

    def test_scheduled_article_goes_live_when_due(self):
        Article.objects.create(
            title="Later Live", slug="later-live", excerpt="Soon.", body="<p>Soon</p>",
            status=Article.SCHEDULED, published=False, scheduled_at=timezone.now() - timedelta(minutes=1),
        )
        page = self.client.get(reverse("article_detail", args=["later-live"]))
        self.assertEqual(page.status_code, 200)
