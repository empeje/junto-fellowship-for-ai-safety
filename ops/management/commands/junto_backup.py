import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError

from junto.database import parse_postgres_url
from ops.database_backup import backup_database


class Command(BaseCommand):
    help = "Write a custom-format PostgreSQL archive to a new local file."

    def add_arguments(self, parser):
        parser.add_argument("archive", type=Path)

    def handle(self, *args, **options):
        try:
            parameters = parse_postgres_url(os.environ.get("DATABASE_URL", ""), "DATABASE_URL", verify_tls=True)
        except ImproperlyConfigured as error:
            raise CommandError(str(error)) from None
        destination = options["archive"].expanduser()
        backup_database(parameters, destination)
        self.stdout.write(self.style.SUCCESS(f"Backup written to {destination}."))
