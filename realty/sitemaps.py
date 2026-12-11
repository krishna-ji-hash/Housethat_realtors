from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Article, Builder, Location, Project, ProjectImage


class StaticViewSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return [
            "home",
            "listing",
            "builders",
            "insights",
            "web_stories",
            "compare",
            "about_us",
            "contact_us",
            "privacy_policy",
            "terms_and_conditions",
            "disclaimer",
        ]

    def location(self, item):
        return reverse(item)


class ProjectSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.9

    def items(self):
        return Project.objects.public().select_related("location")

    def lastmod(self, obj):
        return obj.resolved_last_modified()

    def location(self, obj):
        return obj.get_absolute_url()


class ArticleSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.6

    def items(self):
        return Article.objects.live().filter(robots_index=True)

    def lastmod(self, obj):
        return obj.updated_at


class BuilderSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Builder.objects.public()

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return obj.get_absolute_url()


class LocationSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.5

    def items(self):
        return Location.objects.all()

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return obj.get_absolute_url()


class ImageSitemap(Sitemap):
    """Eligible public project images for the image sitemap section."""

    changefreq = "weekly"
    priority = 0.4

    def items(self):
        return list(
            ProjectImage.objects.filter(project__in=Project.objects.public())
            .exclude(image="")
            .select_related("project")
            .order_by("project_id", "display_order", "pk")[:2000]
        )

    def location(self, obj):
        return obj.project.get_absolute_url()

    def lastmod(self, obj):
        return obj.updated_at

    def get_urls(self, page=1, site=None, protocol=None):
        urls = super().get_urls(page=page, site=site, protocol=protocol)
        page_items = list(self.paginator.page(page))
        for entry, obj in zip(urls, page_items):
            try:
                entry["images"] = [
                    {
                        "loc": obj.image.url,
                        "title": obj.alt_text or obj.project.name,
                        "caption": obj.caption or obj.project.name,
                    }
                ]
            except ValueError:
                entry["images"] = []
        return urls
