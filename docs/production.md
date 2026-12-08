# Run Junto in production

Run Django behind a TLS reverse proxy and use PostgreSQL for the workspace. Keep a staging deployment with its own database and secrets. The public site, handbook, and member workspace are served together by Django.

## Configure a deployment

Install Python 3.12, uv, and a PostgreSQL client compatible with the database server. Create a PostgreSQL database and a database role that owns its application schema and can run migrations. Configure these values in the service manager or secret store.

| Variable | Value |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `junto.production` |
| `DATABASE_URL` | PostgreSQL URL with an explicit database, user, and host. Network connections default to `sslmode=verify-full`. Include the server CA using libpq configuration or `sslrootcert` in the URL as needed. |
| `JUNTO_SECRET_KEY` | A unique secret of at least 50 characters. Generate once with `uv run --locked python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"` and save it securely. |
| `JUNTO_ALLOWED_HOSTS` | Comma-separated exact hostnames such as `junto.example.org`. |
| `JUNTO_TRUST_PROXY` | Set to `1` when the TLS proxy replaces `X-Forwarded-Proto` and only the proxy can reach Gunicorn. Defaults to `0`. |
| `JUNTO_CSRF_TRUSTED_ORIGINS` | Optional comma-separated HTTPS origins for an explicitly trusted cross-origin form. Leave empty for a same-origin site. |
| SMTP variables | When email is used, set `JUNTO_SMTP_HOST`, `JUNTO_SMTP_USER`, `JUNTO_SMTP_PASSWORD`, and `JUNTO_FROM_EMAIL` for an authenticated STARTTLS server on port 587. |

Run these steps from the checkout on each release. Rehearse migrations against a refreshed staging backup before the production release.

```sh
uv sync --locked
uv run --locked python manage.py check --deploy --fail-level ERROR
uv run --locked python manage.py migrate --noinput
uv run --locked python manage.py collectstatic --noinput
uv run --locked python manage.py migrate --check
uv run --locked gunicorn junto.wsgi:application --bind 127.0.0.1:8000 --workers 2 --no-control-socket --access-logfile -
```

WhiteNoise serves collected workspace assets. Keep the checkout's public landing page, handbook and handoff files available to Django along with the collected static directory. In the TLS proxy, forward the original `Host` and set `X-Forwarded-Proto` to `https` when proxying to Gunicorn. Restrict the upstream listener to the proxy. The deployment check may report that HSTS subdomains and preload are disabled. Enable those at the TLS edge only if every affected hostname is ready.

For the first installation, run `uv run --locked python manage.py createsuperuser` and use `/app/admin/` to provision the initial accounts. Use the superuser for initial provisioning and recoveries. Give regular organizers the cohort permissions they need.

## Check the service

Use `GET /health/live/` for process liveness and `GET /health/ready/` for load-balancer readiness. Readiness returns HTTP 503 when it cannot query the migrated database. The probe bodies contain status only. Monitor availability and 5xx responses through the proxy, and route repeated readiness failures to the person on call. Preserve application and access logs in the hosting platform. Configure rate limiting at the TLS edge for the sign-in endpoint.

```sh
curl --fail --silent https://junto.example.org/health/ready/
```

## Back up and rehearse recovery

Schedule backups on a trusted maintenance host and before migrations. Set `JUNTO_BACKUP_DIR` to a restricted directory outside the code checkout. Store the resulting archives in encrypted storage with access restricted to operators. Select a retention period appropriate to the fellowship's records and check that the job produces a fresh archive. Backups contain private participant data.

```sh
uv run --locked python manage.py junto_backup "${JUNTO_BACKUP_DIR:?Set a private backup directory}/junto-$(date -u +%Y%m%dT%H%M%SZ).dump"
```

To rehearse a restore, create an **empty, dedicated** PostgreSQL database with a name beginning with `junto_restore_`. Provide `JUNTO_RESTORE_DATABASE_URL` through the environment. Keep other clients and application jobs disconnected from that destination during recovery. Use an archive from a trusted backup location.

```sh
uv run --locked python manage.py junto_verify_backup /path/to/junto-backup.dump
```

The verifier restores in one transaction and reports migrated records and cohort counts. Compare those counts with a known point in time. Point a staging deployment at the restored database, run `manage.py migrate --check` under the intended release, and check sign-in and a group's records before considering a production cutover. Keep the previous database available for rollback.

## Run checks locally

```sh
uv run --locked python manage.py test --noinput
uv run --locked python -B -m unittest discover -s tests
```

Leave `DATABASE_URL` empty for SQLite. To run the same application suite against PostgreSQL, set `DATABASE_URL` to a **disposable development database** whose role can create a test database, then run it with the default development settings. The GitHub workflow also checks migration drift, the production settings, and recovery into an empty PostgreSQL service.
