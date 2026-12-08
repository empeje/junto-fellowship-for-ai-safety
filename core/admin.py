from django.contrib import admin

from .models import Cohort, Group, Membership


class PlatformModelAdmin(admin.ModelAdmin):
    def _is_platform_admin(self, request, obj=None):
        return request.user.is_superuser

    has_module_permission = _is_platform_admin
    has_view_permission = _is_platform_admin
    has_add_permission = _is_platform_admin
    has_change_permission = _is_platform_admin
    has_delete_permission = _is_platform_admin


@admin.register(Cohort)
class CohortAdmin(PlatformModelAdmin):
    list_display = ("name", "start_date", "status")
    list_filter = ("status",)
    search_fields = ("name",)
    filter_horizontal = ("organizers",)


@admin.register(Group)
class GroupAdmin(PlatformModelAdmin):
    list_display = ("name", "cohort", "weekday", "start_time", "timezone")
    list_filter = ("cohort",)
    search_fields = ("name", "cohort__name")
    filter_horizontal = ("facilitators",)

    def get_readonly_fields(self, request, obj=None):
        return ("cohort",) if obj else ()


@admin.register(Membership)
class MembershipAdmin(PlatformModelAdmin):
    list_display = ("user", "cohort", "group", "is_active")
    list_filter = ("cohort", "is_active")
    search_fields = ("user__username", "user__first_name", "user__last_name")
    list_select_related = ("user", "cohort", "group")

    def get_readonly_fields(self, request, obj=None):
        return ("cohort", "user") if obj else ()

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        obj.revoke_facilitations_if_paused()
