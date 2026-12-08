from django.urls import path

from . import views


app_name = "weekly"
urlpatterns = [
    path("groups/<int:group_id>/", views.group_sessions, name="group_sessions"),
    path("groups/<int:group_id>/generate/", views.generate, name="generate"),
    path("groups/<int:group_id>/weeks/<int:week>/", views.session_detail, name="session_detail"),
    path("groups/<int:group_id>/weeks/<int:week>/edit/", views.edit_session, name="edit_session"),
    path("groups/<int:group_id>/weeks/<int:week>/commitment/", views.save_commitment, name="save_commitment"),
    path("groups/<int:group_id>/weeks/<int:week>/check-in/", views.save_check_in, name="save_check_in"),
]
