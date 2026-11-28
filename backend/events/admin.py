from django.contrib import admin, messages

from core.admin_mixins import UnitScopedAdmin
from core.exceptions import DomainError

from . import services
from .models import Booking, DonationEvent, EventSlot


class EventSlotInline(admin.TabularInline):
    model = EventSlot
    extra = 1
    fields = ("start_time", "capacity", "booked_count")
    readonly_fields = ("booked_count",)


@admin.register(DonationEvent)
class DonationEventAdmin(UnitScopedAdmin, admin.ModelAdmin):
    list_display = ("title", "unit", "date", "start_time", "end_time", "status", "location_name")
    list_filter = ("status", "date", "unit")
    search_fields = ("title", "location_name")
    date_hierarchy = "date"
    autocomplete_fields = ("region",)
    inlines = [EventSlotInline]
    actions = ["publish", "cancel", "complete"]

    @admin.action(description="Publikasikan acara terpilih")
    def publish(self, request, queryset):
        n = queryset.filter(status=DonationEvent.Status.DRAFT).update(status=DonationEvent.Status.PUBLISHED)
        self.message_user(request, f"{n} acara dipublikasikan.")

    @admin.action(description="Batalkan acara terpilih")
    def cancel(self, request, queryset):
        n = queryset.exclude(status=DonationEvent.Status.COMPLETED).update(
            status=DonationEvent.Status.CANCELLED
        )
        self.message_user(request, f"{n} acara dibatalkan.")

    @admin.action(description="Tandai selesai")
    def complete(self, request, queryset):
        n = queryset.filter(status=DonationEvent.Status.PUBLISHED).update(
            status=DonationEvent.Status.COMPLETED
        )
        self.message_user(request, f"{n} acara ditandai selesai.")


@admin.register(Booking)
class BookingAdmin(UnitScopedAdmin, admin.ModelAdmin):
    unit_field = "event__unit"
    list_display = ("donor", "donor_blood_type", "event", "slot_time", "status", "checked_in_at")
    list_filter = ("status", "event__date", "donor__blood_type", "event__unit")
    search_fields = ("donor__full_name",)
    list_select_related = ("donor", "event", "slot")
    readonly_fields = (
        "donor",
        "slot",
        "event",
        "created_at",
        "checked_in_at",
        "cancelled_at",
        "reminder_sent_at",
    )
    actions = ["check_in", "mark_no_show"]

    def has_add_permission(self, request):
        return False  # bookings go through the API so capacity rules apply

    @admin.display(description="Gol. darah", ordering="donor__blood_type")
    def donor_blood_type(self, obj):
        return obj.donor.get_blood_type_display()

    @admin.display(description="Slot", ordering="slot__start_time")
    def slot_time(self, obj):
        return obj.slot.start_time.strftime("%H:%M")

    def _apply(self, request, queryset, fn, label):
        done, skipped = 0, 0
        for booking in queryset:
            try:
                fn(booking)
                done += 1
            except DomainError:
                skipped += 1
        self.message_user(request, f"{done} booking {label}.")
        if skipped:
            self.message_user(request, f"{skipped} dilewati (status tidak sesuai).", level=messages.WARNING)

    @admin.action(description="Check-in booking terpilih")
    def check_in(self, request, queryset):
        self._apply(request, queryset, services.check_in, "di-check-in")

    @admin.action(description="Tandai tidak hadir")
    def mark_no_show(self, request, queryset):
        self._apply(request, queryset, services.mark_no_show, "ditandai tidak hadir")
