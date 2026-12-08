from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models


web_url = URLValidator(schemes=["http", "https"])
handoff_fields = {
    "audience": "Who it’s for",
    "outcome": "What we built or found",
    "artifact": "Where to find it",
    "instructions": "How to try it",
    "evidence": "Evidence of use",
    "limitations": "What’s still open",
    "next_step": "How to carry it forward",
    "reuse_terms": "Licence or permission to reuse",
}
sharing_fields = ("audience", "outcome", "artifact", "instructions", "reuse_terms")


def validate_artifact(value):
    try:
        parsed = urlsplit(value)
    except ValueError as error:
        raise ValidationError("Enter an HTTP or HTTPS link or a relative file path.") from error
    if parsed.scheme:
        web_url(value)
        if parsed.username or parsed.password:
            raise ValidationError("Remove account credentials from the artifact link.")
    elif value.startswith(("/", "\\")) or "\\" in value or any(ord(char) < 32 for char in value):
        raise ValidationError("Enter an HTTP or HTTPS link or a relative file path.")


class Project(models.Model):
    cohort = models.ForeignKey("core.Cohort", on_delete=models.PROTECT, related_name="library_projects")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="junto_projects")
    title = models.CharField(max_length=160)
    audience = models.CharField(max_length=300, blank=True)
    outcome = models.TextField(max_length=3000, blank=True)
    artifact = models.CharField(max_length=500, blank=True, validators=[validate_artifact])
    instructions = models.TextField(max_length=3000, blank=True)
    evidence = models.TextField(max_length=3000, blank=True)
    limitations = models.TextField(max_length=3000, blank=True)
    next_step = models.TextField(max_length=3000, blank=True)
    reuse_terms = models.CharField(max_length=400, blank=True)
    shared_at = models.DateTimeField(null=True, blank=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]

    def __str__(self):
        return self.title

    @property
    def artifact_link(self):
        if self.artifact.lower().startswith(("https://", "http://")):
            return self.artifact
        return ""


class ReuseNote(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="reuse_notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="junto_reuse_notes")
    note = models.TextField(max_length=1200)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["project", "author"], name="library_unique_reuse_per_member"),
        ]
