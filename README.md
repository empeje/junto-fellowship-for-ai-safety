# Junto Fellowship for AI Safety

Static landing page for a three-month fellowship. Placeholder content; the interest form is not connected yet.

## Run locally

Open `index.html` in a browser, or serve the folder:

```bash
python3 -m http.server 8000
```

## Check recurring meeting availability

The Python tool finds weekly meeting times that work for everyone in a CSV. It uses Python 3.9+ and IANA time zone data, which `zoneinfo` can read from the system or the `tzdata` package.

```bash
python3 tools/check_availability.py examples/availability.csv --start 2027-03-01
python3 -m unittest discover -s tests
```

The example uses fictional participants. It finds Monday at 14:00 UTC for a 90-minute meeting across 12 weeks. `--start` gives the first day to search. Use `--timezone` to keep the meeting at the same local time in a different reference zone, `--weeks` to change the number of occurrences, `--duration 60` for a shorter meeting, or `--step 15` to check starts every 15 minutes.

Each CSV row gives one recurring window in that participant's local time. Use a consistent name and time zone across their rows, weekdays `Mon` through `Sun`, and 24-hour `HH:MM` times. An end time earlier than the start continues into the next day. `24:00` is accepted as the end of a day.

The checker measures meeting length in elapsed minutes and checks availability throughout each occurrence. If the reference clock skips a start time, that slot is excluded. If it repeats a start time, the checker uses the first occurrence. A participant's availability includes both occurrences of a repeated local minute.

## Deploy

GitHub Pages serves the `main` branch root. In the repo settings, set **Pages → Source** to *Deploy from a branch*, branch `main`, folder `/ (root)`. A `.nojekyll` file is included so Pages serves the files as-is.

## TODO

- Replace the placeholder form `action` with the real endpoint.
- Confirm the working name (see below).
