from django.urls import path

from . import views

app_name = "library"
urlpatterns = [
    path("", views.index, name="index"),
    path("new/", views.create, name="create"),
    path("<int:project_id>/", views.detail, name="detail"),
    path("<int:project_id>/edit/", views.edit, name="edit"),
    path("<int:project_id>/share/", views.share, name="share"),
    path("<int:project_id>/withdraw/", views.withdraw, name="withdraw"),
    path("<int:project_id>/reuse/", views.reuse, name="reuse"),
    path("<int:project_id>/reuse/remove/", views.remove_reuse, name="remove_reuse"),
    path("<int:project_id>/download/", views.download, name="download"),
]
