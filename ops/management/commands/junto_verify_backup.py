import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError

from junto.database import parse_postgres_url
from ops.database_backup import restore_and_verify


class Command(BaseCommand):
    help = "Restore a backup into a dedicated, empty PostgreSQL database and verify Junto records."

    def add_arguments(self, parser):
        parser.add_argument("archive", type=Path)

    def handle(self, *args, **options):
        try:
            source = parse_postgres_url(os.environ.get("DATABASE_URL", ""), "DATABASE_URL", verify_tls=True)
            target = parse_postgres_url(
                os.environ.get("JUNTO_RESTORE_DATABASE_URL", ""), "JUNTO_RESTORE_DATABASE_URL", verify_tls=True,
            )
        except ImproperlyConfigured as error:
            raise CommandError(str(error)) from None
        migrations, cohorts, members = restore_and_verify(source, target, options["archive"].expanduser())
        self.stdout.write(self.style.SUCCESS(
            f"Restore verified with {migrations} migrations, {cohorts} cohorts, and {members} memberships."
        ))
