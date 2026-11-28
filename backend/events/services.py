"""Booking rules. All slot counter changes happen under ``select_for_update``."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import DonorProfile
from core.exceptions import DomainError
from units.models import DonationPolicy

from .models import Booking, DonationEvent, EventSlot


def _notify_booking_confirmed(booking_id: int) -> None:
    from notifications.tasks import send_booking_confirmation

    send_booking_confirmation.delay(booking_id)


def book_slot(donor: DonorProfile, slot_id: int, now=None) -> Booking:
    """Book ``slot_id`` for ``donor``.

    Raises ``DomainError`` with code ``slot_full``, ``not_eligible``,
    ``already_booked``, ``event_not_open`` or ``slot_started``.
    """
    from donations.services import eligibility_for

    now = now or timezone.now()
    with transaction.atomic():
        try:
            slot = EventSlot.objects.select_for_update().select_related("event").get(pk=slot_id)
        except EventSlot.DoesNotExist as exc:
            raise DomainError("slot_not_found", "Slot tidak ditemukan.", status_code=404) from exc
        event = slot.event

        if event.status != DonationEvent.Status.PUBLISHED:
            raise DomainError("event_not_open", "Acara ini tidak sedang membuka pendaftaran.")
        if slot.starts_at <= now:
            raise DomainError("slot_started", "Slot ini sudah dimulai atau lewat.")

        result = eligibility_for(donor, on=event.date)
        if not result.eligible:
            raise DomainError(
                "not_eligible",
                "Kamu belum bisa donor pada tanggal acara ini.",
                details={
                    "reasons": list(result.reasons),
                    "next_eligible_date": result.next_eligible_date.isoformat()
                    if result.next_eligible_date
                    else None,
                },
            )

        if Booking.objects.filter(donor=donor, event=event, status__in=Booking.ACTIVE_STATUSES).exists():
            raise DomainError(
                "already_booked", "Kamu sudah punya booking aktif di acara ini.", status_code=409
            )

        if slot.booked_count >= slot.capacity:
            raise DomainError("slot_full", "Slot ini sudah penuh.", status_code=409)

        try:
            with transaction.atomic():
                EventSlot.objects.filter(pk=slot.pk).update(booked_count=F("booked_count") + 1)
                booking = Booking.objects.create(donor=donor, slot=slot, event=event)
        except IntegrityError as exc:
            # The database constraints are the last line of defence.
            raise DomainError("slot_full", "Slot ini sudah penuh.", status_code=409) from exc

        transaction.on_commit(lambda: _notify_booking_confirmed(booking.pk))
    return booking


def cancel_booking(booking: Booking, now=None, *, enforce_cutoff: bool = True) -> Booking:
    """Cancel a booking and free its seat.

    Donors may cancel until ``cancellation_cutoff_hours`` before the slot.
    """
    now = now or timezone.now()
    with transaction.atomic():
        booking = Booking.objects.select_for_update().select_related("slot__event").get(pk=booking.pk)
        if booking.status != Booking.Status.BOOKED:
            raise DomainError("not_cancellable", "Booking ini tidak bisa dibatalkan.")
        if enforce_cutoff:
            cutoff = timedelta(hours=DonationPolicy.get_solo().cancellation_cutoff_hours)
            if now > booking.slot.starts_at - cutoff:
                raise DomainError(
                    "cancellation_closed",
                    "Pembatalan sudah ditutup karena slot akan segera dimulai.",
                    details={"cutoff_hours": int(cutoff.total_seconds() // 3600)},
                )
        EventSlot.objects.filter(pk=booking.slot_id).update(booked_count=F("booked_count") - 1)
        booking.status = Booking.Status.CANCELLED
        booking.cancelled_at = now
        booking.save(update_fields=["status", "cancelled_at"])
    return booking


def check_in(booking: Booking, now=None) -> Booking:
    if booking.status != Booking.Status.BOOKED:
        raise DomainError("invalid_transition", "Hanya booking berstatus terdaftar yang bisa check-in.")
    booking.status = Booking.Status.CHECKED_IN
    booking.checked_in_at = now or timezone.now()
    booking.save(update_fields=["status", "checked_in_at"])
    return booking


def mark_no_show(booking: Booking) -> Booking:
    if booking.status != Booking.Status.BOOKED:
        raise DomainError(
            "invalid_transition", "Hanya booking berstatus terdaftar yang bisa ditandai tidak hadir."
        )
    booking.status = Booking.Status.NO_SHOW
    booking.save(update_fields=["status"])
    return booking
