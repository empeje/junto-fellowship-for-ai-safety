from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from core.models import Cohort, Group

from .models import Session


ROLE_FIELDS = ("facilitator", "timekeeper", "scribe", "presenter")
STANDING_QUERIES = (
    "What did you learn this week that changed your plan?",
    "Which assumption in your project would be most useful to test next?",
    "What could another member ask you about that would help you move forward?",
    "Where could someone else use what you built?",
)
AGENDA = {
    60: (
        (5, "Opening"),
        (8, "Check-in"),
        (14, "Progress presentations"),
        (12, "Critique"),
        (7, "Standing query"),
        (10, "Commitments"),
        (4, "Close"),
    ),
    90: (
        (5, "Opening"),
        (10, "Check-in"),
        (30, "Progress presentations"),
        (20, "Critique"),
        (10, "Standing query"),
        (10, "Commitments"),
        (5, "Close"),
    ),
}


def cohort_is_writable(cohort):
    return cohort.status in (Cohort.Status.DRAFT, Cohort.Status.ACTIVE)


def group_participants(group):
    return (
        get_user_model().objects.filter(is_active=True)
        .filter(
            Q(junto_memberships__group=group, junto_memberships__cohort=group.cohort, junto_memberships__is_active=True)
            | Q(facilitated_groups=group)
        )
        .distinct()
        .order_by("pk")
    )


def wall_start_to_utc(local_start, zone):
    """Use the first occurrence for a repeated wall time; return None for a skipped one."""
    instant = local_start.replace(tzinfo=zone, fold=0).astimezone(timezone.utc)
    if instant.astimezone(zone).replace(tzinfo=None) != local_start:
        return None
    return instant


def role_assignments(people, week):
    if not people:
        return dict.fromkeys(ROLE_FIELDS)
    offset = (week - 1) % len(people)
    ordered = people[offset:] + people[:offset]
    return {
        "facilitator": ordered[0],
        "presenter": ordered[1] if len(ordered) > 1 else None,
        "timekeeper": ordered[2] if len(ordered) > 2 else ordered[0],
        "scribe": ordered[3] if len(ordered) > 3 else ordered[-1],
    }


@transaction.atomic
def generate_sessions(group: Group) -> int:
    """Fill missing weeks using the current group schedule and preserve saved sessions."""
    group = Group.objects.select_for_update().get(pk=group.pk)
    cohort = group.cohort
    if not cohort_is_writable(cohort):
        raise ValidationError("This cohort is closed to changes.")
    if group.weekday is None or group.start_time is None:
        raise ValidationError("Set a weekday and start time for this group before generating sessions.")
    if not 1 <= cohort.weeks <= 52 or cohort.duration_minutes not in AGENDA:
        raise ValidationError("The cohort needs a valid week count and meeting length.")

    zone = ZoneInfo(group.timezone)
    first_day = cohort.start_date + timedelta(days=(group.weekday - cohort.start_date.weekday()) % 7)
    people = list(group_participants(group))
    existing_weeks = set(group.weekly_sessions.values_list("week", flat=True))
    sessions = []
    for week in range(1, cohort.weeks + 1):
        if week in existing_weeks:
            continue
        day = first_day + timedelta(weeks=week - 1)
        instant = wall_start_to_utc(datetime.combine(day, group.start_time), zone)
        status = Session.Status.SCHEDULED if instant else Session.Status.NEEDS_RESCHEDULE
        sessions.append(
            Session(
                group=group,
                week=week,
                scheduled_day=day,
                starts_at=instant,
                duration_minutes=cohort.duration_minutes,
                status=status,
                standing_query=STANDING_QUERIES[(week - 1) % len(STANDING_QUERIES)],
                **role_assignments(people, week),
            )
        )
    Session.objects.bulk_create(sessions)
    return len(sessions)
