from django.db import transaction
from django.db.models import F

from events.models import Booking, EventSlot

from .models import User


@transaction.atomic
def delete_account(user: User) -> None:
    """Delete a user and their personal data.

    Active bookings release their seat first so slot counters stay correct.
    Donation rows survive with ``donor = NULL`` as anonymized statistics.
    """
    profile = getattr(user, "donor_profile", None)
    if profile is not None:
        active = profile.bookings.select_for_update().filter(status__in=Booking.ACTIVE_STATUSES)
        for booking in active:
            EventSlot.objects.filter(pk=booking.slot_id).update(booked_count=F("booked_count") - 1)
    user.delete()
