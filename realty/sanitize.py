"""Allowlisted HTML for article bodies. Editor, preview and public pages share this pipeline."""

import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

from django.utils.html import strip_tags
from django.utils.text import slugify

ALLOWED_TAGS = {
    "p", "br", "h2", "h3", "h4", "ul", "ol", "li", "strong", "em", "b", "i", "u", "s", "strike",
    "blockquote", "a", "img", "figure", "figcaption", "hr", "table", "thead", "tbody", "tfoot",
    "tr", "th", "td", "caption", "aside", "pre", "code", "iframe", "div",
}
ALLOWED_ATTRS = {
    "a": {"href", "rel", "target", "title"},
    "img": {"src", "alt", "width", "height", "class", "title"},
    "h2": {"id"},
    "h3": {"id"},
    "h4": {"id"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan"},
    "figure": {"class"},
    "aside": {"class"},
    "div": {"class"},
    "table": {"class"},
    "iframe": {"src", "title", "width", "height", "allow", "allowfullscreen", "loading", "referrerpolicy"},
    "blockquote": {"class"},
}
ALLOWED_CLASSES = {
    "align-left", "align-center", "align-right",
    "ht-callout", "ht-callout-info", "ht-callout-note",
    "ht-cta", "prose-table",
}
VOID = {"br", "img", "hr"}
SKIP_ALWAYS = {"script", "style", "svg", "object", "embed", "link", "meta"}
YOUTUBE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be",
    "youtube-nocookie.com", "www.youtube-nocookie.com",
}
HTML_MARK = re.compile(
    r"</?(p|h[2-4]|ul|ol|li|div|table|thead|tbody|tr|th|td|blockquote|strong|em|b|i|u|s|a|img|figure|figcaption|br|hr|pre|code|aside)(\s|>|/)",
    re.I,
)
YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
HEADING_RE = re.compile(r"<h([234])(\s[^>]*)?>(.*?)</h\1>", re.I | re.S)


def looks_like_html(raw):
    return bool(HTML_MARK.search(raw or ""))


def _safe_url(value):
    raw = (value or "").strip()
    if not raw or raw.lower().startswith(("javascript:", "vbscript:", "data:")):
        return ""
    parsed = urlparse(raw)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return raw
    if raw.startswith("/") and not raw.startswith("//"):
        return raw
    return ""


def _youtube_embed(value):
    raw = (value or "").strip()
    parsed = urlparse(raw)
    host = (parsed.netloc or "").lower()
    if host not in YOUTUBE_HOSTS:
        return ""
    video_id = ""
    if "youtu.be" in host:
        video_id = parsed.path.strip("/").split("/")[0]
    elif "/embed/" in parsed.path:
        video_id = parsed.path.split("/embed/")[-1].split("/")[0]
    elif parsed.path.endswith("/watch") or parsed.path == "/watch":
        video_id = (parse_qs(parsed.query).get("v") or [""])[0]
    video_id = video_id.split("?")[0].split("&")[0]
    if not YOUTUBE_ID.match(video_id):
        return ""
    return f"https://www.youtube-nocookie.com/embed/{video_id}"


def _safe_class(value):
    return " ".join(token for token in (value or "").split() if token in ALLOWED_CLASSES)


