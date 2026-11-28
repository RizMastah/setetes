"""Urgent-request matching.

Matching finds donors who:

1. consented to notifications,
2. have a blood type that can **give to** the requested type,
3. are eligible to donate today,
4. have not received an urgent notification within the cooldown window,
5. live in the unit's city — or, if fewer than ``urgent_min_matches`` donors
   qualify there, in a neighboring city as well.

The selection rules are pure functions (``is_rate_limited``,
``select_with_widening``) so they can be tested without a database;
``find_matches`` feeds them from the ORM.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db.models import Exists, OuterRef, Prefetch
from django.utils import timezone

from accounts.models import DonorProfile
from core.blood import donor_types_for
from donations.eligibility import DonationRecord, DonorSnapshot, check_eligibility
from donations.models import Donation
from notifications.models import Notification
from units.models import DonationPolicy

from .models import RequestResponse, UrgentRequest

# --- pure rules ------------------------------------------------------------


def is_rate_limited(last_notified_at: datetime | None, now: datetime, cooldown_days: int) -> bool:
    """True if a donor was notified less than ``cooldown_days`` ago."""
    if last_notified_at is None or cooldown_days <= 0:
        return False
    return now - last_notified_at < timedelta(days=cooldown_days)


def select_with_widening[T](tiers: Sequence[Sequence[T]], min_matches: int) -> tuple[list[T], int]:
    """Take candidates tier by tier until at least ``min_matches`` are selected.

    Returns the selected candidates and how many tiers were used. Tier 0 is
    always used; later tiers are added only while the total is below the
    minimum.
    """
    selected: list[T] = []
    used = 0
    for tier in tiers:
        if used > 0 and len(selected) >= min_matches:
            break
        selected.extend(tier)
        used += 1
    return selected, used


# --- ORM -------------------------------------------------------------------


@dataclass(frozen=True)
class MatchResult:
    donors: list[DonorProfile]
    widened: bool


def _eligible(donors, policy, today, component) -> list[DonorProfile]:
    result = []
    for donor in donors:
        snapshot = DonorSnapshot(donor.birth_date, float(donor.weight_kg))
        history = [
            DonationRecord(d.date, d.outcome, d.component, d.deferral_until) for d in donor.donations.all()
        ]
        if check_eligibility(snapshot, history, policy, today, component).eligible:
            result.append(donor)
    return result


def candidate_queryset(request: UrgentRequest, now: datetime, cooldown_days: int):
    recent_urgent = Notification.objects.filter(
        user_id=OuterRef("user_id"),
        type=Notification.Type.URGENT_REQUEST,
        created_at__gte=now - timedelta(days=cooldown_days),
    )
    already_responded = RequestResponse.objects.filter(request=request, donor_id=OuterRef("pk"))
    qs = (
        DonorProfile.objects.filter(
            consent_notifications=True,
            user__is_active=True,
            blood_type__in=donor_types_for(request.blood_type),
        )
        .exclude(Exists(already_responded))
        .select_related("user")
        .prefetch_related(
            Prefetch(
                "donations",
                queryset=Donation.objects.only("donor_id", "date", "outcome", "component", "deferral_until"),
            )
        )
    )
    if cooldown_days > 0:
        qs = qs.exclude(Exists(recent_urgent))
    return qs


def find_matches(request: UrgentRequest, now: datetime | None = None) -> MatchResult:
    now = now or timezone.now()
    today = timezone.localdate(now)
    policy_obj = DonationPolicy.get_solo()
    policy = policy_obj.to_policy()
    base = candidate_queryset(request, now, policy_obj.urgent_cooldown_days)

    city = request.unit.region.city
    tiers_regions = [[city.pk], list(city.neighbors.values_list("pk", flat=True))]

    tiers: list[list[DonorProfile]] = []
    for region_ids in tiers_regions:
        # Fetch the next tier lazily: only when the previous tiers fall short.
        if tiers and sum(len(t) for t in tiers) >= policy_obj.urgent_min_matches:
            break
        donors = base.filter(region__parent__parent_id__in=region_ids) if region_ids else base.none()
        tiers.append(_eligible(donors, policy, today, request.component))

    selected, used = select_with_widening(tiers, policy_obj.urgent_min_matches)
    return MatchResult(donors=selected, widened=used > 1)
