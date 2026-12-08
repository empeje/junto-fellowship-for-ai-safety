import io
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from tools.check_availability import find_slots, read_availability


ROOT = Path(__file__).resolve().parents[1]
CSV_HEADER = "participant,timezone,weekday,start,end\n"


class AvailabilityTests(unittest.TestCase):
    def slots(self, rows, start, *, zone="UTC", weeks=1, duration=60):
        people = read_availability(io.StringIO(CSV_HEADER + "\n".join(rows)))
        slots = find_slots(
            list(people.values()), date.fromisoformat(start), ZoneInfo(zone),
            weeks=weeks, duration=duration,
        )
        return [slot.isoformat(timespec="minutes") for slot in slots]

    def test_fictional_group_through_both_spring_clock_changes(self):
        result = subprocess.run(
            [sys.executable, "tools/check_availability.py", "examples/availability.csv",
             "--start", "2027-03-01"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        self.assertEqual(result.stdout.splitlines(), [
            "Recurring 90-minute slots in UTC for 12 weeks:",
            "  Mon 14:00 (first meeting 2027-03-01)",
        ])

    def test_reference_time_determines_which_slots_stay_fixed(self):
        rows = [
            "Avery,America/New_York,Mon,09:00,10:00",
            "Blake,UTC,Mon,13:00,15:00",
        ]
        self.assertEqual(self.slots(rows, "2026-03-02", weeks=2), [])
        self.assertEqual(
            self.slots(rows, "2026-03-02", zone="America/New_York", weeks=2),
            ["2026-03-02T09:00"],
        )

    def test_spring_forward_excludes_a_skipped_reference_start(self):
        rows = ["Avery,America/New_York,Sun,02:00,03:00"]
        self.assertEqual(
            self.slots(rows, "2026-03-01", zone="America/New_York"),
            ["2026-03-01T02:00"],
        )
        self.assertEqual(self.slots(rows, "2026-03-01", zone="America/New_York", weeks=2), [])

    def test_spring_forward_measures_elapsed_minutes(self):
        rows = ["Avery,America/New_York,Sun,01:30,03:30"]
        self.assertEqual(self.slots(rows, "2026-03-08"), ["2026-03-08T06:30"])
        self.assertEqual(self.slots(rows, "2026-03-08", duration=90), [])

    def test_fall_back_checks_the_entire_elapsed_interval(self):
        rows = ["Avery,America/New_York,Sun,01:30,02:30"]
        # At 05:30 UTC, the available half hour is followed by an unavailable repeated half hour.
        self.assertEqual(self.slots(rows, "2026-11-01"), ["2026-11-01T06:30"])

    def test_fall_back_uses_first_occurrence_of_reference_start(self):
        rows = [
            "Avery,America/New_York,Sun,01:00,02:00",
            "Blake,UTC,Sun,06:00,07:00",
        ]
        self.assertEqual(self.slots(rows, "2026-11-01"), ["2026-11-01T06:00"])
        self.assertEqual(self.slots(rows, "2026-11-01", zone="America/New_York"), [])

    def test_group_with_touching_windows_reports_no_overlap(self):
        rows = [
            "Avery,Asia/Kolkata,Tue,14:30,15:30",
            "Blake,UTC,Tue,10:00,11:00",
        ]
        with TemporaryDirectory() as directory:
            csv_file = Path(directory) / "availability.csv"
            csv_file.write_text(CSV_HEADER + "\n".join(rows), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "tools/check_availability.py", str(csv_file),
                 "--start", "2027-03-01", "--duration", "60"],
                cwd=ROOT, capture_output=True, text=True, check=True,
            )
        self.assertEqual(result.stdout.strip(), "No overlapping 60-minute slots for all 12 weeks in UTC.")

    def test_overnight_windows_join_across_the_week_boundary(self):
        rows = [
            "Avery,UTC,Sun,23:30,00:30",
            "Avery,UTC,Mon,00:30,01:00",
            "Blake,UTC,Mon,00:00,01:00",
        ]
        self.assertEqual(self.slots(rows, "2027-03-07", weeks=2), ["2027-03-08T00:00"])

    def test_csv_error_identifies_the_line(self):
        with self.assertRaisesRegex(ValueError, r"CSV line 2: unknown time zone"):
            read_availability(io.StringIO(CSV_HEADER + "Avery,Mars/Base,Mon,09:00,10:00\n"))


if __name__ == "__main__":
    unittest.main()
