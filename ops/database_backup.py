import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

import psycopg
from django.core.management.base import CommandError


def postgres_environment(parameters):
    environment = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
    for key, value in parameters.items():
        variable = "PGDATABASE" if key == "dbname" else f"PG{key.upper()}"
        environment[variable] = str(value)
    return environment


def postgres_tool(command, parameters, **kwargs):
    executable = command[0]
    try:
        subprocess.run(
            command,
            env=postgres_environment(parameters),
            stderr=subprocess.PIPE,
            check=True,
            **kwargs,
        )
    except FileNotFoundError:
        raise CommandError(f"Install the PostgreSQL client tool {executable}.") from None
    except subprocess.CalledProcessError as error:
        raise CommandError(
            f"{executable} failed (exit {error.returncode}). Check the database connection, "
            "client version, and PostgreSQL server logs."
        ) from None


def backup_database(parameters, path: Path):
    try:
        with NamedTemporaryFile(prefix=".junto-backup-", dir=path.parent) as temporary:
            postgres_tool(["pg_dump", "--format=custom", "--no-password"], parameters, stdout=temporary)
            temporary.flush()
            os.fsync(temporary.fileno())
            if os.fstat(temporary.fileno()).st_size < 1:
                raise CommandError("pg_dump returned an empty archive.")
            # Publishing through a hard link prevents replacing an existing archive.
            os.link(temporary.name, path)
    except FileExistsError:
        raise CommandError("Choose a new backup path. The existing archive is still present.") from None
    except OSError as error:
        raise CommandError(f"Could not write the backup archive: {error.strerror}.") from None


def confirm_restore_target(connection):
    locked = connection.execute("SELECT pg_try_advisory_lock(733900632)").fetchone()[0]
    if not locked:
        raise CommandError("Another Junto restore is already using this database.")

    existing_objects = connection.execute("""
        SELECT EXISTS (
            SELECT 1 FROM pg_catalog.pg_namespace
            WHERE nspname NOT IN ('public', 'information_schema')
            AND nspname !~ '^pg_'
            UNION ALL
            SELECT 1 FROM pg_catalog.pg_class
            WHERE relnamespace = 'public'::regnamespace
            UNION ALL
            SELECT 1 FROM pg_catalog.pg_proc
            WHERE pronamespace = 'public'::regnamespace
            UNION ALL
            SELECT 1 FROM pg_catalog.pg_type
            WHERE typnamespace = 'public'::regnamespace
        )
    """).fetchone()[0]
    if existing_objects:
        raise CommandError("The restore database already contains objects. Create an empty database.")


def restore_and_verify(source, target, path: Path):
    target_name = target["dbname"]
    if not target_name.startswith("junto_restore_") or target_name == source["dbname"]:
        raise CommandError("Use a dedicated empty database with a distinct name beginning with junto_restore_.")
    if not path.is_file():
        raise CommandError("The backup archive must be a readable file.")

    try:
        with psycopg.connect(autocommit=True, **target) as connection:
            confirm_restore_target(connection)
            postgres_tool(
                [
                    "pg_restore", "--no-password", "--single-transaction", "--exit-on-error",
                    "--no-owner", "--no-privileges", "--dbname", target_name, str(path.resolve()),
                ],
                target,
                stdout=subprocess.DEVNULL,
            )
            migrations, cohorts, members = connection.execute("""
                SELECT
                    (SELECT count(*) FROM django_migrations),
                    (SELECT count(*) FROM core_cohort),
                    (SELECT count(*) FROM core_membership)
            """).fetchone()
    except psycopg.Error:
        raise CommandError(
            "Could not validate the restore database. Check permissions, connectivity, and Junto tables."
        ) from None
    if not migrations:
        raise CommandError("The archive does not contain applied Junto migrations.")
    return migrations, cohorts, members
