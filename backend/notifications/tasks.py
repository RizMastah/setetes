from datetime import timedelta

from celery import shared_task
from django.db.models import Exists, OuterRef
from django.utils import timezone
from django.utils.formats import date_format

from accounts.models import DonorProfile
from events.models import Booking

from .models import Notification
from .services import notify


def _booking_payload(booking: Booking) -> dict:
    event = booking.event
    return {
        "booking_id": booking.pk,
        "event_id": event.pk,
        "event_title": event.title,
        "location": event.location_name,
        "address": event.address,
        "unit": event.unit.name,
        "date": event.date.isoformat(),
        "date_display": date_format(event.date, "l, j F Y"),
        "time": booking.slot.start_time.strftime("%H:%M"),
        "donor_name": booking.donor.full_name,
    }


@shared_task
def send_booking_confirmation(booking_id: int) -> None:
    booking = Booking.objects.select_related("donor__user", "slot", "event__unit").get(pk=booking_id)
    notify(booking.donor.user, Notification.Type.BOOKING_CONFIRMED, _booking_payload(booking))


@shared_task
def send_booking_reminders(now=None) -> int:
    """Hourly: remind donors whose slot starts in the next 24 hours."""
    now = now or timezone.now()
    horizon = now + timedelta(hours=24)
    candidates = Booking.objects.filter(
        status=Booking.Status.BOOKED,
        reminder_sent_at__isnull=True,
        event__date__gte=timezone.localdate(now),
        event__date__lte=timezone.localdate(horizon),
    ).select_related("donor__user", "slot__event", "event__unit")
    sent = 0
    for booking in candidates:
        if now < booking.slot.starts_at <= horizon:
            notify(booking.donor.user, Notification.Type.BOOKING_REMINDER, _booking_payload(booking))
            booking.reminder_sent_at = now
            booking.save(update_fields=["reminder_sent_at"])
            sent += 1
    return sent


@shared_task
def send_eligible_again_emails(today=None) -> int:
    """Daily: tell donors who become eligible today (only those who donated before)."""
    from donations.services import refresh_next_eligible_date

    today = today or timezone.localdate()
    already = Notification.objects.filter(
        user_id=OuterRef("user_id"),
        type=Notification.Type.ELIGIBLE_AGAIN,
        created_at__date=today,
    )
    donors = (
        DonorProfile.objects.filter(
            next_eligible_date=today,
            consent_notifications=True,
            user__is_active=True,
            donations__isnull=False,
        )
        .exclude(Exists(already))
        .select_related("user")
        .distinct()
    )
    sent = 0
    for donor in donors:
        refresh_next_eligible_date(donor)  # policy may have changed since it was cached
        if donor.next_eligible_date == today:
            notify(
                donor.user,
                Notification.Type.ELIGIBLE_AGAIN,
                {"donor_name": donor.full_name, "date": today.isoformat()},
            )
            sent += 1
    return sent
