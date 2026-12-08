from datetime import date

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Cohort, Membership

from .models import Project, ReuseNote


class LibraryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.first_cohort = Cohort.objects.create(name="First Junto", start_date=date(2026, 4, 6))
        cls.second_cohort = Cohort.objects.create(name="Later Junto", start_date=date(2026, 8, 3))
        users = get_user_model().objects
        cls.author = users.create_user(username="fellow-writer", email="author@example.test")
        cls.reader = users.create_user(username="fellow-reader", email="reader@example.test")
        cls.organizer = users.create_user(username="organizer")
        cls.outsider = users.create_user(username="visitor")
        cls.first_cohort.organizers.add(cls.organizer)
        Membership.objects.create(cohort=cls.first_cohort, user=cls.author)
        Membership.objects.create(cohort=cls.second_cohort, user=cls.reader)
        cls.handoff = {
            "title": "Review checklist",
            "audience": "Release reviewers",
            "outcome": "A checklist for documenting limitations.",
            "artifact": "https://example.org/checklist.md",
            "instructions": "Try it on a model card.",
            "reuse_terms": "CC BY 4.0",
        }
        cls.project = Project.objects.create(cohort=cls.first_cohort, author=cls.author, **cls.handoff)

    def project_url(self, action="detail", *, project=None):
        return reverse(f"library:{action}", args=[(project or self.project).pk])

    def share_project(self):
        self.project.shared_at = timezone.now()
        self.project.save(update_fields=["shared_at"])

    def test_requires_junto_workspace_access(self):
        url = reverse("library:index")
        self.assertRedirects(self.client.get(url), reverse("login") + f"?next={url}")
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.organizer)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(reverse("library:create")).status_code, 403)

    def test_create_is_private_and_rejects_out_of_scope_cohort(self):
        self.client.force_login(self.author)
        create = reverse("library:create")
        response = self.client.post(create, {"title": "Cross-cohort draft", "cohort": self.second_cohort.pk})
        self.assertFormError(response.context["form"], "cohort", "Select a valid choice. That choice is not one of the available choices.")
        self.assertFalse(Project.objects.filter(title="Cross-cohort draft").exists())
        response = self.client.post(create, {"title": "New private draft", "cohort": self.first_cohort.pk, "shared_at": "2026-04-06"})
        new_project = Project.objects.get(title="New private draft")
        self.assertRedirects(response, self.project_url(project=new_project))
        self.assertIsNone(new_project.shared_at)
        self.assertEqual(new_project.author, self.author)

    def test_private_handoff_requires_author_even_for_organizer(self):
        for user in (self.reader, self.organizer):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.project_url()).status_code, 404)
            self.assertEqual(self.client.get(self.project_url("download")).status_code, 404)
            self.assertEqual(self.client.get(self.project_url("edit")).status_code, 404)
            self.assertNotContains(self.client.get(reverse("library:index") + "?q=checklist"), self.project.title)
        self.client.force_login(self.author)
        self.assertContains(self.client.get(reverse("library:index") + "?mine=1"), self.project.title)
        self.assertNotContains(self.client.get(reverse("library:index")), self.project.title)

    def test_publication_needs_consent_and_complete_handoff(self):
        self.client.force_login(self.author)
        share = self.project_url("share")
        self.assertEqual(self.client.get(share).status_code, 405)
        self.assertContains(self.client.post(share), "This field is required.")
        self.project.refresh_from_db()
        self.assertIsNone(self.project.shared_at)
        self.project.instructions = ""
        self.project.save(update_fields=["instructions"])
        self.assertContains(self.client.post(share, {"has_permission": "on"}, follow=True), "Complete the handoff details")
        self.project.refresh_from_db()
        self.assertIsNone(self.project.shared_at)

    def test_share_across_cohorts_then_withdraw(self):
        self.client.force_login(self.author)
        self.assertRedirects(self.client.post(self.project_url("share"), {"has_permission": "on"}), self.project_url())
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(reverse("library:index") + "?q=limitations"), self.project.title)
        self.assertNotContains(self.client.get(reverse("library:index") + "?q=nonexistent"), self.project.title)
        self.assertContains(self.client.get(self.project_url()), "https://example.org/checklist.md")
        self.assertNotContains(self.client.get(self.project_url()), self.author.email)
        self.assertEqual(self.client.post(self.project_url("withdraw")).status_code, 404)
        self.client.force_login(self.author)
        self.assertRedirects(self.client.post(self.project_url("withdraw")), self.project_url())
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.project_url()).status_code, 404)
        self.assertEqual(self.client.get(self.project_url("download")).status_code, 404)

    def test_shared_project_cannot_be_edited_to_an_incomplete_handoff(self):
        self.share_project()
        self.client.force_login(self.author)
        response = self.client.post(self.project_url("edit"), {**self.handoff, "audience": ""})
        self.assertFormError(response.context["form"], "audience", "Fill this in to keep the handoff shared.")
        self.project.refresh_from_db()
        self.assertEqual(self.project.audience, self.handoff["audience"])

    def test_reuse_reports_are_private_unique_and_removable(self):
        self.share_project()
        self.client.force_login(self.reader)
        reuse = self.project_url("reuse")
        self.assertRedirects(self.client.post(reuse, {"note": "Tried it once."}), self.project_url())
        self.assertRedirects(self.client.post(reuse, {"note": "Tried it twice."}), self.project_url())
        self.assertEqual(self.project.reuse_notes.count(), 1)
        self.client.force_login(self.organizer)
        response = self.client.get(self.project_url())
        self.assertContains(response, "1 workspace member reported using this project")
        self.assertNotContains(response, "Tried it twice.")
        self.assertEqual(self.client.post(self.project_url("remove_reuse")).status_code, 404)
        self.client.force_login(self.author)
        self.assertContains(self.client.get(self.project_url()), "Tried it twice.")
        self.assertEqual(self.client.post(reuse, {"note": "My own project"}).status_code, 404)
        self.client.force_login(self.reader)
        self.assertRedirects(self.client.post(self.project_url("remove_reuse")), self.project_url())
        self.assertFalse(ReuseNote.objects.filter(project=self.project).exists())

    def test_draft_cannot_receive_reuse_notes(self):
        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(self.project_url("reuse"), {"note": "Private attempt"}).status_code, 404)
        self.assertFalse(self.project.reuse_notes.exists())

    def test_artifact_validation_and_download(self):
        self.client.force_login(self.author)
        self.assertContains(self.client.get(self.project_url("download")), "<https://example.org/checklist.md>")
        edit = self.project_url("edit")
        for value in ("javascript:alert(1)", "//example.org/checklist", "https://user:secret@example.org/private"):
            response = self.client.post(edit, {**self.handoff, "artifact": value})
            self.assertIn("artifact", response.context["form"].errors)
        self.assertRedirects(self.client.post(edit, {**self.handoff, "artifact": "docs/checklist.md"}), self.project_url())
        self.assertContains(self.client.get(self.project_url()), "docs/checklist.md")
        self.assertNotContains(self.client.get(self.project_url()), 'href="docs/checklist.md"')
        self.project.outcome = '<em>text</em> [example](https://example.org)'
        self.project.save(update_fields=["outcome"])
        response = self.client.get(self.project_url("download"))
        self.assertEqual(response.headers["Content-Disposition"], 'attachment; filename="review-checklist.md"')
        self.assertEqual(response.headers["Content-Type"], "text/markdown; charset=utf-8")
        self.assertContains(response, "## How to try it")
        self.assertContains(response, "&lt;em&gt;text&lt;/em&gt;")
        self.assertContains(response, r"\[example\]")

    def test_posting_sharing_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        self.assertEqual(client.post(self.project_url("share"), {"has_permission": "on"}).status_code, 403)
