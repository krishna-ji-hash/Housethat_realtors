from django.urls import reverse
from django.utils import timezone

from django.test import TestCase

from crm.forms import ArticleForm
from crm.roles import CONTENT_EDITOR, ensure_roles
from crm.tests import make_user
from realty.ai_content import apply_suggestions, build_llms_txt, draft_ai_summary
from realty.models import Article, SiteSetting


class AIContentTests(TestCase):
    def setUp(self):
        ensure_roles()
        self.editor = make_user("aieditor", CONTENT_EDITOR)
        self.publisher = make_user("aipub", superuser=True)
        self.article = Article.objects.create(
            title="How to buy a flat in Noida Sector 150",
            slug="buy-flat-sector-150",
            excerpt="A practical buyer checklist for Sector 150 homes.",
            body=(
                "<h2>Budget planning</h2><p>Keep a clear budget before site visits. "
                "Include registration and interiors.</p>"
                "<h2>RERA checks</h2><p>Verify the project RERA number on the UP RERA portal.</p>"
                "<ul><li>Compare carpet area carefully</li><li>Ask for payment schedule in writing</li></ul>"
            ),
            category="Buying Guide",
            status=Article.DRAFT,
            published=False,
            author=self.editor,
        )

    def test_auto_draft_and_review_gate(self):
        summary = draft_ai_summary(self.article)
        self.assertTrue(summary)
        apply_suggestions(self.article, overwrite=True)
        self.article.save()
        self.article.refresh_from_db()
        self.assertTrue(self.article.ai_summary)
        self.assertTrue(self.article.key_takeaways)
        self.assertTrue(self.article.important_questions)
        self.assertFalse(self.article.ai_content_reviewed)
        self.assertIsNone(self.article.public_ai_block())

        self.article.short_answer = "Manual short answer before review."
        self.article.save(update_fields=["short_answer"])
        manual_block = self.article.public_ai_block()
        self.assertIsNotNone(manual_block)
        self.assertEqual(manual_block["short_answer"], "Manual short answer before review.")
        self.assertFalse(manual_block["summary"])
        self.article.short_answer = ""
        self.article.save(update_fields=["short_answer"])

        form = ArticleForm(
            {
                "title": self.article.title,
                "slug": self.article.slug,
                "category": self.article.category,
                "format": Article.ARTICLE,
                "excerpt": self.article.excerpt,
                "body": self.article.body,
                "status": Article.PUBLISHED,
                "language": "en",
                "ai_summary": self.article.ai_summary,
                "key_takeaways": self.article.key_takeaways,
                "important_questions": self.article.important_questions,
                "short_answer": "Compare carpet area, RERA and payment schedule before booking.",
                "robots_index": True,
            },
            instance=self.article,
            user=self.publisher,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("ai_content_reviewed", form.errors)

        self.article.ai_content_reviewed = True
        self.article.ai_content_reviewed_by = self.publisher
        self.article.status = Article.PUBLISHED
        self.article.published = True
        self.article.published_at = timezone.localdate()
        self.article.short_answer = "Compare carpet area, RERA and payment schedule before booking."
        self.article.content_faqs = "Q: Is RERA mandatory?\nA: Check the project registration before booking."
        self.article.save()
        block = self.article.public_ai_block()
        self.assertIsNotNone(block)
        self.assertTrue(block["short_answer"])
        self.assertTrue(block["faqs"])

        self.client.force_login(self.publisher)
        session = self.client.session
        session["crm_mfa_verified"] = True
        session.save()
        page = self.client.get(reverse("crm:article_edit", args=[self.article.pk]))
        self.assertContains(page, "AI Content")
        self.assertContains(page, "Human reviewed AI answers")

    def test_llms_txt_and_author_autofill(self):
        self.article.ai_summary = "Reviewed summary for Sector 150 buyers."
        self.article.short_answer = "Check RERA, carpet area and payment plan."
        self.article.ai_content_reviewed = True
        self.article.status = Article.PUBLISHED
        self.article.published = True
        self.article.published_at = timezone.localdate()
        self.article.author_name = ""
        self.article.save()
        self.article.refresh_from_db()
        self.assertTrue(self.article.author_name)

        response = self.client.get(reverse("llms_txt"))
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn("HouseThat", body)
        self.assertIn(self.article.title, body)
        self.assertIn("Short answer:", body)

        robots = self.client.get(reverse("robots")).content.decode()
        self.assertIn("GPTBot", robots)
        site = SiteSetting.load()
        self.assertTrue(site.ai_crawler_rules)
        self.assertIn(self.article.title, build_llms_txt())
