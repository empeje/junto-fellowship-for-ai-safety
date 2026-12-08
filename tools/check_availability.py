#!/usr/bin/env python3
"""Find recurring meeting times from a CSV of weekly local availability."""

from __future__ import annotations

import argparse
import csv
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from functools import cache
from pathlib import Path
from typing import TextIO
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MINUTES_PER_DAY = 24 * 60
CSV_COLUMNS = ("participant", "timezone", "weekday", "start", "end")


@dataclass
class WeeklyAvailability:
    zone: ZoneInfo
    windows: dict[int, list[tuple[int, int]]] = field(default_factory=dict)

    def add_window(self, weekday: int, start: int, end: int) -> None:
        if end > start:
            self.windows.setdefault(weekday, []).append((start, end))
        else:
            self.windows.setdefault(weekday, []).append((start, MINUTES_PER_DAY))
            if end:
                self.windows.setdefault((weekday + 1) % 7, []).append((0, end))

    def includes(self, instant: datetime) -> bool:
        local = instant.astimezone(self.zone)
        minute = local.hour * 60 + local.minute
        windows = self.windows.get(local.weekday(), ())
        return any(start <= minute < end for start, end in windows)


def clock_minutes(value: str, *, allow_end_of_day: bool = False) -> int:
    if allow_end_of_day and value == "24:00":
        return MINUTES_PER_DAY
    if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError(f"expected a time in HH:MM format, got {value!r}")
    return int(value[:2]) * 60 + int(value[3:])


def read_availability(source: TextIO) -> dict[str, WeeklyAvailability]:
    reader = csv.DictReader(source, strict=True)
    columns = reader.fieldnames or []
    if len(columns) != len(CSV_COLUMNS) or set(columns) != set(CSV_COLUMNS):
        raise ValueError(f"CSV header must contain {', '.join(CSV_COLUMNS)}")

    participants: dict[str, WeeklyAvailability] = {}
    for row in reader:
        try:
            values = [(row[column] or "").strip() for column in CSV_COLUMNS]
            if not all(values) or None in row:
                raise ValueError("expected five non-empty fields")
            name, zone_name, day, start_text, end_text = values
            day = day.capitalize()
            if day not in WEEKDAYS:
                raise ValueError(f"invalid weekday {day!r}, expected Mon through Sun")
            weekday = WEEKDAYS.index(day)
            start = clock_minutes(start_text)
            end = clock_minutes(end_text, allow_end_of_day=True)
            if start == end:
                raise ValueError("start and end must differ")
            if name not in participants:
                participants[name] = WeeklyAvailability(ZoneInfo(zone_name))
            participant = participants[name]
            if participant.zone.key != zone_name:
                raise ValueError(f"use one time zone for {name!r}")
            participant.add_window(weekday, start, end)
        except ZoneInfoNotFoundError as error:
            raise ValueError(f"CSV line {reader.line_num}: unknown time zone {zone_name!r}") from error
        except ValueError as error:
            raise ValueError(f"CSV line {reader.line_num}: {error}") from error

    if not participants:
        raise ValueError("CSV must contain at least one availability row")
    return participants


def find_slots(
    participants: Sequence[WeeklyAvailability],
    start: date,
    reference_zone: ZoneInfo,
    *,
    weeks: int = 12,
    duration: int = 90,
    step: int = 30,
) -> list[datetime]:
    """Return first-week wall times that work every week in the reference zone."""
    if not participants or min(weeks, duration, step) < 1:
        raise ValueError("a group and positive weeks, duration and step are required")

    minute_offsets = [timedelta(minutes=minute) for minute in range(duration)]
    week_offsets = [timedelta(weeks=week) for week in range(weeks)]

    @cache
    def everyone_available(instant: datetime) -> bool:
        return all(person.includes(instant) for person in participants)

    def fits(local_start: datetime) -> bool:
        # A repeated start uses its first occurrence. A skipped start fails the round trip.
        instant = local_start.replace(tzinfo=reference_zone, fold=0).astimezone(timezone.utc)
        if instant.astimezone(reference_zone).replace(tzinfo=None) != local_start:
            return False
        return all(everyone_available(instant + offset) for offset in minute_offsets)

    first_midnight = datetime.combine(start, time.min)
    slots = []
    for day in range(7):
        midnight = first_midnight + timedelta(days=day)
        for minute in range(0, MINUTES_PER_DAY, step):
            candidate = midnight + timedelta(minutes=minute)
            if all(fits(candidate + offset) for offset in week_offsets):
                slots.append(candidate)
    return slots


def positive_integer(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path, help="weekly availability CSV")
    parser.add_argument(
        "--start", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD",
        help="first day of the first week in the reference zone",
    )
    parser.add_argument("--timezone", default="UTC", help="reference time zone (default: UTC)")
    parser.add_argument("--weeks", type=positive_integer, default=12, help="number of weeks (default: 12)")
    parser.add_argument(
        "--duration", type=int, choices=(60, 90), default=90,
        help="meeting length in minutes (default: 90)",
    )
    parser.add_argument(
        "--step", type=positive_integer, default=30,
        help="minutes between candidate starts (default: 30)",
    )
    args = parser.parse_args(argv)

    try:
        reference_zone = ZoneInfo(args.timezone)
        with args.csv_file.open(encoding="utf-8-sig", newline="") as source:
            participants = read_availability(source)
        slots = find_slots(
            list(participants.values()), args.start, reference_zone,
            weeks=args.weeks, duration=args.duration, step=args.step,
        )
    except ZoneInfoNotFoundError:
        parser.error(f"unknown reference time zone {args.timezone!r}")
    except (OSError, ValueError, OverflowError, csv.Error) as error:
        parser.error(str(error))

    if slots:
        print(f"Recurring {args.duration}-minute slots in {reference_zone.key} for {args.weeks} weeks:")
        for slot in slots:
            print(f"  {WEEKDAYS[slot.weekday()]} {slot:%H:%M} (first meeting {slot:%Y-%m-%d})")
    else:
        print(f"No overlapping {args.duration}-minute slots for all {args.weeks} weeks in {reference_zone.key}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
