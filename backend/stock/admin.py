from django.contrib import admin

from core.admin_mixins import UnitScopedAdmin

from .models import StockLevel, StockLevelHistory
from .services import record_history


@admin.register(StockLevel)
class StockLevelAdmin(UnitScopedAdmin, admin.ModelAdmin):
    list_display = ("unit", "blood_type", "component", "quantity", "status", "updated_at", "updated_by")
    list_filter = ("blood_type", "component", "unit")
    list_editable = ("quantity",)
    readonly_fields = ("updated_at", "updated_by")
    list_select_related = ("unit", "updated_by")

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
        record_history(obj, user=request.user)


@admin.register(StockLevelHistory)
class StockLevelHistoryAdmin(UnitScopedAdmin, admin.ModelAdmin):
    list_display = ("recorded_at", "unit", "blood_type", "component", "quantity", "recorded_by")
    list_filter = ("blood_type", "component", "unit", "recorded_at")
    date_hierarchy = "recorded_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
