"""Shared editorial helpers for insights articles."""

from django.utils import timezone
from django.utils.text import slugify


ARTICLE_SLUG_MAX = 180


def unique_slug(model, base, exclude_pk=None, *, max_length=ARTICLE_SLUG_MAX):
    slug = slugify(base)[:max_length] or "article"
    candidate = slug
    n = 2
    qs = model.objects.all()
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=candidate).exists():
        suffix = f"-{n}"
        candidate = f"{slug[: max_length - len(suffix)]}{suffix}"
        n += 1
    return candidate


def promote_scheduled_articles():
    """Make due scheduled articles live without a separate worker."""
    from .models import Article

    now = timezone.now()
    due = list(Article.objects.filter(status=Article.SCHEDULED, scheduled_at__lte=now))
    for article in due:
        article.status = Article.PUBLISHED
        article.published = True
        if not article.published_at:
            article.published_at = timezone.localdate()
        article.save()


def snapshot_revision(article, user=None, note="save"):
    from .models import ArticleRevision

    ArticleRevision.objects.create(
        article=article,
        editor=user if getattr(user, "is_authenticated", False) else None,
        title=article.title,
        excerpt=article.excerpt,
        body=article.body,
        note=(note or "save")[:40],
    )
    keep = list(article.revisions.order_by("-created_at").values_list("pk", flat=True)[:50])
    article.revisions.exclude(pk__in=keep).delete()


def record_slug_redirect(article, old_slug):
    from .models import ArticleSlugRedirect

    if not old_slug or old_slug == article.slug:
        return
    ArticleSlugRedirect.objects.update_or_create(
        old_slug=old_slug,
        defaults={"article": article},
    )
    ArticleSlugRedirect.objects.filter(old_slug=article.slug).delete()
