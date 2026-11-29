"""Keep a public demo instance looking alive.

A demo deployed once goes stale: events slide into the past, stock stops
changing and the "waiting" demo donor becomes eligible. ``refresh_demo_data``
runs from the scheduled-jobs workflow once a day and puts everything back in
shape. It only does anything when ``DEMO_MODE`` is on (the ``SEED_DEMO``
environment variable of the demo deployment), so a real instance is never
touched. Every step is idempotent: running it twice in a row changes nothing
important.
"""

import random
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from accounts.models import DonorProfile
from donations.models import Donation
from donations.services import refresh_next_eligible_date
from events.models import Booking, DonationEvent, EventSlot
from requests_app.models import UrgentRequest
from stock.models import StockLevel, StockLevelHistory
from units.models import BloodUnit

BLOOD_TYPES = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
COMPONENTS = ["WB", "PRC", "TC", "FFP"]

# Which combinations sit in which band. The default view of the public board is
# "sel darah merah" (PRC), so it shows all three statuses: Aman, Menipis, Kritis.
CRITICAL_COMBOS = {("O-", "PRC"), ("AB-", "TC"), ("B-", "PRC")}
LOW_COMBOS = {("A-", "PRC"), ("AB+", "PRC"), ("A-", "WB"), ("O+", "TC"), ("AB+", "FFP"), ("B-", "TC")}

# This unit's board is always about 30 hours old, so the "data lama" notice stays demonstrable.
STALE_DEMO_CITY = "Kota Jakarta Selatan"
STALE_AGE = timedelta(hours=30)

MIN_UPCOMING_PER_UNIT = 3
HORIZON_DAYS = 45
HISTORY_KEEP_DAYS = 120

DEMO_DONORS = {
    # email: days before today of each past donation (newest first), as in seed_demo
    "donor@setetes.test": [75, 170, 290],  # already eligible
    "donor.tunggu@setetes.test": [18, 130],  # still has to wait
}
HOME_CITY = "Kota Tangerang Selatan"


def stock_band(blood_type: str, component: str, *, low: int = 10, critical: int = 4) -> tuple[int, int]:
    """The (min, max) bags a level may take so it keeps its demo status."""
    if (blood_type, component) in CRITICAL_COMBOS:
        return 0, critical - 1
    if (blood_type, component) in LOW_COMBOS:
        return critical + 2, low
    base = 60 if blood_type in ("O+", "B+", "A+") else 25
    return base // 2, base


def refresh_demo_data(*, now=None, rng: random.Random | None = None) -> int:
    """Refresh events, stock, demo donors and the urgent request; return how many things changed."""
    if not settings.DEMO_MODE:
        return 0
    now = now or timezone.now()
    today = timezone.localtime(now).date()
    rng = rng or random.Random(today.toordinal())
    with transaction.atomic():
        changed = _roll_events(today, rng)
        changed += _refresh_stock(now, rng)
        changed += _pin_demo_donors(today)
        changed += _ensure_open_request(now)
        _prune_history(now)
    return changed


# --- events ------------------------------------------------------------------


def _roll_events(today, rng) -> int:
    """Close events that already happened and open new ones so each unit has some upcoming."""
    expired = DonationEvent.objects.filter(status=DonationEvent.Status.PUBLISHED, date__lt=today)
    expired_ids = list(expired.values_list("pk", flat=True))
    # Nobody checked these bookings in, and no staff is going to: close them as no-shows.
    Booking.objects.filter(event_id__in=expired_ids, status__in=Booking.ACTIVE_STATUSES).update(
        status=Booking.Status.NO_SHOW
    )
    expired.update(status=DonationEvent.Status.COMPLETED)
    changed = len(expired_ids)

    for unit in BloodUnit.objects.select_related("region"):
        upcoming = list(
            DonationEvent.objects.filter(
                unit=unit, status=DonationEvent.Status.PUBLISHED, date__gte=today
            ).order_by("date")
        )
        past = DonationEvent.objects.filter(unit=unit, status=DonationEvent.Status.COMPLETED)
        templates = list(past.order_by("-date")[:8])
        if not templates:
            continue
        last_date = upcoming[-1].date if upcoming else today
        used_titles = {e.title for e in upcoming}
        # Prefer a venue that is not already on the calendar.
        templates.sort(key=lambda e: e.title in used_titles)
        for template in templates:
            if len(upcoming) >= MIN_UPCOMING_PER_UNIT:
                break
            new_date = last_date + timedelta(days=rng.randint(4, 9))
            if new_date > today + timedelta(days=HORIZON_DAYS):
                break
            _clone_event(template, new_date, rng)
            upcoming.append(template)
            used_titles.add(template.title)
            last_date = new_date
            changed += 1
    return changed


