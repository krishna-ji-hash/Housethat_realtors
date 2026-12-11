from django import template
from django.utils import timezone
from django.utils.html import format_html

register = template.Library()

BADGE_TONES = {
    # lead stages
    "new": "blue", "contacted": "violet", "qualified": "sky", "visit": "amber", "visit_done": "teal",
    "closed": "green",
    "negotiation": "orange", "won": "green", "lost": "slate",
    # visit statuses
    "scheduled": "blue", "confirmed": "green", "rescheduled": "amber", "completed": "teal", "cancelled": "slate", "no_show": "red",
    # notification levels
    "success": "green", "warning": "amber", "info": "blue", "error": "red",
    # misc
    "published": "green", "draft": "slate", "archived": "slate", "pending": "amber", "approved": "green",
    "open": "amber", "done": "green", "cancelled": "slate",
    "low": "slate", "normal": "blue", "high": "red",
}

LEVEL_ICONS = {"success": "check-circle", "warning": "alert", "info": "info", "error": "x-circle"}

ACTION_ICONS = {
    "lead.created": ("user-plus", "green"),
    "lead.assigned": ("users", "blue"),
    "lead.stage": ("kanban", "violet"),
    "lead.won": ("handshake", "gold"),
    "lead.updated": ("edit", "blue"),
    "lead.archived": ("archive", "slate"),
    "lead.restored": ("archive", "slate"),
    "visit.scheduled": ("calendar", "amber"),
    "visit.updated": ("calendar", "amber"),
    "visit.completed": ("check-circle", "green"),
    "project.created": ("building", "gold"),
    "project.updated": ("edit", "blue"),
    "project.archived": ("archive", "slate"),
    "project.pending": ("clock", "amber"),
    "project.published": ("check-circle", "green"),
    "project.draft": ("edit", "slate"),
    "lead.note": ("file", "blue"),
    "task.created": ("clock", "amber"),
    "task.completed": ("check-circle", "green"),
    "task.updated": ("clock", "blue"),
    "automation.retry": ("activity", "amber"),
    "lead.repeat": ("inbox", "amber"),
    "article.created": ("file", "violet"),
    "article.updated": ("file", "violet"),
}


@register.filter
def tone(value):
    return BADGE_TONES.get(str(value), "slate")


@register.filter
def level_icon(level):
    return LEVEL_ICONS.get(level, "info")


@register.filter
def action_icon(action):
    if action in ACTION_ICONS:
        return ACTION_ICONS[action][0]
    if action.endswith(".failed"):
        return "x-circle"
    prefix = action.split(".", 1)[0]
    return {"auth": "lock", "security": "shield", "builder": "briefcase", "location": "pin", "testimonial": "star"}.get(prefix, "activity")


@register.filter
def action_tone(action):
    if action in ACTION_ICONS:
        return ACTION_ICONS[action][1]
    if action.endswith(".failed") or action in ("auth.login_failed", "security.permission_denied", "auth.locked"):
        return "red"
    return "slate"


@register.filter
def initials(value):
    text = value.get_full_name() or value.get_username() if hasattr(value, "get_username") else str(value or "")
    parts = [p for p in text.replace(".", " ").split() if p]
    return "".join(p[0] for p in parts[:2]).upper() or "—"


@register.filter
def display_name(user):
    if not user:
        return "Unassigned"
    return user.get_full_name() or user.get_username()


@register.simple_tag
def icon(name, size=18, extra_class=""):
    return format_html(
        '<svg class="i {}" width="{}" height="{}" aria-hidden="true" focusable="false"><use href="#i-{}"></use></svg>',
        extra_class, size, size, name,
    )


@register.filter
def field_label(name):
    return str(name).replace("_", " ").capitalize()


@register.filter
def split_pairs(value):
    """``"a:Alpha,b:Beta"`` → ``[("a", "Alpha"), ("b", "Beta")]`` for small static lists in templates."""
    return [tuple(part.split(":", 1)) for part in str(value).split(",") if ":" in part]


@register.filter
def is_past(value):
    return bool(value and value < timezone.now())


@register.filter
def get_index(sequence, index):
    try:
        return sequence[int(index)]
    except (IndexError, TypeError, ValueError):
        return ""


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.filter
def conic(items):
    """Build a CSS conic-gradient from chart items with ``value`` and ``color``."""
    total = sum(i["value"] for i in items)
    if not total:
        return "conic-gradient(#E5EAF0 0 100%)"
    stops, cursor = [], 0.0
    for item in items:
        if not item["value"]:
            continue
        end = cursor + item["value"] / total * 100
        stops.append(f"{item['color']} {cursor:.2f}% {end:.2f}%")
        cursor = end
    return "conic-gradient(" + ", ".join(stops) + ")"
