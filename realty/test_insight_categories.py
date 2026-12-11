"""Category-based Insights CMS: homepage cards, category pages, publish mapping."""

from django.test import TestCase
from django.urls import reverse

from .models import Article, HomeInsightCard, InsightCategory, SiteSection


class InsightCategoryCmsTests(TestCase):
    def setUp(self):
        InsightCategory.ensure_defaults()
        HomeInsightCard.ensure_defaults()
        SiteSection.ensure_defaults()

    def test_homepage_cards_are_clickable_category_links(self):
        HomeInsightCard.sync_from_categories()
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn("Insights, Guides and Stories", html)
        self.assertIn("/insights/category/market-updates/", html)
        self.assertIn("/insights/category/sector-guide/", html)
        self.assertIn("/insights/category/investment-guide/", html)
        self.assertIn("/web-stories/", html)
        self.assertIn("insights-carousel", html)
        self.assertIn("article-card__media", html)
        self.assertIn("article-card__link", html)
        self.assertRegex(html, r'id="insights"[\s\S]*?<img[^>]+(?:launch-towers-evening|loc-noida|cta-architecture|cta-family-terrace)')
        self.assertNotIn("Publish an article", html)
        self.assertNotIn("This card fills when an insight is published in Admin", html)

    def test_all_enabled_categories_appear_on_homepage_scroller(self):
        HomeInsightCard.sync_from_categories()
        InsightCategory.objects.create(
            name="Fresh Corridor",
            slug="fresh-corridor",
            kind=InsightCategory.KIND_INSIGHT,
            is_enabled=True,
            show_in_nav=True,
            display_order=12,
            hero_title="Fresh Corridor",
        )
        HomeInsightCard.sync_from_categories()
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn("Fresh Corridor", html)
        self.assertIn("/insights/category/fresh-corridor/", html)
        # More than 4 cards → scroll controls
        enabled_count = HomeInsightCard.objects.filter(is_enabled=True).count()
        self.assertGreater(enabled_count, 4)
        self.assertIn("data-carousel-next", html)

    def test_category_page_lists_only_assigned_published(self):
        market = InsightCategory.objects.get(slug="market-updates")
        sector = InsightCategory.objects.get(slug="sector-guide")
        live = Article.objects.create(
            title="Live Market Note",
            slug="live-market-note",
            excerpt="Published market note.",
            body="<p>Useful guidance.</p>",
            insight_category=market,
            category=market.name,
            published=True,
            status=Article.PUBLISHED,
        )
        Article.objects.create(
            title="Draft Market Note",
            slug="draft-market-note",
            excerpt="Draft.",
            body="<p>Draft</p>",
            insight_category=market,
            category=market.name,
            published=False,
            status=Article.DRAFT,
        )
        Article.objects.create(
            title="Sector Only",
            slug="sector-only",
            excerpt="Sector.",
            body="<p>Sector</p>",
            insight_category=sector,
            category=sector.name,
            published=True,
            status=Article.PUBLISHED,
        )

        market_html = self.client.get(reverse("insights_category", args=["market-updates"])).content.decode()
        self.assertIn("Live Market Note", market_html)
        self.assertNotIn("Draft Market Note", market_html)
        self.assertNotIn("Sector Only", market_html)

        sector_html = self.client.get(reverse("insights_category", args=["sector-guide"])).content.decode()
        self.assertIn("Sector Only", sector_html)
        self.assertNotIn("Live Market Note", sector_html)
        self.assertEqual(live.insight_category_id, market.pk)

    def test_category_chrome_is_independent(self):
        market = InsightCategory.objects.get(slug="market-updates")
        market.hero_title = "Market CMS Hero"
        market.empty_title = "Market empty title"
        market.empty_body = "Market empty body for visitors."
        market.save()
        sector = InsightCategory.objects.get(slug="sector-guide")
        sector.hero_title = "Sector CMS Hero"
        sector.save()

        market_html = self.client.get(reverse("insights_category", args=["market-updates"])).content.decode()
        self.assertIn("Market CMS Hero", market_html)
        self.assertIn("Market empty title", market_html)
        self.assertIn("Market empty body for visitors.", market_html)
        self.assertNotIn("Sector CMS Hero", market_html)

        sector_html = self.client.get(reverse("insights_category", args=["sector-guide"])).content.decode()
        self.assertIn("Sector CMS Hero", sector_html)
        self.assertNotIn("Market CMS Hero", sector_html)

    def test_home_card_edit_does_not_change_other_card(self):
        cards = list(HomeInsightCard.objects.order_by("display_order"))
        self.assertGreaterEqual(len(cards), 2)
        cards[0].title = "Only First Card Title"
        cards[0].save()
        cards[1].title = "Only Second Card Title"
        cards[1].save()
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn("Only First Card Title", html)
        self.assertIn("Only Second Card Title", html)

    def test_legacy_query_category_still_works(self):
        market = InsightCategory.objects.get(slug="market-updates")
        Article.objects.create(
            title="Query Market",
            slug="query-market",
            excerpt="Note.",
            body="<p>Note</p>",
            insight_category=market,
            category="Market Updates",
            published=True,
            status=Article.PUBLISHED,
        )
        response = self.client.get(reverse("insights"), {"category": "market-updates"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Query Market")

    def test_new_category_appears_in_public_nav(self):
        cat = InsightCategory.objects.create(
            name="NCR Trends",
            slug="ncr-trends",
            kind=InsightCategory.KIND_INSIGHT,
            nav_icon="market",
            display_order=15,
            is_enabled=True,
            show_in_nav=True,
            hero_title="NCR Trends",
            hero_subtitle="Fresh corridor notes.",
        )
        html = self.client.get(reverse("insights")).content.decode()
        self.assertIn("NCR Trends", html)
        self.assertIn("/insights/category/ncr-trends/", html)
        page = self.client.get(reverse("insights_category", args=["ncr-trends"]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "NCR Trends")
        self.assertContains(page, cat.empty_title or "No published pieces")

    def test_all_kind_category_is_hidden_from_nav(self):
        InsightCategory.objects.create(
            name="Hidden All Kind",
            slug="hidden-all-kind",
            kind=InsightCategory.KIND_ALL,
            is_enabled=True,
            show_in_nav=True,
        )
        html = self.client.get(reverse("insights")).content.decode()
        self.assertNotIn("Hidden All Kind", html)

    def test_homepage_card_option_creates_home_card(self):
        from crm.forms import InsightCategoryForm

        form = InsightCategoryForm(
            data={
                "name": "Buyer Notes",
                "slug": "buyer-notes",
                "kind": InsightCategory.KIND_INSIGHT,
                "nav_icon": "home",
                "display_order": "55",
                "is_enabled": "on",
                "show_in_nav": "on",
                "add_homepage_card": "on",
                "hero_title": "Buyer Notes",
                "hero_subtitle": "Practical buyer notes.",
                "empty_title": "Nothing here yet",
                "empty_body": "Check back soon.",
                "cta_label": "Browse all insights",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        cat = form.save()
        card = HomeInsightCard.objects.filter(category=cat, is_enabled=True).first()
        self.assertIsNotNone(card)
        self.assertEqual(card.title, "Buyer Notes")
        home = self.client.get(reverse("home")).content.decode()
        self.assertIn("Buyer Notes", home)
