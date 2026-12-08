from datetime import date, datetime, time, timezone

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Cohort, Group, Membership

from .models import Commitment, Session
from .services import generate_sessions


class WeeklySessionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.organizer = users.create_user(username="organizer")
        cls.facilitator = users.create_user(username="facilitator")
        cls.member = users.create_user(username="member")
        cls.another_member = users.create_user(username="another-member")
        cls.outside = users.create_user(username="outside")
        cls.cohort = Cohort.objects.create(
            name="Spring test cohort", start_date=date(2026, 3, 1), weeks=3, status=Cohort.Status.ACTIVE
        )
        cls.cohort.organizers.add(cls.organizer)
        cls.group = Group.objects.create(
            cohort=cls.cohort, name="Group one", weekday=0, start_time=time(15), timezone="UTC"
        )
        cls.group.facilitators.add(cls.facilitator)
        cls.other_group = Group.objects.create(cohort=cls.cohort, name="Group two", weekday=1, start_time=time(15))
        Membership.objects.create(cohort=cls.cohort, user=cls.member, group=cls.group)
        Membership.objects.create(cohort=cls.cohort, user=cls.another_member, group=cls.group)
        Membership.objects.create(cohort=cls.cohort, user=cls.outside, group=cls.other_group)

    def url(self, route, *parts):
        return reverse(f"weekly:{route}", args=(self.group.pk, *parts))

    def test_generation_rotates_roles_and_preserves_existing_sessions(self):
        self.assertEqual(generate_sessions(self.group), 3)
        first, second, third = self.group.weekly_sessions.all()
        self.assertEqual(first.starts_at, datetime(2026, 3, 2, 15, tzinfo=timezone.utc))
        self.assertEqual((first.facilitator, second.facilitator, third.facilitator), (
            self.facilitator, self.member, self.another_member,
        ))
        self.assertNotEqual(first.facilitator, first.presenter)
        self.assertNotEqual(second.facilitator, second.presenter)
        first.notes = "Bring a one-page summary."
        first.starts_at = datetime(2026, 3, 2, 17, tzinfo=timezone.utc)
        first.save()
        self.assertEqual(generate_sessions(self.group), 0)
        first.refresh_from_db()
        self.assertEqual(first.notes, "Bring a one-page summary.")
        self.assertEqual(first.starts_at.hour, 17)
        self.assertEqual(self.group.weekly_sessions.count(), 3)

    def test_spring_forward_exposes_skipped_time_to_reschedule(self):
        self.group.timezone = "America/New_York"
        self.group.weekday = 6
        self.group.start_time = time(2, 30)
        self.group.save()
        self.assertEqual(generate_sessions(self.group), 3)
        first, skipped, third = self.group.weekly_sessions.all()
        self.assertEqual(first.starts_at, datetime(2026, 3, 1, 7, 30, tzinfo=timezone.utc))
        self.assertIsNone(skipped.starts_at)
        self.assertEqual(skipped.status, Session.Status.NEEDS_RESCHEDULE)
        self.assertEqual(skipped.scheduled_day, date(2026, 3, 8))
        self.assertEqual(third.starts_at, datetime(2026, 3, 15, 6, 30, tzinfo=timezone.utc))
        self.client.force_login(self.facilitator)
        self.assertContains(self.client.get(self.url("group_sessions")), "Needs rescheduling")

    def test_fall_back_uses_first_occurrence_of_repeated_start(self):
        self.cohort.start_date = date(2026, 11, 1)
        self.cohort.save()
        self.group.timezone = "America/New_York"
        self.group.weekday = 6
        self.group.start_time = time(1, 30)
        self.group.save()
        generate_sessions(self.group)
        self.assertEqual(
            self.group.weekly_sessions.get(week=1).starts_at,
            datetime(2026, 11, 1, 5, 30, tzinfo=timezone.utc),
        )

    def test_group_without_recurring_time_reports_missing_setting(self):
        self.group.weekday = self.group.start_time = None
        self.group.save()
        self.assertRaisesRegex(ValidationError, "Set a weekday and start time", generate_sessions, self.group)
        self.assertFalse(self.group.weekly_sessions.exists())

    def test_session_generation_requires_facilitator_and_csrf(self):
        url = self.url("generate")
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.outside)
        self.assertEqual(self.client.post(url).status_code, 404)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.facilitator)
        self.assertEqual(csrf_client.post(url).status_code, 403)
        self.client.force_login(self.facilitator)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), self.url("group_sessions"))
        self.assertEqual(self.group.weekly_sessions.count(), 3)

    def test_weekly_records_are_visible_only_to_their_group(self):
        generate_sessions(self.group)
        session = self.group.weekly_sessions.get(week=1)
        Commitment.objects.create(session=session, user=self.member, next_step="Review the restricted draft.")
        self.client.force_login(self.outside)
        self.assertEqual(self.client.get(self.url("group_sessions")).status_code, 404)
        self.assertEqual(self.client.get(self.url("session_detail", 1)).status_code, 404)
        self.assertEqual(self.client.post(self.url("save_commitment", 1), {"next_step": "tamper"}).status_code, 404)
        self.client.force_login(self.another_member)
        self.assertContains(self.client.get(self.url("session_detail", 1)), "Review the restricted draft.")

    def test_facilitator_can_reschedule_and_replace_roles(self):
        generate_sessions(self.group)
        self.client.force_login(self.facilitator)
        url = self.url("edit_session", 1)
        self.assertContains(self.client.get(url), 'value="2026-03-02T15:00"')
        data = {
            "status": Session.Status.SCHEDULED, "local_start": "2026-03-03T16:00",
            "facilitator": self.facilitator.pk, "presenter": self.another_member.pk,
            "notes": "Use the revised presentation.",
        }
        self.assertRedirects(self.client.post(url, data), self.url("session_detail", 1))
        session = self.group.weekly_sessions.get(week=1)
        self.assertEqual(session.starts_at, datetime(2026, 3, 3, 16, tzinfo=timezone.utc))
        self.assertEqual(session.presenter, self.another_member)
        self.assertEqual(generate_sessions(self.group), 0)
        self.assertContains(self.client.get(self.url("session_detail", 1)), "Use the revised presentation.")

    def test_rescheduling_rejects_an_external_presenter_and_conflicting_roles(self):
        generate_sessions(self.group)
        self.client.force_login(self.facilitator)
        url = self.url("edit_session", 1)
        initial = {"status": Session.Status.SCHEDULED, "local_start": "2026-03-02T15:00", "facilitator": self.facilitator.pk}
        response = self.client.post(url, {**initial, "presenter": self.outside.pk})
        self.assertContains(response, "Select a valid choice.")
        response = self.client.post(url, {**initial, "presenter": self.facilitator.pk})
        self.assertContains(response, "Choose a presenter other than the facilitator.")
        self.assertEqual(self.group.weekly_sessions.get(week=1).presenter, self.member)
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(url, initial).status_code, 403)

    def test_member_can_record_their_own_commitment_and_check_in(self):
        generate_sessions(self.group)
        first = self.group.weekly_sessions.get(week=1)
        other = Commitment.objects.create(session=first, user=self.another_member, next_step="Review another draft.")
        self.client.force_login(self.member)
        self.assertRedirects(self.client.post(self.url("save_commitment", 1), {
            "next_step": "Send the outline to a reviewer.", "user": self.another_member.pk,
        }), self.url("session_detail", 1))
        self.assertContains(self.client.get(self.url("session_detail", 2)), "Send the outline to a reviewer.")
        self.assertContains(self.client.post(self.url("save_check_in", 2), {
            "status": Commitment.Status.PARTLY_DONE,
        }), "Briefly describe what happened.", status_code=422)
        self.assertRedirects(self.client.post(self.url("save_check_in", 2), {
            "status": Commitment.Status.PARTLY_DONE, "result_note": "The outline is ready for review.",
            "user": self.another_member.pk,
        }), self.url("session_detail", 2))
        own = first.commitments.get(user=self.member)
        self.assertEqual(own.status, Commitment.Status.PARTLY_DONE)
        self.assertEqual(own.result_note, "The outline is ready for review.")
        other.refresh_from_db()
        self.assertEqual(other.status, Commitment.Status.PENDING)

    def test_cancelled_session_rejects_commitments(self):
        generate_sessions(self.group)
        self.group.weekly_sessions.filter(week=1).update(status=Session.Status.CANCELLED)
        self.client.force_login(self.member)
        response = self.client.post(self.url("save_commitment", 1), {"next_step": "Draft an evaluation plan."})
        self.assertEqual(response.status_code, 403)
