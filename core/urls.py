from django.urls import path

from . import views

app_name = "core"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("cohorts/new/", views.cohort_create, name="cohort_create"),
    path("cohorts/<int:cohort_id>/", views.cohort_detail, name="cohort_detail"),
    path("cohorts/<int:cohort_id>/edit/", views.cohort_edit, name="cohort_edit"),
    path("cohorts/<int:cohort_id>/groups/new/", views.group_create, name="group_create"),
    path("cohorts/<int:cohort_id>/members/new/", views.membership_edit, name="membership_add"),
    path("cohorts/<int:cohort_id>/members/<int:membership_id>/", views.membership_edit, name="membership_edit"),
    path("groups/<int:group_id>/", views.group_detail, name="group_detail"),
    path("groups/<int:group_id>/edit/", views.group_edit, name="group_edit"),
    path("groups/<int:group_id>/facilitators/add/", views.facilitator_add, name="facilitator_add"),
    path("groups/<int:group_id>/facilitators/<int:user_id>/remove/", views.facilitator_remove, name="facilitator_remove"),
]
