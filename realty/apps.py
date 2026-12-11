from django.apps import AppConfig


class RealtyConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "realty"

    def ready(self):
        from .slugs import connect_slug_change_signals

        connect_slug_change_signals()
