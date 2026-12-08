from django.conf import settings
from django.db import models


class Session(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        NEEDS_RESCHEDULE = "needs_reschedule", "Needs rescheduling"
        CANCELLED = "cancelled", "Cancelled"

    group = models.ForeignKey("core.Group", on_delete=models.CASCADE, related_name="weekly_sessions")
    week = models.PositiveSmallIntegerField()
    scheduled_day = models.DateField()
    starts_at = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices)
    facilitator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    timekeeper = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    scribe = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    presenter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    standing_query = models.CharField(max_length=240, blank=True)
    notes = models.TextField(max_length=3000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["week"]
        constraints = [
            models.UniqueConstraint(fields=["group", "week"], name="weekly_unique_group_week"),
            models.CheckConstraint(condition=models.Q(week__gte=1), name="weekly_positive_week"),
            models.CheckConstraint(condition=models.Q(duration_minutes__in=[60, 90]), name="weekly_duration"),
            models.CheckConstraint(
                condition=(
                    models.Q(status="scheduled", starts_at__isnull=False)
                    | models.Q(status="needs_reschedule", starts_at__isnull=True)
                    | models.Q(status="cancelled")
                ),
                name="weekly_valid_schedule_status",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(facilitator__isnull=True)
                    | models.Q(presenter__isnull=True)
                    | ~models.Q(facilitator=models.F("presenter"))
                ),
                name="weekly_distinct_facilitator_presenter",
            ),
        ]
        indexes = [models.Index(fields=["status", "starts_at"], name="weekly_session_due")]

    def __str__(self):
        return f"{self.group} · Week {self.week}"


class Commitment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "To check in"
        DONE = "done", "Done"
        PARTLY_DONE = "partly_done", "Partly done"
        NOT_DONE = "not_done", "Not done"

    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="commitments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="junto_commitments")
    next_step = models.CharField(max_length=500)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    result_note = models.CharField(max_length=600, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["user_id"]
        constraints = [
            models.UniqueConstraint(fields=["session", "user"], name="weekly_unique_commitment"),
            models.CheckConstraint(
                condition=(
                    models.Q(status__in=["pending", "done"])
                    | (models.Q(status__in=["partly_done", "not_done"]) & ~models.Q(result_note=""))
                ),
                name="weekly_commitment_result_note",
            ),
        ]
