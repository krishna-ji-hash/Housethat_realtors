"""Rule-based SEO score and related-content suggestions (no manual fill required)."""

from __future__ import annotations

from dataclasses import dataclass

from django.db.models import Q
from django.urls import reverse

from .models import Article, Location, Project


@dataclass
class ScoreRule:
    key: str
    label: str
    passed: bool
    weight: int


def _len_ok(value: str, low: int, high: int) -> bool:
    n = len((value or "").strip())
    return low <= n <= high


def score_project(project: Project) -> dict:
    title = project.resolved_seo_title()
    desc = project.resolved_meta_description()
    rules = [
        ScoreRule("title", "SEO title present", bool((title or "").strip()), 15),
        ScoreRule("title_len", "Title length ~50–60", _len_ok(title, 30, 70), 10),
        ScoreRule("description", "Meta description present", bool((desc or "").strip()), 15),
        ScoreRule("desc_len", "Description length ~120–170", _len_ok(desc, 110, 180), 10),
        ScoreRule("image", "Featured or OG image", bool(project.image or project.og_image), 10),
        ScoreRule("focus", "Focus keyword set", bool((project.focus_keyword or "").strip()), 5),
        ScoreRule("coords", "Map coordinates", project.has_coordinates, 5),
        ScoreRule(
            "canonical",
            "Canonical blank or https",
            not (project.canonical_url or "").strip() or project.canonical_url.startswith("https://"),
            5,
        ),
        ScoreRule("schema", "Schema auto or override", True, 10),
        ScoreRule("content", "Overview text", bool((project.description or "").strip()), 10),
        ScoreRule("slug", "URL slug", bool((project.slug or "").strip()), 5),
    ]
    total = sum(r.weight for r in rules)
    earned = sum(r.weight for r in rules if r.passed)
    score = round(100 * earned / total) if total else 0
    return {
        "score": score,
        "rules": rules,
        "object": project,
        "edit_url": reverse("crm:project_edit", args=[project.pk]) + "?section=seo",
        "kind": "project",
    }


def score_article(article: Article) -> dict:
    title = (article.seo_title or article.title or "").strip()
    desc = (article.seo_description or article.excerpt or "").strip()
    rules = [
        ScoreRule("title", "SEO title present", bool(title), 20),
        ScoreRule("title_len", "Title length ~50–60", _len_ok(title, 30, 70), 10),
        ScoreRule("description", "Meta description present", bool(desc), 20),
        ScoreRule("desc_len", "Description length ~120–170", _len_ok(desc, 110, 180), 10),
        ScoreRule("image", "Article or OG image", bool(article.image or article.og_image), 15),
        ScoreRule("body", "Body content", bool((article.body or "").strip()), 15),
        ScoreRule("index", "Indexed when published", article.robots_index or not article.published, 10),
    ]
    total = sum(r.weight for r in rules)
    earned = sum(r.weight for r in rules if r.passed)
    score = round(100 * earned / total) if total else 0
    return {
        "score": score,
        "rules": rules,
        "object": article,
        "edit_url": reverse("crm:article_edit", args=[article.pk]),
        "kind": "article",
    }


def score_location(location: Location) -> dict:
    title = location.resolved_seo_title()
    desc = location.resolved_seo_description()
    rules = [
        ScoreRule("title", "SEO title present", bool(title), 20),
        ScoreRule("description", "Meta description present", bool(desc), 20),
        ScoreRule("address", "City / address", bool(location.city or location.address), 15),
        ScoreRule("coords", "Map pin", location.has_coordinates, 15),
        ScoreRule("image", "Location image", bool(location.image), 15),
        ScoreRule("about", "Description", bool((location.about or location.summary or "").strip()), 15),
    ]
    total = sum(r.weight for r in rules)
    earned = sum(r.weight for r in rules if r.passed)
    score = round(100 * earned / total) if total else 0
    return {
        "score": score,
        "rules": rules,
        "object": location,
        "edit_url": reverse("crm:location_edit", args=[location.pk]),
        "kind": "location",
    }


def related_link_suggestions(project: Project, limit: int = 5) -> list[dict]:
    """Internal link ideas from same location / builder / keyword overlap."""
    suggestions = []
    seen = {project.pk}
    qs = Project.objects.public().exclude(pk=project.pk)
    if project.location_id:
        for item in qs.filter(location_id=project.location_id)[:limit]:
            seen.add(item.pk)
            suggestions.append(
                {
                    "label": item.name,
                    "reason": f"Same location · {project.location.name}",
                    "url": item.get_absolute_url(),
                }
            )
    if project.builder_id and len(suggestions) < limit:
        for item in qs.filter(builder_id=project.builder_id).exclude(pk__in=seen)[: limit - len(suggestions)]:
            seen.add(item.pk)
            suggestions.append(
                {
                    "label": item.name,
                    "reason": f"Same builder · {project.builder.name}",
                    "url": item.get_absolute_url(),
                }
            )
    focus = (project.focus_keyword or "").strip()
    if focus and len(suggestions) < limit:
        for item in qs.filter(Q(name__icontains=focus) | Q(focus_keyword__icontains=focus)).exclude(pk__in=seen)[
            : limit - len(suggestions)
        ]:
            suggestions.append({"label": item.name, "reason": f"Keyword · {focus}", "url": item.get_absolute_url()})
    if project.location_id and len(suggestions) < limit:
        suggestions.append(
            {
                "label": str(project.location),
                "reason": "Location page",
                "url": project.location.get_absolute_url(),
            }
        )
    return suggestions[:limit]


def low_score_projects(limit: int = 20, threshold: int = 70) -> list[dict]:
    rows = []
    for project in Project.objects.filter(archived_at__isnull=True).select_related("location", "builder")[:200]:
        result = score_project(project)
        if result["score"] < threshold:
            rows.append(result)
    rows.sort(key=lambda row: row["score"])
    return rows[:limit]
