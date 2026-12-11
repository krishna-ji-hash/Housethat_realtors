"""Heuristic AI-assist drafts for articles.

These are auto-generated drafts / suggestions from page content — not live LLM calls.
Editors must human-review (`ai_content_reviewed`) before answers go public.
"""

from __future__ import annotations

import re
from html import unescape

from django.db.models import Q
from django.utils.html import strip_tags

from .models import Article, Builder, Location, Project

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
HEADING_RE = re.compile(r"<h[1-3][^>]*>(.*?)</h[1-3]>", re.I | re.S)
LIST_ITEM_RE = re.compile(r"<li[^>]*>(.*?)</li>", re.I | re.S)


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", unescape(strip_tags(text or ""))).strip()


def _sentences(text: str) -> list[str]:
    plain = _plain(text)
    if not plain:
        return []
    parts = [part.strip() for part in SENTENCE_SPLIT.split(plain) if part.strip()]
    return [part for part in parts if len(part) > 40]


def _headings(html: str) -> list[str]:
    return [_plain(match) for match in HEADING_RE.findall(html or "") if _plain(match)]


def draft_ai_summary(article: Article, *, max_chars: int = 420) -> str:
    """Auto-generated summary draft from excerpt + opening sentences."""
    chunks = []
    excerpt = (article.excerpt or "").strip()
    if excerpt:
        chunks.append(excerpt)
    for sentence in _sentences(article.body)[:3]:
        if sentence not in chunks:
            chunks.append(sentence)
    draft = " ".join(chunks).strip()
    if len(draft) > max_chars:
        draft = draft[: max_chars - 1].rsplit(" ", 1)[0] + "…"
    return draft


def suggest_key_takeaways(article: Article, *, limit: int = 5) -> list[str]:
    headings = _headings(article.body)
    items = [_plain(match) for match in LIST_ITEM_RE.findall(article.body or "") if _plain(match)]
    takeaways = []
    for item in headings + items + _sentences(article.body):
        clean = item.strip(" •-\t")
        if len(clean) < 24 or clean in takeaways:
            continue
        takeaways.append(clean[:180])
        if len(takeaways) >= limit:
            break
    if not takeaways and (article.excerpt or "").strip():
        takeaways = [article.excerpt.strip()[:180]]
    return takeaways


def suggest_important_questions(article: Article, *, limit: int = 5) -> list[str]:
    questions = []
    for heading in _headings(article.body):
        q = heading if heading.endswith("?") else f"What should buyers know about {heading}?"
        if q not in questions:
            questions.append(q[:180])
        if len(questions) >= limit:
            break
    title = (article.title or "").strip()
    if title and len(questions) < limit:
        seed = f"What is important about {title}?"
        if seed not in questions:
            questions.append(seed)
    if article.category and len(questions) < limit:
        questions.append(f"How does this {article.category.lower()} update affect homebuyers?")
    return questions[:limit]


def suggest_related_entities(article: Article, *, limit: int = 6) -> dict[str, list]:
    tokens = [t.strip() for t in (article.tags or "").replace(",", " ").split() if len(t.strip()) > 2]
    title_bits = [w for w in re.split(r"\W+", article.title or "") if len(w) > 3]
    needles = list(dict.fromkeys(tokens + title_bits))[:8]
    projects, locations, builders = [], [], []
    if needles:
        q = Q()
        for needle in needles:
            q |= Q(name__icontains=needle)
        projects = list(Project.objects.public().filter(q)[:limit])
        locations = list(Location.objects.filter(q)[:limit])
        builders = list(Builder.objects.public().filter(q)[:limit])
    return {"projects": projects, "locations": locations, "builders": builders}


def suggest_internal_references(article: Article, *, limit: int = 5) -> list[str]:
    base = Article.objects.live().exclude(pk=article.pk or 0)
    preferred = list(base.filter(category=article.category).order_by("-published_at", "-updated_at")[:limit])
    if len(preferred) < limit:
        preferred.extend(
            list(base.exclude(pk__in=[a.pk for a in preferred]).order_by("-published_at", "-updated_at")[: limit - len(preferred)])
        )
    return [f"{item.title} — {item.get_absolute_url()}" for item in preferred]


def build_suggestions(article: Article) -> dict:
    return {
        "ai_summary": draft_ai_summary(article),
        "key_takeaways": "\n".join(suggest_key_takeaways(article)),
        "important_questions": "\n".join(suggest_important_questions(article)),
        "internal_references": "\n".join(suggest_internal_references(article)),
        "related": suggest_related_entities(article),
    }


def apply_suggestions(article: Article, *, overwrite: bool = False) -> Article:
    """Fill blank AI-assist fields (or overwrite). Always clears the review flag."""
    suggestions = build_suggestions(article)
    if overwrite or not (article.ai_summary or "").strip():
        article.ai_summary = suggestions["ai_summary"]
    if overwrite or not (article.key_takeaways or "").strip():
        article.key_takeaways = suggestions["key_takeaways"]
    if overwrite or not (article.important_questions or "").strip():
        article.important_questions = suggestions["important_questions"]
    if overwrite or not (article.internal_references or "").strip():
        article.internal_references = suggestions["internal_references"]
    article.ai_content_reviewed = False
    article.ai_content_reviewed_at = None
    article.ai_content_reviewed_by = None
    return article


def build_llms_txt(*, site=None, request=None) -> str:
    from django.urls import reverse

    from .models import SiteSetting

    site = site or SiteSetting.load()
    origin = ""
    if request is not None:
        origin = f"{request.scheme}://{request.get_host()}"
    lines = [
        f"# {site.company_name or 'HouseThat Realtors'}",
        "",
        f"> {(site.seo_description or site.tagline or 'Real estate guidance for Delhi NCR.').strip()}",
        "",
        "## Site",
        f"- Home: {origin + '/' if origin else '/'}",
        f"- Properties: {origin + reverse('listing') if origin else reverse('listing')}",
        f"- Insights: {origin + reverse('insights') if origin else reverse('insights')}",
        f"- Contact: {origin + reverse('contact_us') if origin else reverse('contact_us')}",
        "",
        "## Reviewed insights (human-approved AI answers)",
    ]
    articles = (
        Article.objects.live()
        .filter(ai_content_reviewed=True, format=Article.ARTICLE)
        .exclude(category="Web Stories")
        .order_by("-published_at", "-updated_at")[:50]
    )
    if not articles:
        lines.append("- None reviewed yet.")
    for article in articles:
        url = origin + article.get_absolute_url() if origin else article.get_absolute_url()
        lines.append(f"### {article.title}")
        lines.append(f"- URL: {url}")
        if article.short_answer:
            lines.append(f"- Short answer: {article.short_answer.strip()}")
        elif article.ai_summary:
            lines.append(f"- Summary: {article.ai_summary.strip()[:280]}")
        lines.append("")
    extra = (site.llms_extra or "").strip()
    if extra:
        lines.extend(["", "## Notes", extra, ""])
    return "\n".join(lines).rstrip() + "\n"
