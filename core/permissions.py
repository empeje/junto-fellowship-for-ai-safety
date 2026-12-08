from django.db.models import F, Q

from .models import Cohort, Group


def groups_for(user):
    if not user.is_authenticated or not user.is_active:
        return Group.objects.none()
    if user.is_superuser:
        return Group.objects.all()
    return Group.objects.filter(
        Q(cohort__organizers=user)
        | Q(facilitators=user)
        | Q(memberships__user=user, memberships__is_active=True, memberships__cohort_id=F("cohort_id"))
    ).distinct()


def cohorts_for(user):
    if not user.is_authenticated or not user.is_active:
        return Cohort.objects.none()
    if user.is_superuser:
        return Cohort.objects.all()
    return Cohort.objects.filter(
        Q(organizers=user)
        | Q(groups__facilitators=user)
        | Q(memberships__user=user, memberships__is_active=True)
    ).distinct()


def can_manage_cohort(user, cohort):
    return (
        user.is_authenticated and user.is_active
        and (user.is_superuser or cohort.organizers.filter(pk=user.pk).exists())
    )


def can_facilitate_group(user, group):
    return can_manage_cohort(user, group.cohort) or (
        user.is_authenticated and user.is_active and group.facilitators.filter(pk=user.pk).exists()
    )


def can_view_group(user, group):
    return groups_for(user).filter(pk=group.pk).exists()


def can_view_cohort(user, cohort):
    return cohorts_for(user).filter(pk=cohort.pk).exists()
