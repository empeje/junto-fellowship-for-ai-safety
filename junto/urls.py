from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, re_path

from . import public_site


urlpatterns = [
    path("", public_site.home, name="home"),
    path("favicon.svg", public_site.public_file, {"name": "favicon.svg"}, name="favicon"),
    path("handbook/", public_site.public_file, {"name": "handbook/index.html"}, name="handbook"),
    re_path(r"^(?P<name>handbook/(?:index|[0-9]{2}-[a-z-]+)\.html)$", public_site.public_file),
    re_path(r"^(?P<name>handbook/comics/[0-9]{2}-[a-z-]+\.svg)$", public_site.public_file),
    path("handoff/", public_site.public_file, {"name": "handoff/index.html"}, name="handoff"),
    re_path(r"^(?P<name>handoff/handoff\.(?:css|js))$", public_site.public_file),
    path("app/login/", auth_views.LoginView.as_view(), name="login"),
    path("app/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("app/admin/", admin.site.urls),
    path("app/", include("core.urls")),
    path("app/weekly/", include("weekly.urls")),
    path("app/matching/", include("matching.urls")),
    path("app/library/", include("library.urls")),
    path("", include("ops.urls")),
]
