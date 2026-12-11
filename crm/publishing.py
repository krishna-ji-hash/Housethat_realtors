"""Draft → Pending Review → Published → Archived workflow for property listings."""

from django.db import transaction
from django.utils import timezone

from realty.models import Project, ProjectStatusChange

from . import audit
from .access import users_with_perm
from .notifications import notify

D, P, L, A = Project.DRAFT, Project.PENDING, Project.PUBLISHED, Project.ARCHIVED

# action: (allowed from-statuses, to-status, permission, past-tense label)
TRANSITIONS = {
    "submit": ((D,), P, "realty.change_project", "submitted for review"),
    "publish": ((D, P), L, "realty.publish_project", "published"),
    "reject": ((P,), D, "realty.publish_project", "sent back to draft"),
    "unpublish": ((L,), D, "realty.publish_project", "unpublished"),
    "archive": ((D, P, L), A, "realty.change_project", "archived"),
    "restore": ((A,), D, "realty.change_project", "restored as a draft"),
}


class WorkflowError(Exception):
    pass


def allowed_actions(project, user):
    return [
        action for action, (sources, _target, perm, _label) in TRANSITIONS.items()
        if project.publication_status in sources and user.has_perm(perm)
    ]


def record(project, from_status, to_status, user, note=""):
    return ProjectStatusChange.objects.create(
        project=project, from_status=from_status, to_status=to_status, changed_by=user, note=note[:240]
    )


def set_status(project, to_status, user, note="", request=None):
    """Change status, store who/when, and write the audit trail. Caller checks permissions."""
    from_status = project.publication_status
    if from_status == to_status:
        return
    project.publication_status = to_status
    project.status_changed_at = timezone.now()
    project.status_changed_by = user
    project.save(update_fields=["publication_status", "status_changed_at", "status_changed_by", "updated_at"])
    record(project, from_status, to_status, user, note)
    audit.log(
        f"project.{to_status}",
        f"{project.name}: {dict(Project.PUBLICATION).get(from_status, 'New')} → {dict(Project.PUBLICATION)[to_status]}",
        request=request, actor=user, target=project,
        changes={"publication_status": {"from": from_status, "to": to_status}, **({"note": {"from": "", "to": note[:200]}} if note else {})},
    )


def transition(project, action, user, note="", request=None):
    if action not in TRANSITIONS:
        raise WorkflowError("Unknown action.")
    sources, target, perm, label = TRANSITIONS[action]
    if action not in allowed_actions(project, user):
        if not user.has_perm(perm):
            raise PermissionError
        raise WorkflowError(f"This property is {project.get_publication_status_display().lower()} and cannot be {label} now.")
    if target == L:
        blockers = project.publish_blockers()
        if blockers:
            raise WorkflowError("Add the missing details before publishing: " + ", ".join(blockers) + ".")
    with transaction.atomic():
        submitter = None
        if action in ("publish", "reject"):
            last_submit = project.status_changes.filter(to_status=P).select_related("changed_by").first()
            submitter = last_submit.changed_by if last_submit else None
        set_status(project, target, user, note, request=request)
        if target == L:
            from realty.placement import ensure_placements

            ensure_placements(project)
    from realty.placement import bust_placement_cache

    bust_placement_cache()
    _notify(project, action, user, submitter, note)
    return f"“{project.name}” {label}."


def _notify(project, action, actor, submitter, note):
    if action == "submit":
        reviewers = [u for u in users_with_perm("realty.publish_project") if u.pk != actor.pk]
        notify(reviewers, level="info", category="project_review", target=project,
               title=f"Property awaiting approval: {project.name}",
               body=f"Submitted by {actor.get_full_name() or actor.get_username()}.")
    elif action in ("publish", "reject") and submitter and submitter.pk != actor.pk:
        if action == "publish":
            notify([submitter], level="success", category="project_published", target=project,
                   title=f"Property published: {project.name}", body="It is now visible on the website.")
        else:
            notify([submitter], level="warning", category="project_rejected", target=project,
                   title=f"Changes requested: {project.name}", body=note or "A reviewer sent it back to draft.")
