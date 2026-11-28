from django.contrib import admin
from django.utils.html import format_html_join
from django.utils.safestring import mark_safe

from core.permissions import staff_unit_id
from stock.models import StockLevel, StockLevelHistory
from stock.services import record_history

from .models import BloodUnit, DonationPolicy


class StockLevelInline(admin.TabularInline):
    model = StockLevel
    extra = 0
    fields = ("blood_type", "component", "quantity", "status_display", "updated_at", "updated_by")
    readonly_fields = ("status_display", "updated_at", "updated_by")
    ordering = ("blood_type", "component")

    @admin.display(description="Status")
    def status_display(self, obj):
        return obj.status if obj.pk else "—"


@admin.register(BloodUnit)
class BloodUnitAdmin(admin.ModelAdmin):
    list_display = ("name", "region", "phone", "stock_low_threshold", "stock_critical_threshold")
    search_fields = ("name",)
    autocomplete_fields = ("region",)
    inlines = [StockLevelInline]
    readonly_fields = ("stock_history",)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(pk=staff_unit_id(request.user))

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    @admin.display(description="Stock change history (latest 40)")
    def stock_history(self, obj):
        if not obj.pk:
            return "—"
        rows = StockLevelHistory.objects.filter(unit=obj).select_related("recorded_by")[:40]
        if not rows:
            return "Belum ada riwayat."
        body = format_html_join(
            "",
            "<tr><td>{}</td><td>{}</td><td>{}</td><td style='text-align:right'>{}</td><td>{}</td></tr>",
            (
                (
                    r.recorded_at.strftime("%Y-%m-%d %H:%M"),
                    r.blood_type,
                    r.component,
                    r.quantity,
                    r.recorded_by or "seed",
                )
                for r in rows
            ),
        )
        return mark_safe(
            "<table><thead><tr><th>Waktu</th><th>Gol.</th><th>Komponen</th><th>Kantong</th><th>Oleh</th></tr></thead>"
            f"<tbody>{body}</tbody></table>"
        )

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for obj in formset.deleted_objects:
            obj.delete()
        for obj in instances:
            if isinstance(obj, StockLevel):
                obj.updated_by = request.user
                obj.save()
                record_history(obj, user=request.user)
            else:
                obj.save()
        formset.save_m2m()


@admin.register(DonationPolicy)
class DonationPolicyAdmin(admin.ModelAdmin):
    """Singleton. Values are demo defaults; verify against current regulation."""

    list_display = (
        "__str__",
        "min_age",
        "max_age",
        "min_weight_kg",
        "interval_days",
        "max_donations_per_12_months",
    )

    def has_add_permission(self, request):
        return request.user.is_superuser and not DonationPolicy.objects.exists()

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False
