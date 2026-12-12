from django.contrib.auth.models import Group, User
from django.test import override_settings
from django.urls import reverse

from realty.models import AmenityCatalog

from .roles import CONTENT_EDITOR
from .tests import CRMTestCase


@override_settings(EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend")
class RequestedCrmFeatureTests(CRMTestCase):
    def test_floorplan_get_with_pk_returns_canonical_editor_redirect(self):
        self.login(self.editor)

        response = self.client.get(reverse("crm:floorplan_add", args=[self.project.pk]))

        self.assertRedirects(
            response,
            reverse("crm:project_edit", args=[self.project.slug]) + "?section=floorplans",
            fetch_redirect_response=False,
        )

    def test_amenity_can_be_soft_deactivated(self):
        amenity = AmenityCatalog.objects.create(name="Residents Lounge", kind="clubhouse")
        self.login(self.editor)

        response = self.client.post(reverse("crm:amenity_deactivate", args=[amenity.pk]))

        self.assertRedirects(response, reverse("crm:amenity_list"))
        amenity.refresh_from_db()
        self.assertFalse(amenity.is_active)

    def test_superuser_can_create_staff_with_one_role(self):
        self.login(self.admin)

        response = self.client.post(
            reverse("crm:team_create"),
            {
                "username": "neweditor",
                "first_name": "New",
                "last_name": "Editor",
                "email": "neweditor@example.com",
                "is_active": "on",
                "role": CONTENT_EDITOR,
            },
        )

        self.assertRedirects(response, reverse("crm:team"))
        member = User.objects.get(username="neweditor")
        self.assertTrue(member.is_staff)
        self.assertTrue(member.is_active)
        self.assertEqual(list(member.groups.values_list("name", flat=True)), [CONTENT_EDITOR])
        self.assertEqual(member.groups.get(), Group.objects.get(name=CONTENT_EDITOR))
