from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .forms import CohortForm, FacilitatorForm, GroupForm, MembershipForm
from .models import Cohort, Group
from .permissions import can_facilitate_group, can_manage_cohort, cohorts_for, groups_for


def _managed_cohort(user, cohort_id, *, lock=False):
    queryset = Cohort.objects.select_for_update() if lock else Cohort.objects.all()
    cohort = get_object_or_404(queryset, pk=cohort_id)
    if not can_manage_cohort(user, cohort):
        raise Http404
    return cohort


def _managed_group(user, group_id, *, lock=False):
    queryset = Group.objects.select_related("cohort")
    group = get_object_or_404(queryset, pk=group_id)
    _managed_cohort(user, group.cohort_id, lock=lock)
    if lock:
        group = get_object_or_404(queryset, pk=group_id, cohort_id=group.cohort_id)
    return group


def _present_cohort(request, cohort, form, title):
    return render(request, "core/edit.html", {
        "cohort": cohort, "form": form, "title": title, "submit_label": "Save cohort",
    })


def _present_group(request, cohort, group, form, title):
    return render(request, "core/edit.html", {
        "cohort": cohort, "group": group, "form": form, "title": title, "submit_label": "Save group",
    })


def _render_group(request, group, facilitator_form=None):
    return render(request, "core/group_detail.html", {
        "group": group,
        "members": group.memberships.filter(cohort=group.cohort, is_active=True, user__is_active=True)
        .select_related("user").order_by("user__username"),
        "facilitators": group.facilitators.filter(is_active=True).order_by("username"),
        "can_manage": can_manage_cohort(request.user, group.cohort),
        "can_facilitate": can_facilitate_group(request.user, group),
        "facilitator_form": facilitator_form if facilitator_form is not None else FacilitatorForm(cohort=group.cohort),
    })


@login_required
@require_safe
def dashboard(request):
    return render(request, "workspace/dashboard.html", {
        "cohorts": cohorts_for(request.user),
        "groups": groups_for(request.user).select_related("cohort"),
    })


@login_required
@require_safe
def cohort_detail(request, cohort_id):
    cohort = get_object_or_404(cohorts_for(request.user), pk=cohort_id)
    can_manage = can_manage_cohort(request.user, cohort)
    return render(request, "core/cohort_detail.html", {
        "cohort": cohort,
        "groups": groups_for(request.user).filter(cohort=cohort),
        "can_manage": can_manage,
        "can_submit_availability": cohort.memberships.filter(user=request.user, is_active=True).exists(),
        "members": (
            cohort.memberships.select_related("group", "user").order_by("user__username") if can_manage else []
        ),
    })


@login_required
@permission_required("core.add_cohort", raise_exception=True)
@require_http_methods(["GET", "POST"])
@transaction.atomic
def cohort_create(request):
    form = CohortForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        cohort = form.save()
        cohort.organizers.add(request.user)
        messages.success(request, "Cohort created.")
        return redirect("core:cohort_detail", cohort_id=cohort.pk)
    return _present_cohort(request, None, form, "Create cohort")


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def cohort_edit(request, cohort_id):
    cohort = _managed_cohort(request.user, cohort_id, lock=request.method == "POST")
    form = CohortForm(request.POST if request.method == "POST" else None, instance=cohort)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Cohort updated.")
        return redirect("core:cohort_detail", cohort_id=cohort.pk)
    return _present_cohort(request, cohort, form, "Edit cohort")


@login_required
@require_safe
def group_detail(request, group_id):
    group = get_object_or_404(groups_for(request.user).select_related("cohort"), pk=group_id)
    return _render_group(request, group)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def group_create(request, cohort_id):
    cohort = _managed_cohort(request.user, cohort_id, lock=request.method == "POST")
    form = GroupForm(request.POST if request.method == "POST" else None, cohort=cohort)
    if request.method == "POST" and form.is_valid():
        group = form.save()
        messages.success(request, "Group created.")
        return redirect("core:group_detail", group_id=group.pk)
    return _present_group(request, cohort, None, form, "Create group")


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def group_edit(request, group_id):
    group = _managed_group(request.user, group_id, lock=request.method == "POST")
    form = GroupForm(request.POST if request.method == "POST" else None, cohort=group.cohort, instance=group)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Group updated.")
        return redirect("core:group_detail", group_id=group.pk)
    return _present_group(request, group.cohort, group, form, "Edit group")


@login_required
@require_POST
@transaction.atomic
def facilitator_add(request, group_id):
    group = _managed_group(request.user, group_id, lock=True)
    form = FacilitatorForm(request.POST, cohort=group.cohort)
    if form.is_valid():
        group.facilitators.add(form.cleaned_data["username"])
        messages.success(request, "Facilitator access granted.")
        return redirect("core:group_detail", group_id=group.pk)
    return _render_group(request, group, form)


@login_required
@require_POST
@transaction.atomic
def facilitator_remove(request, group_id, user_id):
    group = _managed_group(request.user, group_id, lock=True)
    facilitator = get_object_or_404(group.facilitators, pk=user_id)
    group.facilitators.remove(facilitator)
    messages.success(request, "Facilitator access removed.")
    return redirect("core:group_detail", group_id=group.pk)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def membership_edit(request, cohort_id, membership_id=None):
    cohort = _managed_cohort(request.user, cohort_id, lock=request.method == "POST")
    membership = None
    if membership_id is not None:
        roster = cohort.memberships.select_for_update() if request.method == "POST" else cohort.memberships
        membership = get_object_or_404(roster, pk=membership_id)
    form = MembershipForm(
        request.POST if request.method == "POST" else None, cohort=cohort, instance=membership,
    )
    if request.method == "POST" and form.is_valid():
        member = form.save()
        member.revoke_facilitations_if_paused()
        messages.success(request, "Cohort roster updated.")
        return redirect("core:cohort_detail", cohort_id=cohort.pk)
    return render(request, "core/edit.html", {
        "cohort": cohort,
        "form": form,
        "title": "Edit membership" if membership else "Add fellow",
        "submit_label": "Save membership",
        "member": membership,
    })
