from django.contrib.contenttypes.models import ContentType

from .models import AuditLog


def client_ip(request):
    if request is None:
        return None
    return request.META.get("REMOTE_ADDR") or None


def log(action, summary, *, request=None, actor=None, target=None, changes=None, security=False):
    if actor is None and request is not None and getattr(request, "user", None) and request.user.is_authenticated:
        actor = request.user
    entry = AuditLog(
        actor=actor if getattr(actor, "pk", None) else None,
        actor_label=(actor.get_full_name() or actor.get_username()) if getattr(actor, "pk", None) else "Website",
        action=action,
        summary=summary[:240],
        changes=changes or {},
        is_security=security,
        ip_address=client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:200] if request is not None else ""),
    )
    if target is not None and getattr(target, "pk", None):
        entry.target_type = ContentType.objects.get_for_model(target)
        entry.target_id = target.pk
        entry.target_repr = str(target)[:200]
    entry.save()
    return entry


def diff(instance, before, fields):
    changes = {}
    for field in fields:
        old = before.get(field)
        new = getattr(instance, field, None)
        if hasattr(new, "pk"):
            new = str(new)
        if old != new:
            changes[field] = {"from": "" if old is None else str(old), "to": "" if new is None else str(new)}
    return changes


def snapshot(instance, fields):
    data = {}
    for field in fields:
        value = getattr(instance, field, None)
        data[field] = str(value) if hasattr(value, "pk") else value
    return data
