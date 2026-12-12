"""Role definitions for the staff dashboard.

Roles are Django groups. Super Admin maps to ``is_superuser``. Group
permissions are re-synced after every migration so they stay authoritative.
"""

from django.conf import settings

SUPER_ADMIN = "Super Admin"
MANAGER = "Manager"
SALES_AGENT = "Sales Agent"
CONTENT_EDITOR = "Content Editor"
SEO_MANAGER = "SEO Manager"

ROLE_ORDER = [SUPER_ADMIN, MANAGER, SALES_AGENT, CONTENT_EDITOR, SEO_MANAGER]
PRIVILEGED_ROLES = {SUPER_ADMIN, MANAGER}

_CRUD = ("view", "add", "change")

ROLE_PERMISSIONS = {
    SUPER_ADMIN: [],
    MANAGER: [
        "crm.access_dashboard",
        "crm.view_reports",
        "crm.view_auditlog",
        "crm.view_security_log",
        "auth.view_user",
        "auth.add_user",
        "auth.change_user",
        *[f"realty.{a}_lead" for a in _CRUD],
        "realty.assign_lead",
        "realty.view_all_leads",
        *[f"crm.{a}_sitevisit" for a in (*_CRUD, "delete")],
        *[f"crm.{a}_followuptask" for a in _CRUD],
        "crm.view_automationevent",
        "crm.view_automationrule",
        "crm.change_automationrule",
        *[f"realty.{a}_project" for a in _CRUD],
        "realty.delete_project",
        "realty.publish_project",
        *[f"realty.{a}_builder" for a in _CRUD],
        "realty.delete_builder",
        *[f"realty.{a}_location" for a in _CRUD],
        "realty.delete_location",
        *[f"realty.{a}_amenitycatalog" for a in _CRUD],
        "realty.view_article",
        "realty.publish_article",
        "realty.delete_article",
        "realty.view_testimonial",
        "realty.change_testimonial",
        "realty.delete_testimonial",
        *[f"realty.{a}_companypage" for a in _CRUD],
        *[f"realty.{a}_companymilestone" for a in _CRUD],
        *[f"realty.{a}_teammember" for a in _CRUD],
        *[f"realty.{a}_contactfaq" for a in _CRUD],
        "realty.change_sitesetting",
        "realty.view_sitesetting",
        "realty.view_sitesection",
        "realty.change_sitesection",
    ],
    SALES_AGENT: [
        "crm.access_dashboard",
        *[f"realty.{a}_lead" for a in _CRUD],
        *[f"crm.{a}_sitevisit" for a in (*_CRUD, "delete")],
        *[f"crm.{a}_followuptask" for a in _CRUD],
        "realty.view_project",
        "realty.view_builder",
        "realty.view_location",
    ],
    CONTENT_EDITOR: [
        "crm.access_dashboard",
        *[f"realty.{a}_project" for a in _CRUD],
        "realty.delete_project",
        *[f"realty.{a}_builder" for a in _CRUD],
        "realty.delete_builder",
        *[f"realty.{a}_location" for a in _CRUD],
        "realty.delete_location",
        *[f"realty.{a}_amenitycatalog" for a in _CRUD],
        *[f"realty.{a}_article" for a in _CRUD],
        "realty.delete_article",
        *[f"realty.{a}_testimonial" for a in _CRUD],
        "realty.delete_testimonial",
        *[f"realty.{a}_companypage" for a in _CRUD],
        *[f"realty.{a}_companymilestone" for a in _CRUD],
        *[f"realty.{a}_teammember" for a in _CRUD],
        *[f"realty.{a}_contactfaq" for a in _CRUD],
        "realty.view_sitesetting",
        "realty.change_sitesetting",
        "realty.view_sitesection",
        "realty.change_sitesection",
    ],
    SEO_MANAGER: [
        "crm.access_dashboard",
        "realty.view_project",
        "realty.change_project",
        "realty.view_article",
        "realty.change_article",
        "realty.view_builder",
        "realty.view_location",
        "realty.view_sitesetting",
        "realty.change_sitesetting",
        "realty.view_sitesection",
        "realty.change_sitesection",
    ],
}


def ensure_roles(sender=None, **kwargs):
    from django.contrib.auth.models import Group, Permission

    for role, perm_names in ROLE_PERMISSIONS.items():
        if role == SUPER_ADMIN:
            continue
        group, _ = Group.objects.get_or_create(name=role)
        perms = []
        for dotted in perm_names:
            app_label, codename = dotted.split(".", 1)
            perm = Permission.objects.filter(content_type__app_label=app_label, codename=codename).first()
            if perm:
                perms.append(perm)
        group.permissions.set(perms)


def role_names(user):
    if not getattr(user, "is_authenticated", False):
        return []
    names = []
    if user.is_superuser:
        names.append(SUPER_ADMIN)
    cached = getattr(user, "_crm_group_names", None)
    if cached is None:
        cached = set(user.groups.values_list("name", flat=True))
        user._crm_group_names = cached
    names.extend(role for role in ROLE_ORDER if role in cached and role not in names)
    return names


def primary_role(user):
    names = role_names(user)
    return names[0] if names else "Staff"


def is_privileged(user):
    return bool(PRIVILEGED_ROLES.intersection(role_names(user)))


def mfa_required(user):
    return getattr(settings, "CRM_REQUIRE_MFA", False) and is_privileged(user)


def has_role(user, *roles):
    return bool(set(roles).intersection(role_names(user)))
