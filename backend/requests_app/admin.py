from django.contrib import admin

from core.admin_mixins import UnitScopedAdmin
from core.tasks import enqueue_on_commit

from .models import RequestResponse, UrgentRequest


class RequestResponseInline(admin.TabularInline):
    model = RequestResponse
    extra = 0
    fields = ("donor", "status", "updated_at")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(UrgentRequest)
class UrgentRequestAdmin(UnitScopedAdmin, admin.ModelAdmin):
    list_display = (
        "__str__",
        "unit",
        "blood_type",
        "component",
        "bags_needed",
        "deadline",
        "status",
        "matched_count",
    )
    list_filter = ("status", "blood_type", "component", "unit")
    readonly_fields = ("matched_count", "widened", "created_by", "created_at")
    inlines = [RequestResponseInline]
    actions = ["mark_fulfilled", "mark_cancelled"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
        if not change:
            from .tasks import notify_urgent_request

            enqueue_on_commit(notify_urgent_request, obj.pk)

    @admin.action(description="Tandai terpenuhi")
    def mark_fulfilled(self, request, queryset):
        queryset.filter(status=UrgentRequest.Status.OPEN).update(status=UrgentRequest.Status.FULFILLED)

    @admin.action(description="Batalkan")
    def mark_cancelled(self, request, queryset):
        queryset.filter(status=UrgentRequest.Status.OPEN).update(status=UrgentRequest.Status.CANCELLED)
