"""Glue between Django models and the pure eligibility engine."""

from datetime import date

from django.db import transaction
from django.utils import timezone

from accounts.models import DonorProfile
from core.exceptions import DomainError
from events.models import Booking
from units.models import DonationPolicy

from .eligibility import DonationRecord, DonorSnapshot, EligibilityResult, check_eligibility
from .models import Donation


def donor_history(donor: DonorProfile) -> list[DonationRecord]:
    return [
        DonationRecord(
            date=d.date,
            outcome=d.outcome,
            component=d.component,
            deferral_until=d.deferral_until,
        )
        for d in donor.donations.all().only("date", "outcome", "component", "deferral_until")
    ]


def eligibility_for(
    donor: DonorProfile, on: date | None = None, component: str = "WB", policy=None
) -> EligibilityResult:
    on = on or timezone.localdate()
    policy = policy or DonationPolicy.get_solo().to_policy()
    snapshot = DonorSnapshot(
        birth_date=donor.birth_date,
        weight_kg=float(donor.weight_kg) if donor.weight_kg is not None else None,
    )
    return check_eligibility(snapshot, donor_history(donor), policy, on, component)


def refresh_next_eligible_date(donor: DonorProfile) -> None:
    """Recompute and cache ``donor.next_eligible_date``."""
    result = eligibility_for(donor)
    DonorProfile.objects.filter(pk=donor.pk).update(next_eligible_date=result.next_eligible_date)
    donor.next_eligible_date = result.next_eligible_date


@transaction.atomic
def record_donation(*, recorded_by, unit, donor: DonorProfile, **fields) -> Donation:
    """Record a donation and update the donor's booking and eligibility.

    If ``booking`` is given, it must belong to ``donor`` and to an event of
    ``unit``; its status becomes ``donated`` (or ``checked_in`` stays for a
    deferral so staff can see they attended).
    """
    booking: Booking | None = fields.get("booking")
    if booking is not None:
        if booking.donor_id != donor.pk or booking.event.unit_id != unit.pk:
            raise DomainError("booking_mismatch", "Booking tidak cocok dengan pendonor atau unit ini.")
        fields.setdefault("event", booking.event)
        fields.setdefault("date", booking.event.date)

    donation = Donation.objects.create(
        recorded_by=recorded_by,
        unit=unit,
        donor=donor,
        blood_type=donor.blood_type,
        **fields,
    )
    if booking is not None:
        booking.status = Booking.Status.DONATED
        booking.checked_in_at = booking.checked_in_at or timezone.now()
        booking.save(update_fields=["status", "checked_in_at"])
    # next_eligible_date is refreshed by the post_save signal.
    return donation
