from mimetypes import guess_type
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.urls import reverse
from django.utils.html import format_html
from django.views.decorators.http import require_safe


@require_safe
def home(request):
    landing = (settings.BASE_DIR / "index.html").read_text(encoding="utf-8")
    workspace_link = format_html('<a href="{}">Member workspace</a>', reverse("core:dashboard"))
    return HttpResponse(landing.replace("<!-- member-workspace -->", workspace_link, 1))


@require_safe
def public_file(request, name):
    # URL patterns enumerate the public portions of the checkout.
    path: Path = settings.BASE_DIR / name
    try:
        source = path.open("rb")
    except FileNotFoundError as error:
        raise Http404 from error
    return FileResponse(source, content_type=guess_type(path.name)[0] or "application/octet-stream")
