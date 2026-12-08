from zoneinfo import ZoneInfo

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from core.permissions import can_facilitate_group, groups_for

from .forms import CheckInForm, CommitmentForm, SessionForm
from .models import Commitment, Session
from .services import AGENDA, ROLE_FIELDS, cohort_is_writable, generate_sessions, group_participants


def get_group(user, group_id):
    return get_object_or_404(groups_for(user).select_related("cohort"), pk=group_id)


def get_session(group, week, *, lock=False):
    sessions = Session.objects.filter(group=group)
    if lock:
        sessions = sessions.select_for_update()
    else:
        sessions = sessions.select_related(*ROLE_FIELDS)
    return get_object_or_404(sessions, week=week)


def earlier_session(session):
    return (
        session.group.weekly_sessions.filter(week__lt=session.week)
        .exclude(status=Session.Status.CANCELLED)
        .order_by("-week")
        .first()
    )


def participant_can_write(user, session):
    return (
        cohort_is_writable(session.group.cohort)
        and session.status != Session.Status.CANCELLED
        and group_participants(session.group).filter(pk=user.pk).exists()
    )


def get_session_context(user, session):
    group = session.group
    previous = earlier_session(session)
    prior_commitments = previous.commitments.select_related("user") if previous else Commitment.objects.none()
    commitments = session.commitments.select_related("user")
    writable = participant_can_write(user, session)
    previous_commitment = prior_commitments.filter(user=user).first() if writable else None
    roster_ids = set(group_participants(group).values_list("pk", flat=True))
    roles = []
    for role in ROLE_FIELDS:
        assignee = getattr(session, role)
        roles.append((role.capitalize(), assignee, assignee is not None and assignee.pk not in roster_ids))
    return {
        "group": group,
        "session": session,
        "meeting_zone": ZoneInfo(group.timezone),
        "agenda": AGENDA[session.duration_minutes],
        "roles": roles,
        "previous": previous,
        "prior_commitments": prior_commitments,
        "commitments": commitments,
        "can_edit_session": cohort_is_writable(group.cohort) and can_facilitate_group(user, group),
        "commitment_form": CommitmentForm(instance=commitments.filter(user=user).first()) if writable else None,
        "check_in_form": CheckInForm(instance=previous_commitment) if previous_commitment else None,
    }


@login_required
@require_safe
def group_sessions(request, group_id):
    group = get_group(request.user, group_id)
    sessions = group.weekly_sessions.select_related("facilitator", "presenter")
    return render(
        request,
        "weekly/group_sessions.html",
        {
            "group": group,
            "sessions": sessions,
            "next_session": sessions.filter(status=Session.Status.SCHEDULED, starts_at__gte=timezone.now())
            .order_by("starts_at")
            .first(),
            "meeting_zone": ZoneInfo(group.timezone),
            "can_generate": cohort_is_writable(group.cohort) and can_facilitate_group(request.user, group),
        },
    )


@login_required
@require_POST
def generate(request, group_id):
    group = get_group(request.user, group_id)
    if not can_facilitate_group(request.user, group):
        raise PermissionDenied
    try:
        count = generate_sessions(group)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        if count == 1:
            messages.success(request, "Created one session.")
        elif count:
            messages.success(request, f"Created {count} sessions.")
        else:
            messages.info(request, "Every week already has a session.")
    return redirect("weekly:group_sessions", group_id=group.pk)


@login_required
@require_safe
def session_detail(request, group_id, week):
    group = get_group(request.user, group_id)
    session = get_session(group, week)
    return render(request, "weekly/session_detail.html", get_session_context(request.user, session))


@login_required
@require_http_methods(["GET", "POST"])
def edit_session(request, group_id, week):
    group = get_group(request.user, group_id)
    if not can_facilitate_group(request.user, group) or not cohort_is_writable(group.cohort):
        raise PermissionDenied
    with transaction.atomic():
        session = get_session(group, week, lock=request.method == "POST")
        form = SessionForm(request.POST if request.method == "POST" else None, instance=session)
        if request.method == "POST" and form.is_valid():
            form.save()
            messages.success(request, "Session updated.")
            return redirect("weekly:session_detail", group_id=group.pk, week=week)
    return render(request, "weekly/edit_session.html", {"group": group, "session": session, "form": form})


@login_required
@require_POST
@transaction.atomic
def save_commitment(request, group_id, week):
    group = get_group(request.user, group_id)
    session = get_session(group, week, lock=True)
    if not participant_can_write(request.user, session):
        raise PermissionDenied
    commitment = session.commitments.filter(user=request.user).first() or Commitment(session=session, user=request.user)
    form = CommitmentForm(request.POST, instance=commitment)
    if form.is_valid():
        form.save()
        messages.success(request, "Your commitment is saved.")
        return redirect("weekly:session_detail", group_id=group.pk, week=week)
    context = {**get_session_context(request.user, session), "commitment_form": form}
    return render(request, "weekly/session_detail.html", context, status=422)


@login_required
@require_POST
@transaction.atomic
def save_check_in(request, group_id, week):
    group = get_group(request.user, group_id)
    session = get_session(group, week, lock=True)
    if not participant_can_write(request.user, session):
        raise PermissionDenied
    previous = earlier_session(session)
    if previous is None:
        raise Http404
    commitment = get_object_or_404(previous.commitments.select_for_update(), user=request.user)
    form = CheckInForm(request.POST, instance=commitment)
    if form.is_valid():
        form.save()
        messages.success(request, "Your check-in is saved.")
        return redirect("weekly:session_detail", group_id=group.pk, week=week)
    context = {**get_session_context(request.user, session), "check_in_form": form}
    return render(request, "weekly/session_detail.html", context, status=422)
