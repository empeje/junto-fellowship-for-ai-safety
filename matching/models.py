from django.db import models

from core.models import Membership, validate_timezone


class Availability(models.Model):
    membership = models.OneToOneField(Membership, on_delete=models.CASCADE, related_name="availability")
    timezone = models.CharField(max_length=80, validators=[validate_timezone])
    # Canonical weekly intervals: [weekday, start_minute, end_minute].
    windows = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"Availability for {self.membership}"
