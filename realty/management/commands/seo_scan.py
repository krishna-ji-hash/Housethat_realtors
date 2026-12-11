"""Scheduled SEO crawl: broken internal links + orphan sitemap URLs + low scores."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand
from django.test import Client
from django.urls import reverse

from realty.models import Article, Location, Project, SEOIssue
from realty.seo_audit import score_article, score_location, score_project


HREF_RE = re.compile(r"""href=["']([^"'#]+)""", re.I)


class Command(BaseCommand):
    help = "Scan public pages for broken internal links, orphan URLs, and low SEO scores."

    def add_arguments(self, parser):
        parser.add_argument("--threshold", type=int, default=70, help="SEO score threshold (default 70).")

    def handle(self, *args, **options):
        threshold = options["threshold"]
        client = Client()
        domain = Site.objects.get_current().domain
        seeds = [reverse("home"), reverse("listing"), reverse("insights"), reverse("builders"), reverse("contact_us")]
        for project in Project.objects.public()[:100]:
            seeds.append(project.get_absolute_url())
        for article in Article.objects.live()[:50]:
            seeds.append(article.get_absolute_url())
        for location in Location.objects.all()[:50]:
            seeds.append(location.get_absolute_url())

        linked = set()
        broken = []
        for path in seeds:
            response = client.get(path)
            if response.status_code >= 400:
                broken.append((path, path, f"Seed returned {response.status_code}"))
                continue
            body = response.content.decode(errors="ignore")
            for href in HREF_RE.findall(body):
                if href.startswith(("mailto:", "tel:", "javascript:", "http://", "https://")):
                    if href.startswith("http") and domain not in href:
                        continue
                    if href.startswith("http"):
                        parsed = urlparse(href)
                        href = parsed.path or "/"
                if not href.startswith("/"):
                    href = urljoin(path, href)
                if href.startswith(("/dashboard", "/admin", "/static", "/media")):
                    continue
                clean = href.split("?", 1)[0]
                linked.add(clean)
                check = client.get(clean)
                if check.status_code >= 400:
                    broken.append((path, clean, f"HTTP {check.status_code}"))

        SEOIssue.objects.filter(kind__in=[SEOIssue.BROKEN, SEOIssue.ORPHAN, SEOIssue.SCORE], is_resolved=False).update(
            is_resolved=True
        )

        for source, target, detail in broken[:200]:
            SEOIssue.objects.create(kind=SEOIssue.BROKEN, source_url=source, target_url=target, detail=detail)

        sitemap_paths = set(seeds)
        orphans = sorted(p for p in sitemap_paths if p not in linked and p != reverse("home"))
        for path in orphans[:100]:
            SEOIssue.objects.create(
                kind=SEOIssue.ORPHAN,
                source_url=path,
                target_url=path,
                detail="In crawl set but not linked from scanned pages",
            )

        for project in Project.objects.filter(archived_at__isnull=True)[:100]:
            result = score_project(project)
            if result["score"] < threshold:
                SEOIssue.objects.create(
                    kind=SEOIssue.SCORE,
                    source_url=project.get_absolute_url(),
                    detail=project.name,
                    score=result["score"],
                )
        for article in Article.objects.all()[:50]:
            result = score_article(article)
            if result["score"] < threshold:
                SEOIssue.objects.create(
                    kind=SEOIssue.SCORE,
                    source_url=article.get_absolute_url(),
                    detail=article.title,
                    score=result["score"],
                )
        for location in Location.objects.all()[:50]:
            result = score_location(location)
            if result["score"] < threshold:
                SEOIssue.objects.create(
                    kind=SEOIssue.SCORE,
                    source_url=location.get_absolute_url(),
                    detail=str(location),
                    score=result["score"],
                )

        open_count = SEOIssue.objects.filter(is_resolved=False).count()
        self.stdout.write(self.style.SUCCESS(f"SEO scan complete. Open issues: {open_count}"))
