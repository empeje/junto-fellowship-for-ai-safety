from datetime import datetime
from zoneinfo import ZoneInfo

from django import forms

from .models import Commitment, Session
from .services import ROLE_FIELDS, group_participants, wall_start_to_utc


class SessionForm(forms.ModelForm):
    local_start = forms.CharField(
        required=False,
        label="Meeting time",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "step": "60"}),
    )

    class Meta:
        model = Session
        fields = ["status", "facilitator", "timekeeper", "scribe", "presenter", "standing_query", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        group = self.instance.group
        self.zone = ZoneInfo(group.timezone)
        self.order_fields(["status", "local_start", *ROLE_FIELDS, "standing_query", "notes"])
        self.fields["local_start"].help_text = f"Enter the time in {group.timezone}."
        if self.instance.starts_at is not None:
            local = self.instance.starts_at.astimezone(self.zone)
            self.initial["local_start"] = local.strftime("%Y-%m-%dT%H:%M")
            self.initial_local_start = local.replace(tzinfo=None, second=0, microsecond=0)
        else:
            self.initial_local_start = None
        roster = group_participants(group)
        for role in ROLE_FIELDS:
            self.fields[role].queryset = roster

    def clean_local_start(self):
        value = self.cleaned_data["local_start"]
        if not value:
            return None
        try:
            local = datetime.fromisoformat(value)
            if local.tzinfo is not None or local.second or local.microsecond or "T" not in value:
                raise ValueError
            # Preserve the exact instant when editing a previously saved meeting.
            if local == self.initial_local_start:
                return self.instance.starts_at
            instant = wall_start_to_utc(local, self.zone)
        except (ValueError, OverflowError) as error:
            raise forms.ValidationError("Enter a local date and time using hours and minutes.") from error
        if instant is None:
            raise forms.ValidationError("That local time is skipped when the clock changes. Choose another time.")
        return instant

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("local_start")
        status = cleaned_data.get("status")
        if "local_start" in cleaned_data:
            if status == Session.Status.SCHEDULED and start is None:
                self.add_error("local_start", "Choose a time for a scheduled session.")
            elif status == Session.Status.NEEDS_RESCHEDULE and start is not None:
                self.add_error("local_start", "Clear the time while this session needs rescheduling.")
        if cleaned_data.get("facilitator") and cleaned_data.get("facilitator") == cleaned_data.get("presenter"):
            self.add_error("presenter", "Choose a presenter other than the facilitator.")
        return cleaned_data

    def save(self, commit=True):
        session = super().save(commit=False)
        session.starts_at = self.cleaned_data["local_start"]
        if commit:
            session.save()
        return session


class CommitmentForm(forms.ModelForm):
    class Meta:
        model = Commitment
        fields = ["next_step"]
        labels = {"next_step": "What will you finish before the next check-in?"}
        widgets = {"next_step": forms.Textarea(attrs={"rows": 3})}


class CheckInForm(forms.ModelForm):
    status = forms.ChoiceField(
        choices=[
            (Commitment.Status.DONE, "Done"),
            (Commitment.Status.PARTLY_DONE, "Partly done"),
            (Commitment.Status.NOT_DONE, "Not done"),
        ]
    )

    class Meta:
        model = Commitment
        fields = ["status", "result_note"]
        labels = {"result_note": "Reason or note"}
        widgets = {"result_note": forms.Textarea(attrs={"rows": 2})}

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("status") in (Commitment.Status.PARTLY_DONE, Commitment.Status.NOT_DONE):
            if not cleaned_data.get("result_note"):
                self.add_error("result_note", "Briefly describe what happened.")
        return cleaned_data
