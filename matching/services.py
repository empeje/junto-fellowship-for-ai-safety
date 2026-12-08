import json
from calendar import day_name
from collections import defaultdict
from datetime import time
from hashlib import sha256
from zoneinfo import ZoneInfo

from django.core import signing
from django.core.exceptions import PermissionDenied
from django.db import transaction

from core.models import Cohort, Group
from core.permissions import can_manage_cohort
from tools.check_availability import WeeklyAvailability, find_slots


START_INTERVAL_MINUTES = 15
PLAN_SALT = "junto.matching.preview.v1"
PLAN_MAX_AGE_SECONDS = 3600
EDITABLE_STATUSES = (Cohort.Status.DRAFT, Cohort.Status.ACTIVE)


class StalePlan(Exception):
    pass


def get_snapshot(cohort, *, lock=False):
    memberships = cohort.memberships.order_by("pk")
    if lock:
        # Lock the roster separately from the nullable availability relation.
        list(memberships.select_for_update().values_list("pk", flat=True))
    memberships = list(memberships.select_related("user", "availability"))
    roster = []
    for membership in memberships:
        availability = getattr(membership, "availability", None)
        roster.append([
            membership.pk, membership.user_id, membership.group_id,
            membership.is_active, membership.user.is_active,
            availability.timezone if availability else None,
            availability.windows if availability else [],
        ])
    data = [cohort.pk, str(cohort.start_date), cohort.weeks, cohort.duration_minutes, cohort.timezone, cohort.status, roster]
    fingerprint = sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()
    return memberships, fingerprint


def viable_slots(cohort, submitted):
    availability = WeeklyAvailability(ZoneInfo(submitted.timezone))
    for weekday, start, end in submitted.windows:
        availability.add_window(weekday, start, end)
    return find_slots(
        [availability], cohort.start_date, ZoneInfo(cohort.timezone),
        weeks=cohort.weeks, duration=cohort.duration_minutes, step=START_INTERVAL_MINUTES,
    )


def choose_size(available, minimum, maximum):
    # When possible, split a busy slot into useful groups instead of leaving a small remainder.
    groups_needed = (available + maximum - 1) // maximum
    if groups_needed * minimum <= available:
        return min(maximum, available - (groups_needed - 1) * minimum)
    return maximum


def build_plan(cohort, minimum, maximum):
    members, fingerprint = get_snapshot(cohort)
    eligible = [member for member in members if member.is_active and member.user.is_active]
    by_slot = defaultdict(set)
    slots_by_member = {}
    slots_by_availability = {}
    unplaced = {}
    locked_count = 0

    for member in eligible:
        if member.group_id:
            locked_count += 1
            continue
        submitted = getattr(member, "availability", None)
        if not submitted or not submitted.windows:
            unplaced[member.pk] = "No availability submitted."
            continue
        key = (submitted.timezone, tuple(tuple(window) for window in submitted.windows))
        if key not in slots_by_availability:
            slots_by_availability[key] = viable_slots(cohort, submitted)
        slots = slots_by_availability[key]
        if not slots:
            unplaced[member.pk] = "No time in their availability fits the meeting every week."
            continue
        slots_by_member[member.pk] = slots
        for slot in slots:
            by_slot[slot].add(member.pk)

    original_sizes = {slot: len(people) for slot, people in by_slot.items()}
    remaining = set(slots_by_member)
    proposed = []
    while remaining:
        ranked = [(len(people), slot) for slot, people in by_slot.items() if len(people) >= minimum]
        if not ranked:
            break
        count, slot = min(ranked, key=lambda candidate: (-candidate[0], candidate[1]))
        size = choose_size(count, minimum, maximum)
        member_ids = sorted(by_slot[slot], key=lambda pk: (len(slots_by_member[pk]), pk))[:size]
        proposed.append({
            "weekday": slot.weekday(),
            "start_minute": slot.hour * 60 + slot.minute,
            "members": member_ids,
        })
        for pk in member_ids:
            remaining.remove(pk)
            for other_slot in slots_by_member[pk]:
                by_slot[other_slot].discard(pk)

    for pk in sorted(remaining):
        if any(original_sizes[slot] >= minimum for slot in slots_by_member[pk]):
            unplaced[pk] = "Available peers were placed in other groups."
        else:
            unplaced[pk] = "No shared time reaches the minimum group size."

    labels = {member.pk: member.user.get_full_name() or member.user.get_username() for member in eligible}
    groups = [
        {
            "weekday": day_name[item["weekday"]],
            "start": time(*divmod(item["start_minute"], 60)),
            "members": [labels[pk] for pk in item["members"]],
        }
        for item in proposed
    ]
    signed_plan = signing.dumps(
        {"cohort": cohort.pk, "fingerprint": fingerprint, "groups": proposed}, salt=PLAN_SALT, compress=True,
    ) if proposed else ""
    return {
        "groups": groups,
        "unplaced": [(labels[pk], reason) for pk, reason in unplaced.items()],
        "locked_count": locked_count,
        "token": signed_plan,
    }


@transaction.atomic
def confirm_plan(cohort_id, user, token):
    try:
        plan = signing.loads(token, salt=PLAN_SALT, max_age=PLAN_MAX_AGE_SECONDS)
    except signing.BadSignature as error:
        raise StalePlan("This preview has expired or is invalid. Preview the groups again.") from error

    cohort = Cohort.objects.select_for_update().get(pk=cohort_id)
    if not can_manage_cohort(user, cohort):
        raise PermissionDenied
    _, fingerprint = get_snapshot(cohort, lock=True)
    if (
        cohort.status not in EDITABLE_STATUSES
        or plan["cohort"] != cohort.pk
        or plan["fingerprint"] != fingerprint
        or not plan["groups"]
    ):
        raise StalePlan("The cohort or its availability changed. Preview the groups again.")

    names = set(cohort.groups.values_list("name", flat=True))
    next_number = 1
    for item in plan["groups"]:
        while f"Junto {next_number}" in names:
            next_number += 1
        name = f"Junto {next_number}"
        group = cohort.groups.create(
            name=name, timezone=cohort.timezone,
            weekday=item["weekday"], start_time=time(*divmod(item["start_minute"], 60)),
        )
        names.add(name)
        changed = cohort.memberships.filter(
            pk__in=item["members"], group__isnull=True, is_active=True, user__is_active=True,
        ).update(group=group)
        if changed != len(item["members"]):
            raise StalePlan("An assignment changed. Preview the groups again.")
    return len(plan["groups"])
