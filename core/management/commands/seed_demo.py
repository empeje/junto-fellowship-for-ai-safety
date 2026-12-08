from datetime import time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Cohort, Group, Membership
from matching.models import Availability
from weekly.models import Commitment, Session
from weekly.services import generate_sessions


class Command(BaseCommand):
    help = "Create fictional Junto data in the dedicated demo SQLite database."

    @transaction.atomic
    def handle(self, *args, **options):
        expected_db = settings.BASE_DIR / "demo.sqlite3"
        if (
            settings.SETTINGS_MODULE != "junto.demo"
            or not settings.DEBUG
            or settings.DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3"
            or settings.DATABASES["default"]["NAME"] != expected_db
        ):
            raise CommandError("Run this command with --settings=junto.demo.")

        users = get_user_model().objects
        password = "Junto-demo-local-2026!"
        accounts = {}
        for name in ("organizer", "facilitator", "fellow", "peer", "avery", "blake", "casey", "devon"):
            account, created = users.get_or_create(
                username=f"demo.{name}",
                defaults={"first_name": name.title(), "email": f"{name}@example.invalid"},
            )
            if created:
                account.set_password(password)
                account.save(update_fields=["password"])
            accounts[name] = account

        today = timezone.localdate()
        first_monday = today + timedelta(days=(7 - today.weekday()) % 7)
        cohort, _ = Cohort.objects.get_or_create(
            name="Demo cohort",
            defaults={"start_date": first_monday, "status": Cohort.Status.ACTIVE},
        )
        coordinator = accounts["organizer"]
        coordinator.user_permissions.add(Permission.objects.get(content_type__app_label="core", codename="add_cohort"))
        cohort.organizers.add(coordinator)

        group, _ = Group.objects.get_or_create(
            cohort=cohort, name="Methods Junto",
            defaults={"timezone": "UTC", "weekday": 0, "start_time": time(14)},
        )
        group.facilitators.add(accounts["facilitator"])
        for name in ("facilitator", "fellow", "peer"):
            Membership.objects.get_or_create(cohort=cohort, user=accounts[name], defaults={"group": group})

        availability = {
            "avery": ("America/New_York", [[0, 9 * 60, 12 * 60]]),
            "blake": ("Europe/London", [[0, 13 * 60, 17 * 60]]),
            "casey": ("Asia/Kolkata", [[0, 18 * 60 + 30, 21 * 60]]),
        }
        for name in ("avery", "blake", "casey", "devon"):
            member, _ = Membership.objects.get_or_create(cohort=cohort, user=accounts[name])
            if name in availability:
                zone, windows = availability[name]
                Availability.objects.get_or_create(membership=member, defaults={"timezone": zone, "windows": windows})

        generate_sessions(group)
        first_session = Session.objects.get(group=group, week=1)
        Commitment.objects.get_or_create(
            session=first_session, user=accounts["fellow"],
            defaults={"next_step": "Try the draft checklist on one public model card."},
        )
        self.stdout.write("Demo accounts include demo.organizer, demo.facilitator, and demo.fellow.")
        self.stdout.write(f"Local demo password: {password}")
