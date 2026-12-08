from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def validate_timezone(value):
    try:
        ZoneInfo(value)
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise ValidationError("Choose an IANA time zone such as Asia/Kolkata.") from error


class Cohort(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    name = models.CharField(max_length=120, unique=True)
    start_date = models.DateField()
    weeks = models.PositiveSmallIntegerField(default=12, validators=[MinValueValidator(1), MaxValueValidator(52)])
    duration_minutes = models.PositiveSmallIntegerField(choices=[(60, "60 minutes"), (90, "90 minutes")], default=90)
    timezone = models.CharField(max_length=80, default="UTC", validators=[validate_timezone])
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    organizers = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="organized_cohorts", blank=True)

    class Meta:
        ordering = ["-start_date", "name"]

    def __str__(self):
        return self.name


class Group(models.Model):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE, related_name="groups")
    name = models.CharField(max_length=120)
    timezone = models.CharField(max_length=80, default="UTC", validators=[validate_timezone])
    weekday = models.PositiveSmallIntegerField(
        choices=list(enumerate(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"))),
        null=True,
        blank=True,
    )
    start_time = models.TimeField(null=True, blank=True)
    facilitators = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="facilitated_groups", blank=True)

    class Meta:
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["cohort", "name"], name="core_group_unique_name"),
            models.CheckConstraint(
                condition=(
                    models.Q(weekday__isnull=True, start_time__isnull=True)
                    | models.Q(weekday__gte=0, weekday__lte=6, weekday__isnull=False, start_time__isnull=False)
                ),
                name="core_group_complete_schedule",
            ),
        ]

    def clean(self):
        super().clean()
        if (self.weekday is None) != (self.start_time is None):
            raise ValidationError("Choose a weekday and a start time together.")

    def __str__(self):
        return self.name


class Membership(models.Model):
    cohort = models.ForeignKey(Cohort, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="junto_memberships")
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name="memberships")
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["cohort", "user"], name="core_membership_unique_user")]

    def clean(self):
        super().clean()
        self.validate_group_cohort()

    def validate_group_cohort(self):
        if self.group_id and self.group.cohort_id != self.cohort_id:
            raise ValidationError({"group": "Choose a group from this cohort."})

    def save(self, *args, **kwargs):
        self.validate_group_cohort()
        return super().save(*args, **kwargs)

    def revoke_facilitations_if_paused(self):
        if not self.is_active:
            groups = self.user.facilitated_groups.filter(cohort_id=self.cohort_id)
            self.user.facilitated_groups.remove(*groups)

    def __str__(self):
        return f"{self.user} · {self.cohort}"