def _clone_event(template: DonationEvent, date, rng) -> DonationEvent:
    event = DonationEvent.objects.create(
        unit=template.unit,
        title=template.title,
        location_name=template.location_name,
        address=template.address,
        region=template.region,
        date=date,
        start_time=template.start_time,
        end_time=template.end_time,
        status=DonationEvent.Status.PUBLISHED,
        map_url=template.map_url,
    )
    slots = [
        EventSlot.objects.create(event=event, start_time=s.start_time, capacity=s.capacity)
        for s in template.slots.all()
    ]
    _fill_slots(event, slots, rng)
    return event


def _fill_slots(event: DonationEvent, slots: list[EventSlot], rng) -> None:
    """Book some fictional donors from the unit's city so the slots do not all look empty."""
    pool = list(
        DonorProfile.objects.filter(region__parent__parent_id=event.unit.region_id)
        .exclude(user__email__in=DEMO_DONORS)
        .values_list("pk", flat=True)[:200]
    )
    rng.shuffle(pool)
    donors = iter(pool)
    bookings = []
    for slot in slots:
        count = 0
        for _ in range(rng.randint(0, max(slot.capacity - 2, 0))):
            donor_id = next(donors, None)
            if donor_id is None:
                break
            bookings.append(Booking(donor_id=donor_id, slot=slot, event=event))
            count += 1
        if count:
            EventSlot.objects.filter(pk=slot.pk).update(booked_count=count)
    Booking.objects.bulk_create(bookings)


# --- stock -------------------------------------------------------------------


def _refresh_stock(now, rng) -> int:
    """Move every level a few bags, staying inside its demo band, and log the change."""
    units = {u.pk: u for u in BloodUnit.objects.select_related("region")}
    levels = list(StockLevel.objects.all())
    seen = {(lvl.unit_id, lvl.blood_type, lvl.component) for lvl in levels}
    created = [
        StockLevel(unit_id=pk, blood_type=bt, component=comp, quantity=0)
        for pk in units
        for bt in BLOOD_TYPES
        for comp in COMPONENTS
        if (pk, bt, comp) not in seen
    ]

    def stamp_for(level: StockLevel):
        return now - STALE_AGE if units[level.unit_id].region.name == STALE_DEMO_CITY else now

    history = []
    for level in [*levels, *created]:
        unit = units[level.unit_id]
        lo, hi = stock_band(
            level.blood_type,
            level.component,
            low=unit.stock_low_threshold,
            critical=unit.stock_critical_threshold,
        )
        level.quantity = min(max(level.quantity + rng.randint(-3, 3), lo), hi)
        level.updated_at = stamp_for(level)
        history.append(
            StockLevelHistory(
                unit_id=level.unit_id,
                blood_type=level.blood_type,
                component=level.component,
                quantity=level.quantity,
                recorded_at=level.updated_at,
            )
        )
    # bulk_update keeps the updated_at we set (a plain save() would stamp "now").
    StockLevel.objects.bulk_update(levels, ["quantity", "updated_at"], batch_size=500)
    StockLevel.objects.bulk_create(created)
    for level in created:  # bulk_create stamps "now" on updated_at
        StockLevel.objects.filter(
            unit_id=level.unit_id, blood_type=level.blood_type, component=level.component
        ).update(updated_at=level.updated_at)
    StockLevelHistory.objects.bulk_create(history, batch_size=1000)
    return len(levels) + len(created)


def _prune_history(now) -> None:
    StockLevelHistory.objects.filter(recorded_at__lt=now - timedelta(days=HISTORY_KEEP_DAYS)).delete()


# --- demo accounts and the urgent request -------------------------------------


def _pin_demo_donors(today) -> int:
    """Keep the two demo donors in their story: one can donate now, one still has to wait."""
    changed = 0
    for email, days_ago in DEMO_DONORS.items():
        donor = DonorProfile.objects.filter(user__email=email).first()
        if donor is None:
            continue
        donations = list(Donation.objects.filter(donor=donor).order_by("-date", "-pk"))
        if len(donations) != len(days_ago):  # staff recorded a real donation: leave the story alone
            continue
        for donation, offset in zip(donations, days_ago, strict=True):
            target = today - timedelta(days=offset)
            if donation.date != target:
                Donation.objects.filter(pk=donation.pk).update(date=target)
                changed += 1
        refresh_next_eligible_date(donor)
    return changed


def _ensure_open_request(now) -> int:
    """There is always one open urgent request at the home unit, with a few days left."""
    unit = BloodUnit.objects.filter(region__name=HOME_CITY).first()
    if unit is None or UrgentRequest.objects.filter(unit=unit, status=UrgentRequest.Status.OPEN).exists():
        return 0
    UrgentRequest.objects.create(
        unit=unit,
        blood_type="O+",
        component="PRC",
        bags_needed=3,
        deadline=now + timedelta(days=3),
    )
    return 1
