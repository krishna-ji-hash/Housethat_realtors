from django.apps import AppConfig
from django.db.models.signals import post_migrate


class CrmConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "crm"
    verbose_name = "CRM dashboard"

    def ready(self):
        from . import signals  # noqa: F401
        from .automation import ensure_preset_rules
        from .roles import ensure_roles

        post_migrate.connect(ensure_roles, sender=self)
        post_migrate.connect(ensure_preset_rules, sender=self)
