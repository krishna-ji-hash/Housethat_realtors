from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender="realty.Project")
def sync_project_seo(sender, instance, **kwargs):
    from .services import sync_meta_from_project

    if instance.pk:
        sync_meta_from_project(instance)


@receiver(post_save, sender="realty.Article")
def sync_article_seo(sender, instance, **kwargs):
    from .services import sync_meta_from_article

    if instance.pk:
        sync_meta_from_article(instance)


@receiver(post_save, sender="realty.Location")
def sync_location_seo(sender, instance, **kwargs):
    from .services import sync_meta_from_location

    if instance.pk:
        sync_meta_from_location(instance)


@receiver(post_save, sender="realty.SiteSetting")
def sync_global_seo(sender, instance, **kwargs):
    from .services import sync_global_from_site_setting

    sync_global_from_site_setting(instance)
