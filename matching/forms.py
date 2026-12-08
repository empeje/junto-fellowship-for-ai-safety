import re

from django import forms

from core.models import validate_timezone
from tools.check_availability import WEEKDAYS, clock_minutes


WINDOW_PATTERN = re.compile(r"([a-z]{3})\s+(\d{2}:\d{2})\s*[-–]\s*(\d{2}:\d{2})", re.IGNORECASE)
MAX_WINDOWS = 28


class AvailabilityForm(forms.Form):
    timezone = forms.CharField(
        label="Time zone",
        max_length=80,
        validators=[validate_timezone],
        help_text="Use a time zone such as Asia/Kolkata, Europe/London, or America/New_York.",
    )
    windows = forms.CharField(
        label="Weekly availability",
        required=False,
        max_length=1500,
        widget=forms.Textarea(attrs={"rows": 7, "placeholder": "Mon 18:00-20:00\nThu 19:30-21:00"}),
        help_text=(
            "Enter one window per line in your local time, for example Mon 18:00-20:00. "
            "You can add several windows on a day. An earlier end time continues into the next day. "
            "Leave the field blank to clear your availability."
        ),
    )

    def clean_windows(self):
        windows = set()
        for number, line in enumerate(self.cleaned_data["windows"].splitlines(), start=1):
            if not line.strip():
                continue
            match = WINDOW_PATTERN.fullmatch(line.strip())
            if not match or match.group(1).title() not in WEEKDAYS:
                raise forms.ValidationError(f"Line {number}. Use a day and time range such as Mon 18:00-20:00.")
            try:
                start = clock_minutes(match.group(2))
                end = clock_minutes(match.group(3), allow_end_of_day=True)
            except ValueError as error:
                raise forms.ValidationError(f"Line {number}. Enter a valid 24-hour time.") from error
            if start == end:
                raise forms.ValidationError(f"Line {number}. Use different start and end times.")
            windows.add((WEEKDAYS.index(match.group(1).title()), start, end))
        if len(windows) > MAX_WINDOWS:
            raise forms.ValidationError(f"Enter up to {MAX_WINDOWS} distinct windows.")
        return sorted(windows)


def format_windows(windows):
    return "\n".join(
        f"{WEEKDAYS[day]} {start // 60:02}:{start % 60:02}-{end // 60:02}:{end % 60:02}"
        for day, start, end in windows
    )


class CapacityForm(forms.Form):
    minimum = forms.IntegerField(label="Minimum group size", min_value=2, max_value=12, initial=3)
    maximum = forms.IntegerField(label="Maximum group size", min_value=2, max_value=12, initial=5)

    def clean(self):
        values = super().clean()
        if "minimum" in values and "maximum" in values and values["maximum"] < values["minimum"]:
            self.add_error("maximum", "Choose a maximum at least as large as the minimum.")
        return values
