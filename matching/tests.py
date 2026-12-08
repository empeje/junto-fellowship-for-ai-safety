from datetime import date, time

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Cohort, Group, Membership

from .models import Availability
from .services import build_plan, choose_size


class MatchingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cohort = Cohort.objects.create(name="Spring", start_date=date(2026, 3, 2), weeks=2)
        cls.organizer = get_user_model().objects.create_user(username="organizer")
        cls.cohort.organizers.add(cls.organizer)

    def add_member(self, name, *, zone="UTC", windows=(), group=None, is_active=True):
        user = get_user_model().objects.create_user(username=name)
        membership = Membership.objects.create(cohort=self.cohort, user=user, group=group, is_active=is_active)
        if windows:
            Availability.objects.create(membership=membership, timezone=zone, windows=windows)
        return membership

    def url(self, name):
        return reverse(f"matching:{name}", kwargs={"cohort_id": self.cohort.pk})

    def preview(self, minimum=2, maximum=4):
        self.client.force_login(self.organizer)
        response = self.client.post(self.url("organizer"), {"minimum": minimum, "maximum": maximum})
        self.assertEqual(response.status_code, 200)
        return response

    def test_fellow_can_save_multiple_windows_and_clear_them(self):
        member = self.add_member("asha")
        fellow = self.add_member("leo", windows=[[0, 540, 660]])
        self.client.force_login(member.user)
        data = {"timezone": "Asia/Kolkata", "windows": "Mon 18:00-20:00\nFri 23:00-01:00"}
        self.assertRedirects(self.client.post(self.url("availability"), data), self.url("availability"))
        row = Availability.objects.get(membership=member)
        self.assertEqual(row.timezone, "Asia/Kolkata")
        self.assertEqual(row.windows, [[0, 1080, 1200], [4, 1380, 60]])
        self.assertContains(self.client.get(self.url("availability")), "Fri 23:00-01:00")
        self.assertEqual(Availability.objects.get(membership=fellow).windows, [[0, 540, 660]])
        self.client.post(self.url("availability"), {"timezone": "Asia/Kolkata", "windows": ""})
        row.refresh_from_db()
        self.assertEqual(row.windows, [])

    def test_availability_rejects_invalid_data_without_partial_save(self):
        member = self.add_member("asha")
        self.client.force_login(member.user)
        response = self.client.post(self.url("availability"), {"timezone": "Mars/Olympus", "windows": "Mon 25:00-26:00"})
        self.assertContains(response, "Choose an IANA time zone")
        self.assertContains(response, "Line 1")
        self.assertFalse(Availability.objects.exists())

    def test_matching_across_clock_change_requires_the_same_full_slot_in_all_weeks(self):
        self.add_member("asha", zone="America/New_York", windows=[[0, 540, 690]])
        other = self.add_member("leo", windows=[[0, 780, 885]])
        preview = self.preview().context["preview"]
        # 13:00 UTC starts at 08:00 on the first week, and 14:00 UTC ends outside Leo's window.
        self.assertEqual(preview["groups"], [])
        self.assertTrue(all("minimum" in reason for _, reason in preview["unplaced"]))

        Availability.objects.filter(membership=other).update(windows=[[0, 780, 930]])
        preview = self.preview().context["preview"]
        self.assertEqual(preview["groups"][0]["start"], time(14, 0))
        self.assertEqual(preview["groups"][0]["members"], ["asha", "leo"])

    def test_preview_explains_missing_and_too_short_availability(self):
        self.add_member("missing")
        self.add_member("short", windows=[[0, 540, 570]])
        self.add_member("solo", windows=[[0, 540, 660]])
        self.add_member("withdrawn", is_active=False)
        preview = self.preview().context["preview"]
        self.assertFalse(preview["groups"])
        self.assertEqual(dict(preview["unplaced"]), {
            "missing": "No availability submitted.",
            "short": "No time in their availability fits the meeting every week.",
            "solo": "No shared time reaches the minimum group size.",
        })

    def test_preview_splits_a_common_slot_without_stranding_a_small_remainder(self):
        for index in range(6):
            self.add_member(f"fellow{index}", windows=[[0, 540, 630]])
        preview = build_plan(self.cohort, 3, 5)
        self.assertEqual([len(group["members"]) for group in preview["groups"]], [3, 3])
        self.assertEqual(preview["unplaced"], [])

    def test_group_size_maximizes_placements_at_a_single_shared_start(self):
        self.assertEqual(choose_size(7, 4, 6), 6)
        self.assertEqual(choose_size(8, 4, 5), 4)
        self.assertEqual(choose_size(19, 6, 8), 7)

    def test_confirmation_keeps_existing_assignments_and_prevents_a_duplicate(self):
        original = Group.objects.create(cohort=self.cohort, name="Junto 1")
        locked = self.add_member("locked", group=original)
        first = self.add_member("asha", windows=[[1, 540, 690]])
        second = self.add_member("leo", windows=[[1, 555, 660]])
        preview = self.preview().context["preview"]
        self.assertEqual(preview["locked_count"], 1)
        self.assertEqual(self.cohort.groups.count(), 1)

        self.assertRedirects(self.client.post(self.url("confirm"), {"token": preview["token"]}), self.url("organizer"))
        locked.refresh_from_db()
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(locked.group, original)
        self.assertEqual(first.group, second.group)
        self.assertEqual((first.group.name, first.group.weekday, first.group.start_time), ("Junto 2", 1, time(9, 15)))
        self.assertFalse(self.preview().context["preview"]["groups"])
        self.assertContains(self.client.post(self.url("confirm"), {"token": preview["token"]}), "Preview the groups again", status_code=409)
        self.assertEqual(self.cohort.groups.count(), 2)

    def test_confirmation_refuses_changed_availability(self):
        member = self.add_member("asha", windows=[[0, 540, 660]])
        self.add_member("leo", windows=[[0, 540, 660]])
        token = self.preview().context["preview"]["token"]
        Availability.objects.filter(membership=member).update(windows=[[0, 600, 660]])
        response = self.client.post(self.url("confirm"), {"token": token})
        self.assertContains(response, "The cohort or its availability changed", status_code=409)
        self.assertFalse(self.cohort.groups.exists())

    def test_matching_permissions_scope_organizer_and_fellow_to_their_cohort(self):
        member = self.add_member("asha")
        outsider = get_user_model().objects.create_user(username="another-organizer")
        other = Cohort.objects.create(name="Other", start_date=date(2026, 3, 2))
        other.organizers.add(outsider)
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(self.url("organizer")).status_code, 404)
        self.assertEqual(self.client.get(self.url("availability")).status_code, 404)
        self.assertEqual(self.client.post(self.url("confirm"), {"token": ""}).status_code, 404)
        self.client.force_login(member.user)
        self.assertEqual(self.client.get(self.url("organizer")).status_code, 404)
        self.assertEqual(self.client.get(self.url("availability")).status_code, 200)

    def test_matching_mutations_require_csrf_and_closed_cohorts_are_read_only(self):
        member = self.add_member("asha", windows=[[0, 540, 660]])
        self.add_member("leo", windows=[[0, 540, 660]])
        token = self.preview().context["preview"]["token"]
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.organizer)
        self.assertEqual(csrf_client.post(self.url("confirm"), {"token": token}).status_code, 403)

        self.cohort.status = Cohort.Status.COMPLETED
        self.cohort.save(update_fields=["status"])
        self.assertEqual(self.client.post(self.url("confirm"), {"token": token}).status_code, 409)
        self.client.force_login(member.user)
        response = self.client.post(self.url("availability"), {"timezone": "UTC", "windows": ""})
        self.assertContains(response, "Availability has closed")
        self.assertEqual(Availability.objects.get(membership=member).windows, [[0, 540, 660]])
