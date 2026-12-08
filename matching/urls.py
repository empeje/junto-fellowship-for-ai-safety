from django.urls import path

from . import views

app_name = "matching"
urlpatterns = [
    path("<int:cohort_id>/availability/", views.availability, name="availability"),
    path("<int:cohort_id>/", views.organizer, name="organizer"),
    path("<int:cohort_id>/confirm/", views.confirm, name="confirm"),
]
