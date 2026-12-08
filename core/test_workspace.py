from datetime import date, time

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Cohort, Group, Membership
from library.models import Project
from weekly.models import Commitment, Session


class WorkspaceFlowTests(TestCase):
    password = "fellowship-fixture-password"

    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.organizer = users.create_user("organizer", password=cls.password)
        cls.avery = users.create_user("avery", password=cls.password)
        cls.blake = users.create_user("blake", password=cls.password)
        cls.casey = users.create_user("casey", password=cls.password)
        cls.cohort = Cohort.objects.create(name="Winter", start_date=date(2027, 3, 1), weeks=4)
        cls.cohort.organizers.add(cls.organizer)
        cls.other_group = Group.objects.create(
            cohort=cls.cohort, name="Peer review", timezone="UTC", weekday=2, start_time=time(14),
        )
        Membership.objects.create(cohort=cls.cohort, user=cls.casey, group=cls.other_group)

    def sign_in(self, user):
        self.client.logout()
        login = reverse("login")
        self.client.get(login)
        response = self.post(login, {"username": user.username, "password": self.password})
        self.assertRedirects(response, reverse("core:dashboard"))

    def post(self, url, data=None, **kwargs):
        token = self.client.cookies["csrftoken"].value
        return self.client.post(url, data or {}, headers={"X-CSRFToken": token}, **kwargs)

    def assert_private(self, response):
        policy = {value.strip() for value in response.headers["Cache-Control"].split(",")}
        self.assertTrue({"no-store", "private"}.issubset(policy), policy)

    def test_enroll_match_schedule_and_record_a_private_commitment(self):
        self.client = Client(enforce_csrf_checks=True)
        dashboard = reverse("core:dashboard")
        cohort_url = reverse("core:cohort_detail", args=[self.cohort.pk])
        organizer_url = reverse("matching:organizer", args=[self.cohort.pk])
        availability_url = reverse("matching:availability", args=[self.cohort.pk])
        self.assertContains(self.client.get(reverse("home")), "Member workspace")
        self.assertNotIn("no-store", self.client.get(reverse("handbook")).headers.get("Cache-Control", ""))
        self.assert_private(self.client.get(reverse("login")))
        self.assertRedirects(self.client.get(dashboard), f"{reverse('login')}?next={dashboard}")

        self.sign_in(self.organizer)
        self.assert_private(self.client.get(dashboard))
        self.assert_private(self.client.get(organizer_url))
        self.assertContains(self.client.get(cohort_url), organizer_url)
        for candidate in (self.avery, self.blake):
            response = self.post(reverse("core:membership_add", args=[self.cohort.pk]), {
                "username": candidate.username, "is_active": "on",
            })
            self.assertRedirects(response, cohort_url)

        for candidate in (self.avery, self.blake):
            self.sign_in(candidate)
            self.assertContains(self.client.get(cohort_url), availability_url)
            self.assertNotContains(self.client.get(cohort_url), f'href="{organizer_url}"')
            self.assertEqual(self.client.get(organizer_url).status_code, 404)
            self.assertRedirects(self.post(availability_url, {
                "timezone": "America/New_York", "windows": "Mon 10:00-13:00",
            }), availability_url)

        self.sign_in(self.organizer)
        preview = self.post(organizer_url, {"minimum": "2", "maximum": "3"})
        self.assertEqual(len(preview.context["preview"]["groups"]), 1)
        confirm_url = reverse("matching:confirm", args=[self.cohort.pk])
        self.assertRedirects(self.post(confirm_url, {"token": preview.context["preview"]["token"]}), organizer_url)
        group = self.cohort.groups.get(name="Junto 1")
        self.assertRedirects(self.post(reverse("core:facilitator_add", args=[group.pk]), {
            "username": self.avery.username,
        }), reverse("core:group_detail", args=[group.pk]))
        self.assertEqual(group.memberships.count(), 2)

        self.sign_in(self.avery)
        schedule_url = reverse("weekly:group_sessions", args=[group.pk])
        self.assertContains(self.client.get(reverse("core:group_detail", args=[group.pk])), schedule_url)
        for _ in range(2):
            self.assertRedirects(self.post(reverse("weekly:generate", args=[group.pk])), schedule_url)
        self.assertEqual(Session.objects.filter(group=group).count(), self.cohort.weeks)

        self.sign_in(self.blake)
        week_one_url = reverse("weekly:session_detail", args=[group.pk, 1])
        commitment = "Review the checklist against the redacted model card."
        self.assertRedirects(self.post(reverse("weekly:save_commitment", args=[group.pk, 1]), {
            "next_step": commitment,
        }), week_one_url)
        self.assertContains(self.client.get(week_one_url), commitment)
        self.assert_private(self.client.get(week_one_url))
        self.assertContains(self.client.get(reverse("weekly:session_detail", args=[group.pk, 2])), commitment)
        self.assertEqual(Commitment.objects.get(session__group=group, user=self.blake).next_step, commitment)

        self.sign_in(self.casey)
        self.assertNotContains(self.client.get(dashboard), "Junto 1")
        self.assertEqual(self.client.get(week_one_url).status_code, 404)
        self.assertEqual(self.post(reverse("weekly:save_commitment", args=[group.pk, 1]), {
            "next_step": "Cross-group write",
        }).status_code, 404)
        self.assertFalse(Commitment.objects.filter(session__group=group, user=self.casey).exists())

    def test_demo_seed_refuses_to_run_with_ordinary_settings(self):
        with self.assertRaisesMessage(CommandError, "--settings=junto.demo"):
            call_command("seed_demo")

    def test_handoff_moves_from_private_draft_to_cross_cohort_reuse_and_back(self):
        self.client = Client(enforce_csrf_checks=True)
        prior_cohort = Cohort.objects.create(name="Prior", start_date=date(2026, 9, 7))
        Membership.objects.create(cohort=prior_cohort, user=self.blake)
        library_url = reverse("library:index")
        self.sign_in(self.blake)
        self.assertContains(self.client.get(reverse("core:dashboard")), f'href="{library_url}"')

        title = "Model card evaluation checklist"
        self.post(reverse("library:create"), {
            "cohort": prior_cohort.pk,
            "title": title,
            "audience": "Evaluation readers",
            "outcome": "Checklist scripted from public disclosures.",
            "artifact": "checklist.md",
            "instructions": "Apply the questions to one model card.",
            "reuse_terms": "CC BY 4.0",
        })
        project = Project.objects.get(title=title, author=self.blake)
        detail_url = reverse("library:detail", args=[project.pk])
        self.assert_private(self.client.get(detail_url))

        self.sign_in(self.casey)
        self.assertEqual(self.client.get(detail_url).status_code, 404)
        self.assertNotContains(self.client.get(library_url), title)

        self.sign_in(self.blake)
        share = reverse("library:share", args=[project.pk])
        self.assertRedirects(self.post(share, {"has_permission": "on"}), detail_url)

        self.sign_in(self.casey)
        self.assertContains(self.client.get(library_url, {"q": "evaluation checklist"}), title)
        download = self.client.get(reverse("library:download", args=[project.pk]))
        self.assertContains(download, f"# {title}")
        self.assert_private(download)
        result = "Two checklist questions helped us identify missing model card details."
        self.assertRedirects(self.post(reverse("library:reuse", args=[project.pk]), {"note": result}), detail_url)

        self.sign_in(self.blake)
        self.assertContains(self.client.get(detail_url), result)
        self.assertRedirects(self.post(reverse("library:withdraw", args=[project.pk])), detail_url)

        self.sign_in(self.casey)
        self.assertEqual(self.client.get(detail_url).status_code, 404)
        self.assertEqual(self.client.get(reverse("library:download", args=[project.pk])).status_code, 404)
