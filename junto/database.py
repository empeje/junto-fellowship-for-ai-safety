from django.core.exceptions import ImproperlyConfigured
from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict


CONNECTION_FIELDS = {
    "dbname": "NAME",
    "user": "USER",
    "password": "PASSWORD",
    "host": "HOST",
    "port": "PORT",
}


def parse_postgres_url(value, variable, *, verify_tls=False):
    if not value.startswith(("postgresql://", "postgres://")):
        raise ImproperlyConfigured(f"{variable} must be a PostgreSQL URL.")
    try:
        parameters = conninfo_to_dict(value)
    except ProgrammingError:
        raise ImproperlyConfigured(f"{variable} is not a valid PostgreSQL URL.") from None
    if not all(parameters.get(key) for key in ("dbname", "user", "host")):
        raise ImproperlyConfigured(f"{variable} needs an explicit database, user, and host.")
    if {"service", "hostaddr"}.intersection(parameters):
        raise ImproperlyConfigured(f"{variable} must connect directly to its named host.")
    if verify_tls and not parameters["host"].startswith("/"):
        parameters.setdefault("sslmode", "verify-full")
    return parameters


def postgres_database(value, *, verify_tls=False):
    parameters = parse_postgres_url(value, "DATABASE_URL", verify_tls=verify_tls)
    database = {"ENGINE": "django.db.backends.postgresql"}
    database.update({field: parameters.pop(key, "") for key, field in CONNECTION_FIELDS.items()})
    database["OPTIONS"] = parameters
    return database
