from django.contrib import admin

from core.admin_mixins import UnitScopedAdmin
from events.models import Booking

from .models import Donation


@admin.register(Donation)
class DonationAdmin(UnitScopedAdmin, admin.ModelAdmin):
    list_display = ("date", "donor", "blood_type", "component", "volume_ml", "outcome", "unit")
    list_filter = ("outcome", "component", "date", "blood_type", "unit")
    search_fields = ("donor__full_name",)
    date_hierarchy = "date"
    autocomplete_fields = ("donor",)
    raw_id_fields = ("booking",)
    readonly_fields = ("blood_type", "recorded_by", "created_at")
    list_select_related = ("donor", "unit")

    def save_model(self, request, obj, form, change):
        if not change:
            obj.recorded_by = request.user
        if obj.donor_id and not obj.blood_type:
            obj.blood_type = obj.donor.blood_type
        super().save_model(request, obj, form, change)
        if obj.booking_id and obj.outcome == Donation.Outcome.COMPLETED:
            Booking.objects.filter(pk=obj.booking_id).update(status=Booking.Status.DONATED)
