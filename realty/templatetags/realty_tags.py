import logging
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import PurePosixPath

from django import template
from django.core.files.base import ContentFile
from django.utils.safestring import mark_safe

register = template.Library()
logger = logging.getLogger(__name__)


@register.filter
def webp(image, width=960):
    """URL of a resized WebP copy of an uploaded image, generated once and cached in MEDIA_ROOT/cache/."""
    if not image:
        return ""
    try:
        width = int(width)
        storage = image.storage
        source = PurePosixPath(image.name)
        target = f"cache/{source.parent}/{source.stem}-{width}.webp".replace("/./", "/")
        if not storage.exists(target):
            from PIL import Image, ImageOps

            with storage.open(image.name, "rb") as handle:
                picture = ImageOps.exif_transpose(Image.open(handle))
                if picture.width > width:
                    picture = picture.resize((width, round(picture.height * width / picture.width)), Image.LANCZOS)
                if picture.mode not in ("RGB", "RGBA"):
                    picture = picture.convert("RGBA" if "A" in picture.getbands() else "RGB")
                buffer = BytesIO()
                picture.save(buffer, "WEBP", quality=80, method=4)
            storage.save(target, ContentFile(buffer.getvalue()))
        return storage.url(target)
    except Exception:  # missing file, unreadable image or read-only storage
        logger.warning("Could not create WebP copy of %s", getattr(image, "name", image), exc_info=True)
        try:
            return image.url
        except ValueError:
            return ""


RESPONSIVE_WIDTHS = (480, 960, 1440)


@register.filter
def webp_srcset(image, widths=None):
    """``srcset`` value built from WebP derivatives, e.g. ``{{ photo|webp_srcset:"480,960" }}``."""
    if not image:
        return ""
    sizes = [int(w) for w in str(widths).split(",") if w.strip().isdigit()] if widths else RESPONSIVE_WIDTHS
    return ", ".join(f"{webp(image, w)} {w}w" for w in sizes)


def warm_derivatives(image, widths=RESPONSIVE_WIDTHS):
    """Create the standard WebP sizes right after upload so the first visitor doesn't wait."""
    for width in widths:
        webp(image, width)


@register.filter
def inr_short(value):
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return value
    if amount >= Decimal("10000000"):
        crore = amount / Decimal("10000000")
        formatted = f"{crore:.2f}".rstrip("0").rstrip(".")
        return f"₹{formatted} Cr"
    if amount >= Decimal("100000"):
        lakh = amount / Decimal("100000")
        formatted = f"{lakh:.2f}".rstrip("0").rstrip(".")
        return f"₹{formatted} L"
    return f"₹{amount:,.0f}"


@register.filter
def pipe_pairs(text):
    """Split CMS multiline `A|B` rows into (left, right) pairs."""
    rows = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "|" in line:
            left, right = line.split("|", 1)
        else:
            left, right = line, ""
        rows.append((left.strip(), right.strip()))
    return rows


@register.filter
def stars(value):
    try:
        count = max(0, min(5, int(value)))
    except (TypeError, ValueError):
        count = 0
    filled = "★" * count
    empty = "☆" * (5 - count)
    return mark_safe(f'<span class="stars" aria-label="{count} out of 5">{filled}{empty}</span>')


@register.simple_tag(takes_context=True)
def is_favorite(context, project_id):
    request = context.get("request")
    if not request:
        return False
    return int(project_id) in [int(pk) for pk in request.session.get("favorites", [])]


@register.simple_tag(takes_context=True)
def in_compare(context, project_id):
    request = context.get("request")
    if not request:
        return False
    return int(project_id) in [int(pk) for pk in request.session.get("compare", [])]
