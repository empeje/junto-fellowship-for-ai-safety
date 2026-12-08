from pathlib import Path
import os
import runpy
from tempfile import TemporaryDirectory
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import CommandError
from django.db import OperationalError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from junto.database import postgres_database

from .database_backup import backup_database, postgres_environment, restore_and_verify


VALID_PRODUCTION = {
    "JUNTO_SECRET_KEY": "test-only-0aBcD12345zYxW9876vutSrqP-onmLKjI-connection-settings",
    "JUNTO_ALLOWED_HOSTS": "junto.example.org, [::1]",
    "DATABASE_URL": "postgresql://junto:example%40value@postgres.example.org/junto",
}


class ProductionConfigurationTests(SimpleTestCase):
    def test_production_configuration_requires_secret_and_exact_hosts(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesMessage(ImproperlyConfigured, "Set JUNTO_SECRET_KEY"):
                runpy.run_module("junto.production")

        with mock.patch.dict(os.environ, VALID_PRODUCTION | {"JUNTO_ALLOWED_HOSTS": "*"}, clear=True):
            with self.assertRaisesMessage(ImproperlyConfigured, "must list exact hostnames"):
                runpy.run_module("junto.production")

    def test_https_database_and_proxy_defaults(self):
        with mock.patch.dict(os.environ, VALID_PRODUCTION, clear=True):
            config = runpy.run_module("junto.production")
        self.assertFalse(config["DEBUG"])
        self.assertTrue(config["SECURE_SSL_REDIRECT"])
        self.assertTrue(config["SESSION_COOKIE_SECURE"])
        self.assertNotIn("SECURE_PROXY_SSL_HEADER", config)
        self.assertEqual(config["DATABASES"]["default"]["PASSWORD"], "example@value")
        self.assertEqual(config["DATABASES"]["default"]["OPTIONS"]["sslmode"], "verify-full")

        with mock.patch.dict(os.environ, VALID_PRODUCTION | {"JUNTO_TRUST_PROXY": "1"}, clear=True):
            config = runpy.run_module("junto.production")
        self.assertEqual(config["SECURE_PROXY_SSL_HEADER"], ("HTTP_X_FORWARDED_PROTO", "https"))

    def test_postgres_socket_keeps_the_socket_path(self):
        database = postgres_database("postgresql://tester@/junto?host=%2Ftmp%2Fpostgres", verify_tls=True)
        self.assertEqual(database["HOST"], "/tmp/postgres")
        self.assertEqual(database["NAME"], "junto")
        self.assertNotIn("sslmode", database["OPTIONS"])


class HealthCheckTests(TestCase):
    def test_live_and_ready(self):
        for view, expected in (("ops:liveness", "ok"), ("ops:readiness", "ready")):
            with self.subTest(view=view):
                response = self.client.get(reverse(view))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"status": expected})
                self.assertIn("no-store", response["Cache-Control"])
                self.assertEqual(self.client.post(reverse(view)).status_code, 405)

    def test_readiness_failure_is_generic_and_liveness_still_responds(self):
        with mock.patch("ops.views.connection.cursor", side_effect=OperationalError("private details")):
            with self.assertLogs("ops.views", level="WARNING") as logs:
                response = self.client.get(reverse("ops:readiness"))
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"status": "unavailable"})
            self.assertNotIn("private details", str(logs.output))
            self.assertEqual(self.client.get(reverse("ops:liveness")).status_code, 200)


class BackupSafetyTests(SimpleTestCase):
    def test_libpq_environment_uses_explicit_connection(self):
        with mock.patch.dict(os.environ, {"PGHOST": "unrelated", "PGSERVICE": "unrelated"}):
            environment = postgres_environment({"host": "/tmp/junto", "dbname": "junto", "sslmode": "verify-full"})
        self.assertEqual(environment["PGHOST"], "/tmp/junto")
        self.assertEqual(environment["PGDATABASE"], "junto")
        self.assertEqual(environment["PGSSLMODE"], "verify-full")
        self.assertNotIn("PGSERVICE", environment)

    def test_backup_publishes_without_replacing_existing_archive(self):
        def write_archive(command, parameters, stdout):
            stdout.write(b"archive")

        with TemporaryDirectory() as folder:
            path = Path(folder) / "backup.dump"
            with mock.patch("ops.database_backup.postgres_tool", side_effect=write_archive):
                backup_database({}, path)
                self.assertEqual(path.read_bytes(), b"archive")
                path.write_bytes(b"existing archive")
                with self.assertRaisesMessage(CommandError, "Choose a new backup path"):
                    backup_database({}, path)
            self.assertEqual(path.read_bytes(), b"existing archive")
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_restore_refuses_active_or_unscoped_target(self):
        source = {"dbname": "junto_restore_current"}
        with mock.patch("ops.database_backup.psycopg.connect") as connect:
            for name in ("junto_production", "junto_restore_current"):
                with self.subTest(name=name):
                    with self.assertRaisesMessage(CommandError, "Use a dedicated empty database"):
                        restore_and_verify(source, {"dbname": name}, Path("backup.dump"))
            connect.assert_not_called()
