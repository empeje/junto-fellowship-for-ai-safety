from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from core.models import Cohort
from core.permissions import can_manage_cohort

from .forms import AvailabilityForm, CapacityForm, format_windows
from .models import Availability
from .services import EDITABLE_STATUSES, START_INTERVAL_MINUTES, StalePlan, build_plan, confirm_plan


@login_required
@require_http_methods(["GET", "POST"])
def availability(request, cohort_id):
    cohort = get_object_or_404(Cohort, pk=cohort_id)
    membership = get_object_or_404(cohort.memberships, user=request.user, is_active=True)
    entry = getattr(membership, "availability", None)
    form = AvailabilityForm(
        request.POST if request.method == "POST" else None,
        initial={"timezone": entry.timezone, "windows": format_windows(entry.windows)} if entry else {"timezone": cohort.timezone},
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            cohort = get_object_or_404(Cohort.objects.select_for_update(), pk=cohort_id)
            membership = get_object_or_404(cohort.memberships.select_for_update(), user=request.user, is_active=True)
            if cohort.status not in EDITABLE_STATUSES:
                form.add_error(None, "Availability has closed for this cohort.")
            else:
                Availability.objects.update_or_create(membership=membership, defaults=form.cleaned_data)
        if not form.errors:
            messages.success(request, "Weekly availability saved.")
            return redirect("matching:availability", cohort_id=cohort.pk)
    return render(request, "matching/availability.html", {
        "cohort": cohort, "form": form, "can_edit": cohort.status in EDITABLE_STATUSES,
    })


def organizer_cohort(user, cohort_id):
    cohort = get_object_or_404(Cohort, pk=cohort_id)
    if not can_manage_cohort(user, cohort):
        raise Http404
    return cohort


@login_required
@require_http_methods(["GET", "POST"])
def organizer(request, cohort_id):
    cohort = organizer_cohort(request.user, cohort_id)
    form = CapacityForm(request.POST if request.method == "POST" else None)
    can_edit = cohort.status in EDITABLE_STATUSES
    preview = None
    if request.method == "POST" and form.is_valid():
        if can_edit:
            preview = build_plan(cohort, **form.cleaned_data)
        else:
            form.add_error(None, "Matching has closed for this cohort.")
    return render(request, "matching/organizer.html", {
        "cohort": cohort, "form": form, "preview": preview,
        "can_edit": can_edit, "start_interval": START_INTERVAL_MINUTES,
    })


@login_required
@require_POST
def confirm(request, cohort_id):
    cohort = organizer_cohort(request.user, cohort_id)
    try:
        count = confirm_plan(cohort.pk, request.user, request.POST.get("token", ""))
    except StalePlan as error:
        return render(request, "matching/organizer.html", {
            "cohort": cohort, "form": CapacityForm(), "error": str(error),
            "can_edit": cohort.status in EDITABLE_STATUSES, "start_interval": START_INTERVAL_MINUTES,
        }, status=409)
    messages.success(request, f"Confirmed {count} {'group' if count == 1 else 'groups'}.")
    return redirect("matching:organizer", cohort_id=cohort.pk)
