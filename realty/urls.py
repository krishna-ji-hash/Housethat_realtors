from django.urls import path
from django.views.generic import RedirectView

from . import company_views, views

urlpatterns = [
    path("", views.home, name="home"),
    path("about-us/", company_views.about_us, name="about_us"),
    path("contact-us/", company_views.contact_us, name="contact_us"),
    path("terms-and-conditions/", company_views.terms_and_conditions, name="terms_and_conditions"),
    path("privacy-policy/", company_views.privacy_policy, name="privacy_policy"),
    path("properties/", views.listing, name="listing"),
    path("projects/feed/", views.projects_feed, name="projects_feed"),
    path("properties/<slug:slug>/", views.detail, name="project_detail"),
    path("project/<slug:slug>/", views.project_page, name="project_page"),
    path("locations/<slug:slug>/", views.sector_page, name="sector_page"),
    path("builders/", views.builders, name="builders"),
    path("builders/<slug:slug>/", views.builder_page, name="builder_page"),
    path("insights/", views.insights, name="insights"),
    path("insights/feed/", views.insights_feed, name="insights_feed"),
    path("insights/category/<slug:slug>/", views.insights_category, name="insights_category"),
    path("insights/<slug:slug>/", views.article_detail, name="article_detail"),
    path("web-stories/", views.web_stories, name="web_stories"),
    path("web-stories/<slug:slug>/", views.web_story, name="web_story"),
    path("webstories", RedirectView.as_view(pattern_name="web_stories", permanent=True), name="webstories_alias"),
    path("webstories/", RedirectView.as_view(pattern_name="web_stories", permanent=True), name="webstories_alias_slash"),
    path("newsletter/unsubscribe/<str:token>/", views.newsletter_unsubscribe, name="newsletter_unsubscribe"),
    path("compare/search/", views.compare_search, name="compare_search"),
    path("compare/", views.compare, name="compare"),
    path("favorites/", views.favorites, name="favorites"),
    path("inquiry/", views.inquiry, name="inquiry"),
    path("newsletter/", views.newsletter_subscribe, name="newsletter"),
    path("favorites/<int:project_id>/toggle/", views.toggle_favorite, name="toggle_favorite"),
    path("compare/<int:project_id>/toggle/", views.toggle_compare, name="toggle_compare"),
    path("privacy/", RedirectView.as_view(pattern_name="privacy_policy", permanent=True), name="privacy"),
    path("terms/", RedirectView.as_view(pattern_name="terms_and_conditions", permanent=True), name="terms"),
    path("disclaimer/", company_views.disclaimer, name="disclaimer"),
]
