from datetime import datetime

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.formats import date_format


class DonationEvent(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Dipublikasikan"
        COMPLETED = "completed", "Selesai"
        CANCELLED = "cancelled", "Dibatalkan"

    unit = models.ForeignKey("units.BloodUnit", on_delete=models.CASCADE, related_name="events")
    title = models.CharField(max_length=150)
    location_name = models.CharField(max_length=150)
    address = models.CharField(max_length=255)
    region = models.ForeignKey("regions.Region", on_delete=models.PROTECT, related_name="events")
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    map_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "acara donor"
        verbose_name_plural = "acara donor"
        ordering = ["date", "start_time"]
        constraints = [
            models.CheckConstraint(name="event_end_after_start", condition=Q(end_time__gt=F("start_time"))),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({date_format(self.date, 'j M Y')})"


class EventSlot(models.Model):
    event = models.ForeignKey(DonationEvent, on_delete=models.CASCADE, related_name="slots")
    start_time = models.TimeField()
    capacity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    # Number of non-cancelled bookings. Kept in sync under select_for_update and
    # bounded by a database check so the slot can never be overbooked.
    booked_count = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        verbose_name = "slot waktu"
        verbose_name_plural = "slot waktu"
        ordering = ["event", "start_time"]
        constraints = [
            models.CheckConstraint(name="slot_capacity_positive", condition=Q(capacity__gte=1)),
            models.CheckConstraint(
                name="slot_not_overbooked",
                condition=Q(booked_count__gte=0) & Q(booked_count__lte=F("capacity")),
            ),
            models.UniqueConstraint(fields=["event", "start_time"], name="slot_unique_start_per_event"),
        ]

    def __str__(self) -> str:
        return f"{self.event.title} {self.start_time:%H:%M}"

    @property
    def remaining(self) -> int:
        return max(self.capacity - self.booked_count, 0)

    @property
    def starts_at(self) -> datetime:
        return timezone.make_aware(datetime.combine(self.event.date, self.start_time))


class Booking(models.Model):
    class Status(models.TextChoices):
        BOOKED = "booked", "Terdaftar"
        CHECKED_IN = "checked_in", "Sudah hadir"
        DONATED = "donated", "Sudah donor"
        NO_SHOW = "no_show", "Tidak hadir"
        CANCELLED = "cancelled", "Dibatalkan"

    ACTIVE_STATUSES = (Status.BOOKED, Status.CHECKED_IN)

    donor = models.ForeignKey("accounts.DonorProfile", on_delete=models.CASCADE, related_name="bookings")
    slot = models.ForeignKey(EventSlot, on_delete=models.CASCADE, related_name="bookings")
    # Denormalized from slot.event so the database can enforce one active booking per event.
    event = models.ForeignKey(DonationEvent, on_delete=models.CASCADE, related_name="bookings")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.BOOKED)
    created_at = models.DateTimeField(auto_now_add=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "booking"
        verbose_name_plural = "booking"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["donor", "event"],
                condition=Q(status__in=["booked", "checked_in"]),
                name="booking_one_active_per_event",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.donor} → {self.slot}"
