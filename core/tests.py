from datetime import date, time

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from .models import Cohort, Group, Membership
from .permissions import can_facilitate_group, can_view_group, groups_for


class CohortWorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        accounts = get_user_model().objects
        cls.organizer = accounts.create_user("organizer")
        cls.facilitator = accounts.create_user("facilitator")
        cls.fellow = accounts.create_user("fellow")
        cls.other_fellow = accounts.create_user("other-fellow")
        cls.unassigned = accounts.create_user("unassigned")
        cls.parked = accounts.create_user("parked")
        cls.parked.is_active = False
        cls.parked.save(update_fields=["is_active"])

        cls.cohort = Cohort.objects.create(name="Spring cohort", start_date=date(2027, 3, 1))
        cls.cohort.organizers.add(cls.organizer)
        cls.other_cohort = Cohort.objects.create(name="Unrelated cohort", start_date=date(2027, 5, 3))
        cls.group = Group.objects.create(
            cohort=cls.cohort, name="Open methods", weekday=0, start_time=time(14), timezone="UTC",
        )
        cls.group.facilitators.add(cls.facilitator)
        cls.other_group = Group.objects.create(cohort=cls.cohort, name="Other group")
        cls.outside_group = Group.objects.create(cohort=cls.other_cohort, name="Unrelated group")
        cls.membership = Membership.objects.create(cohort=cls.cohort, group=cls.group, user=cls.fellow)
        cls.outside_membership = Membership.objects.create(
            cohort=cls.other_cohort, group=cls.outside_group, user=cls.other_fellow,
        )

    def cohort_url(self, name="cohort_detail", cohort=None, **kwargs):
        return reverse(f"core:{name}", kwargs={"cohort_id": (cohort or self.cohort).pk, **kwargs})

    def group_url(self, name="group_detail", group=None, **kwargs):
        return reverse(f"core:{name}", kwargs={"group_id": (group or self.group).pk, **kwargs})

    def test_anonymous_users_sign_in_and_fellows_see_only_their_group(self):
        dashboard = reverse("core:dashboard")
        self.assertRedirects(self.client.get(dashboard), reverse("login") + f"?next={dashboard}")
        self.client.force_login(self.fellow)
        self.assertContains(self.client.get(dashboard), self.group.name)
        self.assertNotContains(self.client.get(dashboard), self.other_group.name)
        page = self.client.get(self.cohort_url())
        self.assertContains(page, self.group.name)
        self.assertNotContains(page, self.other_group.name)
        self.assertNotContains(page, "Cohort roster")
        self.assertEqual(self.client.get(self.group_url(group=self.other_group)).status_code, 404)
        self.assertEqual(self.client.get(self.cohort_url(cohort=self.other_cohort)).status_code, 404)

    def test_facilitator_sees_assigned_group_and_cannot_manage_roster(self):
        self.client.force_login(self.facilitator)
        page = self.client.get(self.group_url())
        self.assertContains(page, "Monday at 14:00 UTC")
        self.assertContains(page, self.fellow.username)
        self.assertNotContains(page, "Grant facilitator access")
        self.assertNotContains(page, self.other_fellow.username)
        self.assertEqual(self.client.get(self.group_url(group=self.other_group)).status_code, 404)
        self.assertEqual(self.client.get(self.cohort_url("membership_add")).status_code, 404)
        self.assertTrue(can_facilitate_group(self.facilitator, self.group))

    def test_organizer_can_see_every_group_in_own_cohort(self):
        self.client.force_login(self.organizer)
        page = self.client.get(self.cohort_url())
        self.assertContains(page, self.group.name)
        self.assertContains(page, self.other_group.name)
        self.assertContains(page, "Cohort roster")
        self.assertEqual(self.client.post(self.group_url("group_edit", group=self.outside_group)).status_code, 404)
        self.assertEqual(self.client.post(self.cohort_url("cohort_edit", self.other_cohort)).status_code, 404)
        self.assertEqual(
            self.client.get(self.cohort_url("membership_edit", membership_id=self.outside_membership.pk)).status_code,
            404,
        )

    def test_only_platform_grant_allows_cohort_creation(self):
        self.client.force_login(self.organizer)
        url = reverse("core:cohort_create")
        payload = {
            "name": "Summer cohort", "start_date": "2027-06-01", "weeks": 12,
            "duration_minutes": 90, "timezone": "Asia/Kolkata", "status": Cohort.Status.DRAFT,
        }
        self.assertEqual(self.client.post(url, payload).status_code, 403)
        self.organizer.user_permissions.add(Permission.objects.get(codename="add_cohort"))
        response = self.client.post(url, payload)
        created = Cohort.objects.get(name=payload["name"])
        self.assertRedirects(response, self.cohort_url(cohort=created))
        self.assertTrue(created.organizers.filter(pk=self.organizer.pk).exists())

    def test_organizer_creates_and_edits_a_group_with_schedule_validation(self):
        self.client.force_login(self.organizer)
        url = self.cohort_url("group_create")
        data = {"name": "Interview methods", "weekday": "", "start_time": "09:30", "timezone": "Asia/Kolkata"}
        self.assertContains(self.client.post(url, data), "Choose a weekday and a start time together.")
        data["weekday"] = 0
        response = self.client.post(url, data)
        created = self.cohort.groups.get(name=data["name"])
        self.assertRedirects(response, self.group_url(group=created))
        self.assertContains(self.client.post(url, data), "This cohort already has a group with that name.")
        data["start_time"] = "10:45"
        self.assertRedirects(self.client.post(self.group_url("group_edit", group=created), data), self.group_url(group=created))
        created.refresh_from_db()
        self.assertEqual(created.start_time, time(10, 45))

    def test_organizer_adds_existing_account_and_only_uses_own_groups(self):
        self.client.force_login(self.organizer)
        url = self.cohort_url("membership_add")
        data = {"username": self.unassigned.username, "group": self.outside_group.pk, "is_active": "on"}
        self.assertContains(self.client.post(url, data), "Select a valid choice.")
        self.assertFalse(self.cohort.memberships.filter(user=self.unassigned).exists())
        data["group"] = self.other_group.pk
        self.assertRedirects(self.client.post(url, data), self.cohort_url())
        self.assertContains(self.client.post(url, data), "This account is already on the cohort roster.")
        self.client.force_login(self.unassigned)
        self.assertEqual(self.client.get(self.group_url(group=self.other_group)).status_code, 200)

    def test_organizer_moves_and_pauses_a_fellow_and_access_follows(self):
        self.client.force_login(self.organizer)
        url = self.cohort_url("membership_edit", membership_id=self.membership.pk)
        self.assertRedirects(self.client.post(url, {"group": self.other_group.pk, "is_active": "on"}), self.cohort_url())
        self.assertFalse(can_view_group(self.fellow, self.group))
        self.assertTrue(can_view_group(self.fellow, self.other_group))

        self.group.facilitators.add(self.fellow)
        self.outside_group.facilitators.add(self.fellow)
        self.assertRedirects(self.client.post(url, {"group": self.other_group.pk}), self.cohort_url())
        self.assertFalse(can_view_group(self.fellow, self.other_group))
        self.assertFalse(can_facilitate_group(self.fellow, self.group))
        self.assertTrue(can_facilitate_group(self.fellow, self.outside_group))
        self.assertContains(
            self.client.post(self.group_url("facilitator_add"), {"username": self.fellow.username}),
            "Restore this fellow’s cohort access",
        )

    def test_organizer_grants_and_removes_facilitator_access_via_post(self):
        self.client.force_login(self.organizer)
        add_url = self.group_url("facilitator_add")
        remove_url = self.group_url("facilitator_remove", user_id=self.unassigned.pk)
        self.assertEqual(self.client.get(add_url).status_code, 405)
        self.assertContains(
            self.client.post(add_url, {"username": self.parked.username}),
            "Enter the exact username of an active Junto account.",
        )
        self.assertRedirects(self.client.post(add_url, {"username": self.unassigned.username}), self.group_url())
        self.assertTrue(can_facilitate_group(self.unassigned, self.group))
        self.assertFalse(can_view_group(self.unassigned, self.other_group))
        self.assertEqual(self.client.get(remove_url).status_code, 405)
        self.assertRedirects(self.client.post(remove_url), self.group_url())
        self.assertFalse(can_view_group(self.unassigned, self.group))

    def test_facilitator_grant_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.organizer)
        url = self.group_url("facilitator_add")
        payload = {"username": self.unassigned.username}
        self.assertEqual(client.post(url, payload).status_code, 403)
        self.assertFalse(can_facilitate_group(self.unassigned, self.group))
        client.get(self.group_url())
        payload["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertRedirects(client.post(url, payload), self.group_url())

    def test_membership_rejects_cross_cohort_group_and_malformed_rows_grant_nothing(self):
        self.membership.group = self.outside_group
        with self.assertRaises(ValidationError):
            self.membership.save()
        # A historical bulk write could bypass Python validation.
        Membership.objects.filter(pk=self.membership.pk).update(group=self.outside_group)
        self.assertFalse(groups_for(self.fellow).exists())
        self.client.force_login(self.fellow)
        self.assertEqual(self.client.get(self.group_url(group=self.outside_group)).status_code, 404)
        self.client.force_login(self.organizer)
        self.assertNotContains(self.client.get(self.cohort_url()), self.outside_group.name)

    def test_database_rejects_a_half_set_group_schedule(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Group.objects.create(cohort=self.cohort, name="Invalid group", start_time=time(9))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Group.objects.create(cohort=self.cohort, name="Invalid group", weekday=0)
