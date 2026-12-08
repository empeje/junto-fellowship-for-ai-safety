import re
from functools import wraps
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.html import escape
from django.utils.text import slugify
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_http_methods, require_safe

from core.models import Membership
from core.permissions import cohorts_for

from .forms import NewProjectForm, ProjectForm, ReuseForm, SharingForm
from .models import Project, ReuseNote, handoff_fields, sharing_fields


def library_access(view):
    @login_required
    @never_cache
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if not cohorts_for(request.user).exists():
            raise PermissionDenied("The project library is open to Junto workspace members.")
        return view(request, *args, **kwargs)

    return guarded


def visible_projects(user):
    return Project.objects.filter(Q(author=user) | Q(shared_at__isnull=False))


def owned_project(user, project_id):
    return get_object_or_404(Project.objects.select_for_update(), pk=project_id, author=user)


@library_access
@require_safe
def index(request):
    only_mine = request.GET.get("mine") == "1"
    search = request.GET.get("q", "").strip()[:200]
    projects = Project.objects.filter(author=request.user) if only_mine else Project.objects.filter(shared_at__isnull=False)
    if search:
        projects = projects.filter(
            Q(title__icontains=search) | Q(audience__icontains=search) | Q(outcome__icontains=search)
        )
    projects = projects.select_related("cohort").annotate(reuse_count=Count("reuse_notes"))
    order_field = "-updated_at" if only_mine else "-shared_at"
    projects = projects.order_by(order_field, "-pk")
    page = Paginator(projects, 15).get_page(request.GET.get("page"))
    return render(request, "library/index.html", {
        "page": page,
        "only_mine": only_mine,
        "search": search,
        "can_create": Membership.objects.filter(user=request.user, is_active=True).exists(),
    })


@library_access
@require_http_methods(["GET", "POST"])
def create(request):
    if not Membership.objects.filter(user=request.user, is_active=True).exists():
        raise PermissionDenied("An active cohort membership is needed to create a handoff.")
    form = NewProjectForm(request.POST if request.method == "POST" else None, author=request.user)
    if request.method == "POST" and form.is_valid():
        project = form.save(commit=False)
        project.author = request.user
        project.cohort = form.cleaned_data["cohort"]
        project.save()
        messages.success(request, "Private handoff saved.")
        return redirect("library:detail", project_id=project.pk)
    return render(request, "library/editor.html", {"form": form})


@library_access
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit(request, project_id):
    project = owned_project(request.user, project_id)
    form = ProjectForm(request.POST if request.method == "POST" else None, instance=project)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Handoff updated.")
        return redirect("library:detail", project_id=project.pk)
    return render(request, "library/editor.html", {"form": form, "project": project})


def render_detail(request, project, *, reuse_form=None, sharing_form=None):
    owner = project.author_id == request.user.pk
    existing_note = None if owner else project.reuse_notes.filter(author=request.user).first()
    sections = [(name, label, getattr(project, name)) for name, label in handoff_fields.items() if getattr(project, name)]
    return render(request, "library/detail.html", {
        "project": project,
        "sections": sections,
        "owner": owner,
        "missing_sharing_fields": [handoff_fields[name] for name in sharing_fields if not getattr(project, name).strip()],
        "sharing_form": SharingForm() if sharing_form is None else sharing_form,
        "reuse_form": ReuseForm(instance=existing_note) if reuse_form is None else reuse_form,
        "existing_note": existing_note,
        "reuse_count": project.reuse_notes.count(),
        "reuse_notes": project.reuse_notes.all() if owner else (),
    })


@library_access
@require_safe
def detail(request, project_id):
    project = get_object_or_404(visible_projects(request.user).select_related("cohort"), pk=project_id)
    return render_detail(request, project)


@library_access
@require_POST
@transaction.atomic
def share(request, project_id):
    project = owned_project(request.user, project_id)
    if project.shared_at is not None:
        return redirect("library:detail", project_id=project.pk)
    form = SharingForm(request.POST)
    if not form.is_valid():
        return render_detail(request, project, sharing_form=form)
    if any(not getattr(project, field).strip() for field in sharing_fields):
        messages.error(request, "Complete the handoff details before sharing it.")
    else:
        project.shared_at = timezone.now()
        project.save(update_fields=("shared_at",))
        messages.success(request, "Handoff shared with the Junto workspace.")
    return redirect("library:detail", project_id=project.pk)


@library_access
@require_POST
@transaction.atomic
def withdraw(request, project_id):
    project = owned_project(request.user, project_id)
    project.shared_at = None
    project.save(update_fields=("shared_at",))
    messages.success(request, "Handoff is private.")
    return redirect("library:detail", project_id=project.pk)


@library_access
@require_POST
@transaction.atomic
def reuse(request, project_id):
    project = get_object_or_404(Project.objects.select_for_update(), pk=project_id, shared_at__isnull=False)
    if project.author_id == request.user.pk:
        raise Http404
    form = ReuseForm(request.POST)
    if not form.is_valid():
        return render_detail(request, project, reuse_form=form)
    ReuseNote.objects.update_or_create(project=project, author=request.user, defaults=form.cleaned_data)
    messages.success(request, "Reuse note saved.")
    return redirect("library:detail", project_id=project.pk)


@library_access
@require_POST
def remove_reuse(request, project_id):
    note = get_object_or_404(ReuseNote, project_id=project_id, author=request.user)
    was_shared = note.project.shared_at is not None
    note.delete()
    messages.success(request, "Reuse note removed.")
    if was_shared:
        return redirect("library:detail", project_id=project_id)
    return redirect("library:index")


def markdown_text(value):
    return re.sub(r"([\\`*_{}\[\]()#+!|~])", r"\\\1", escape(value))


@library_access
@require_safe
def download(request, project_id):
    project = get_object_or_404(visible_projects(request.user), pk=project_id)
    blocks = [f"# {markdown_text(project.title)}"]
    for field, label in handoff_fields.items():
        value = getattr(project, field)
        if value:
            content = markdown_text(value)
            if field == "artifact" and project.artifact_link:
                url = quote(project.artifact_link, safe=":/?#[]@!$&'()*+,;=%-._~")
                content = f"<{escape(url)}>"
            blocks.append(f"## {label}\n\n{content}")
    filename = (slugify(project.title)[:72] or "project-handoff") + ".md"
    return HttpResponse(
        "\n\n".join(blocks) + "\n", content_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
