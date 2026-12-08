# Junto Fellowship for AI Safety

Junto is a three-month fellowship for people working on AI safety. The site includes the public handbook and a private member workspace for running cohorts.

## Try the member workspace

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). Run from the repository root:

```bash
uv sync --locked
uv run --locked python manage.py migrate --settings=junto.demo
uv run --locked python manage.py seed_demo --settings=junto.demo
uv run --locked python manage.py runserver --settings=junto.demo
```

Open [the local workspace](http://127.0.0.1:8000/app/) with a demo account and the password printed by the seed command. The demo uses its own SQLite database and fictional accounts.

- **Organizer** `demo.organizer` can open **Demo cohort → Match groups**, preview a group from submitted availability, and see why an unplaced participant needs a follow-up.
- **Facilitator** `demo.facilitator` can open **Methods Junto → Weekly sessions**, then review the agenda and role assignments or generate any missing sessions.
- **Fellow** `demo.fellow` can update availability, enter a commitment, or visit **Project library** to read the previous cohort’s handoff and leave a reuse note. Create a new handoff to try drafting privately and opting in to sharing.

For a fresh development workspace, use `manage.py migrate`, `manage.py createsuperuser`, and `manage.py runserver` with the default settings. Use Django admin at `/app/admin/` to create real accounts and grant organizers the **Can add cohort** permission.

The public site also works on its own. Open `index.html` or run `python3 -m http.server 8000` for the landing page, handbook, and browser-local handoff tool.

## Check recurring meeting availability

The Python tool finds weekly meeting times that work for everyone in a CSV. It uses Python 3.9+ and IANA time zone data, which `zoneinfo` can read from the system or the `tzdata` package.

```bash
python3 tools/check_availability.py examples/availability.csv --start 2027-03-01
python3 -m unittest discover -s tests
```

The example uses fictional participants. It finds Monday at 14:00 UTC for a 90-minute meeting across 12 weeks. `--start` gives the first day to search. Use `--timezone` to keep the meeting at the same local time in a different reference zone, `--weeks` to change the number of occurrences, `--duration 60` for a shorter meeting, or `--step 15` to check starts every 15 minutes.

Each CSV row gives one recurring window in that participant's local time. Use a consistent name and time zone across their rows, weekdays `Mon` through `Sun`, and 24-hour `HH:MM` times. An end time earlier than the start continues into the next day. `24:00` is accepted as the end of a day.

The checker measures meeting length in elapsed minutes and checks availability throughout each occurrence. If the reference clock skips a start time, that slot is excluded. If it repeats a start time, the checker uses the first occurrence. A participant's availability includes both occurrences of a repeated local minute.

## Test and deploy

```bash
uv run --locked python manage.py test
uv run --locked python -m unittest discover -s tests
```

GitHub Pages can serve the public pages from the repository root. Follow the [production runbook](docs/production.md) to host the full workspace with Django and PostgreSQL.
