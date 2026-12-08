from django import forms
from django.contrib.auth import get_user_model

from .models import Cohort, Group, Membership


def get_active_account(username):
    account = get_user_model().objects.filter(username=username, is_active=True).first()
    if account is None:
        raise forms.ValidationError("Enter the exact username of an active Junto account.")
    return account


class CohortForm(forms.ModelForm):
    class Meta:
        model = Cohort
        fields = ("name", "start_date", "weeks", "duration_minutes", "timezone", "status")
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        labels = {"timezone": "Reference time zone"}
        help_texts = {"timezone": "Use an IANA name such as UTC, Asia/Kolkata, or Europe/London."}


class GroupForm(forms.ModelForm):
    class Meta:
        model = Group
        fields = ("name", "weekday", "start_time", "timezone")
        widgets = {"start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M")}
        labels = {"timezone": "Meeting time zone"}
        help_texts = {
            "timezone": "Use an IANA name such as UTC, Asia/Kolkata, or Europe/London.",
            "start_time": "Use the meeting time in the selected time zone.",
        }

    def __init__(self, *args, cohort, **kwargs):
        instance = kwargs.pop("instance", None)
        super().__init__(*args, instance=instance or Group(cohort=cohort, timezone=cohort.timezone), **kwargs)

    def clean_name(self):
        name = self.cleaned_data["name"]
        if self.instance.cohort.groups.filter(name=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This cohort already has a group with that name.")
        return name


class MembershipForm(forms.ModelForm):
    username = forms.CharField(label="Account username", max_length=150)
    field_order = ("username", "group", "is_active")

    class Meta:
        model = Membership
        fields = ("group", "is_active")
        labels = {"is_active": "Allow cohort access"}
        help_texts = {
            "group": "Leave blank if this fellow has no group yet.",
            "is_active": "Turn this off to pause membership and remove group facilitator assignments in this cohort.",
        }

    def __init__(self, *args, cohort, **kwargs):
        instance = kwargs.pop("instance", None)
        super().__init__(*args, instance=instance or Membership(cohort=cohort), **kwargs)
        self.fields["group"].queryset = cohort.groups.all()
        if self.instance.pk:
            del self.fields["username"]

    def clean_username(self):
        username = self.cleaned_data["username"]
        account = get_active_account(username)
        if self.instance.cohort.memberships.filter(user=account).exists():
            raise forms.ValidationError("This account is already on the cohort roster. Edit its existing entry.")
        self.instance.user = account
        return username


class FacilitatorForm(forms.Form):
    username = forms.CharField(label="Facilitator’s account username", max_length=150)

    def __init__(self, *args, cohort, **kwargs):
        super().__init__(*args, **kwargs)
        self.cohort = cohort

    def clean_username(self):
        account = get_active_account(self.cleaned_data["username"])
        if self.cohort.memberships.filter(user=account, is_active=False).exists():
            raise forms.ValidationError("Restore this fellow’s cohort access before assigning them as a facilitator.")
        return account