def _int_attr(value, maximum=50):
    raw = str(value or "").strip()
    if raw.isdigit() and 1 <= int(raw) <= maximum:
        return raw
    return ""


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.stack = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in SKIP_ALWAYS:
            self.skip += 1
            return
        if tag not in ALLOWED_TAGS:
            if tag not in VOID:
                self.skip += 1
            return
        if self.skip:
            return
        attr_map = {name.lower(): value for name, value in attrs if value is not None}
        if tag == "div":
            classes = _safe_class(attr_map.get("class", ""))
            if "ht-callout" not in classes.split() and "ht-cta" not in classes.split():
                self.stack.append(("div", False))
                return
        cleaned = []
        allowed = ALLOWED_ATTRS.get(tag, set())
        for name, value in attr_map.items():
            if name.startswith("on") or name not in allowed:
                continue
            if name == "href":
                value = _safe_url(value)
                if not value:
                    continue
                cleaned.append(("href", value))
                cleaned.append(("rel", "noopener noreferrer"))
                continue
            if name == "src":
                value = _youtube_embed(value) if tag == "iframe" else _safe_url(value)
                if not value:
                    continue
                cleaned.append(("src", value))
                continue
            if name == "id":
                value = "".join(ch for ch in value if ch.isalnum() or ch in "-_")[:80]
                if value:
                    cleaned.append(("id", value))
                continue
            if name == "class":
                value = _safe_class(value)
                if value:
                    cleaned.append(("class", value))
                continue
            if name in {"colspan", "rowspan"}:
                value = _int_attr(value)
                if value:
                    cleaned.append((name, value))
                continue
            if name in {"width", "height"}:
                digits = "".join(ch for ch in str(value) if ch.isdigit())
                if digits and int(digits) <= 2400:
                    cleaned.append((name, digits))
                continue
            if name == "target" and value == "_blank":
                cleaned.append(("target", "_blank"))
                continue
            if name == "allow" and tag == "iframe":
                cleaned.append(("allow", "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"))
                continue
            if name == "loading":
                cleaned.append(("loading", "lazy"))
                continue
            if name == "referrerpolicy":
                cleaned.append(("referrerpolicy", "strict-origin-when-cross-origin"))
                continue
            if name == "allowfullscreen":
                cleaned.append(("allowfullscreen", "allowfullscreen"))
                continue
            cleaned.append((name, str(value)[:300]))
        if tag == "iframe" and not any(name == "src" for name, _ in cleaned):
            return
        if tag == "img" and not any(name == "src" for name, _ in cleaned):
            return
        if tag == "a" and not any(name == "href" for name, _ in cleaned):
            self.stack.append(("span", False))
            return
        attr = "".join(f' {name}="{escape(value, quote=True)}"' for name, value in cleaned)
        if tag in VOID:
            self.parts.append(f"<{tag}{attr}>")
            return
        self.stack.append((tag, True))
        self.parts.append(f"<{tag}{attr}>")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in SKIP_ALWAYS:
            if self.skip:
                self.skip -= 1
            return
        if tag not in ALLOWED_TAGS:
            if self.skip:
                self.skip -= 1
            return
        if tag in VOID:
            return
        for index in range(len(self.stack) - 1, -1, -1):
            current, opened = self.stack[index]
            if current == tag or (current == "span" and tag == "a"):
                dropped = self.stack[index:]
                self.stack = self.stack[:index]
                for item, was_open in reversed(dropped):
                    if was_open:
                        self.parts.append(f"</{item}>")
                return

    def handle_data(self, data):
        if data and not self.skip:
            self.parts.append(escape(data))

    def close(self):
        super().close()
        while self.stack:
            current, opened = self.stack.pop()
            if opened:
                self.parts.append(f"</{current}>")


def _wrap_plain_text(raw):
    blocks = re.split(r"\n\s*\n", str(raw).strip())
    parts = []
    for block in blocks:
        text = escape(block.strip()).replace("\n", "<br>")
        if text:
            parts.append(f"<p>{text}</p>")
    return "".join(parts)


def _css_safe_id(raw, *, fallback="section"):
    """Slug that is safe as both an HTML id and a CSS #selector (no leading digit)."""
    ident = slugify(raw or "")[:80] or fallback
    if ident[0].isdigit():
        ident = f"section-{ident}"
    return ident[:80]


def _ensure_heading_ids(html):
    used = set(re.findall(r'\sid="([^"]+)"', html))
    def replace(match):
        level, attrs, inner = match.group(1), match.group(2) or "", match.group(3)
        if re.search(r'\sid="', attrs):
            # Keep author/editor-supplied ids intact so TOC hrefs stay aligned with stored HTML.
            existing = re.search(r'\sid="([^"]+)"', attrs)
            if existing:
                used.add(existing.group(1))
            return match.group(0)
        label = strip_tags(inner).strip()
        ident = _css_safe_id(label, fallback=f"section-{level}")
        base, n = ident, 2
        while ident in used:
            ident = f"{base}-{n}"
            n += 1
        used.add(ident)
        return f'<h{level} id="{ident}"{attrs}>{inner}</h{level}>'
    return HEADING_RE.sub(replace, html)


def sanitize_html(raw):
    """Return allowlisted HTML. Legacy plain text is escaped and wrapped, never trusted as HTML."""
    if not raw:
        return ""
    text = str(raw)
    if not looks_like_html(text):
        return _wrap_plain_text(text)
    parser = _Sanitizer()
    parser.feed(text)
    parser.close()
    return _ensure_heading_ids("".join(parser.parts))


def article_headings(raw):
    html = sanitize_html(raw)
    items = []
    for match in HEADING_RE.finditer(html):
        label = strip_tags(match.group(3)).strip()
        if not label:
            continue
        attrs = match.group(2) or ""
        ident_match = re.search(r'\sid="([^"]+)"', attrs)
        items.append(
            {
                "id": ident_match.group(1) if ident_match else _css_safe_id(label),
                "label": label,
            }
        )
    return items


def reading_minutes(text):
    words = len(re.sub(r"<[^>]+>", " ", text or "").split())
    return max(1, round(words / 200)) if words else 1
