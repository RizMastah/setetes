from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from accounts.models import DonorProfile
from core.demo import MIN_UPCOMING_PER_UNIT, STALE_AGE, STALE_DEMO_CITY, refresh_demo_data, stock_band
from events.models import Booking, DonationEvent, EventSlot
from requests_app.models import UrgentRequest
from stock.models import StockLevel, StockLevelHistory
from stock.thresholds import CRITICAL, LOW, SAFE, stock_status
from units.models import BloodUnit

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo(settings):
    settings.DEMO_MODE = True
    call_command("seed_demo", donors=40, seed=1)
    return settings


def later(days):
    return timezone.now() + timedelta(days=days)


def test_does_nothing_unless_demo_mode(settings):
    settings.DEMO_MODE = False
    call_command("seed_demo", donors=20, seed=1)
    before = list(DonationEvent.objects.values_list("pk", "date", "status"))
    assert refresh_demo_data(now=later(90)) == 0
    assert list(DonationEvent.objects.values_list("pk", "date", "status")) == before


def test_seed_shows_all_three_statuses_on_the_default_component(demo):
    unit = BloodUnit.objects.get(name="UDD Demo Tangerang Selatan")
    statuses = {lvl.status for lvl in StockLevel.objects.filter(unit=unit, component="PRC")}
    assert statuses == {SAFE, LOW, CRITICAL}


def test_expired_events_are_closed_and_replaced(demo):
    now = later(60)  # a couple of months after the seed: every seeded event is in the past
    today = timezone.localtime(now).date()
    assert refresh_demo_data(now=now) > 0

    assert not DonationEvent.objects.filter(status=DonationEvent.Status.PUBLISHED, date__lt=today).exists()
    assert not Booking.objects.filter(event__date__lt=today, status__in=Booking.ACTIVE_STATUSES).exists()
    for unit in BloodUnit.objects.all():
        upcoming = DonationEvent.objects.filter(unit=unit, status="published", date__gte=today)
        assert upcoming.count() >= MIN_UPCOMING_PER_UNIT
        assert all(e.date <= today + timedelta(days=60) for e in upcoming)
    for slot in EventSlot.objects.all():
        assert 0 <= slot.booked_count <= slot.capacity
        assert slot.booked_count == slot.bookings.exclude(status="cancelled").count()


def test_running_twice_does_not_pile_up_events(demo):
    now = later(60)
    refresh_demo_data(now=now)
    events = DonationEvent.objects.count()
    refresh_demo_data(now=now)
    assert DonationEvent.objects.count() == events


def test_stock_keeps_its_bands_and_is_logged(demo):
    history = StockLevelHistory.objects.count()
    now = later(10)
    for step in range(5):
        refresh_demo_data(now=now + timedelta(days=step))
    assert StockLevelHistory.objects.count() == history + 5 * StockLevel.objects.count()
    for level in StockLevel.objects.select_related("unit"):
        lo, hi = stock_band(
            level.blood_type,
            level.component,
            low=level.unit.stock_low_threshold,
            critical=level.unit.stock_critical_threshold,
        )
        assert lo <= level.quantity <= hi
    low = StockLevel.objects.filter(unit__name="UDD Demo Tangerang Selatan", component="PRC")
    assert {stock_status(lvl.quantity, 10, 4) for lvl in low} == {SAFE, LOW, CRITICAL}


def test_one_unit_stays_stale_and_the_others_stay_fresh(demo):
    now = later(10)
    refresh_demo_data(now=now)
    stale = StockLevel.objects.filter(unit__region__name=STALE_DEMO_CITY)
    fresh = StockLevel.objects.exclude(unit__region__name=STALE_DEMO_CITY)
    assert all(abs((lvl.updated_at - (now - STALE_AGE)).total_seconds()) < 1 for lvl in stale)
    assert all(abs((lvl.updated_at - now).total_seconds()) < 1 for lvl in fresh)


def test_demo_donors_keep_their_story(demo):
    from django.db.models import F

    from donations.models import Donation

    # Time passes: Andi's last donation is now 58 days old, nearly eligible again.
    Donation.objects.update(date=F("date") - timedelta(days=40))
    today = timezone.localdate()
    refresh_demo_data()
    rina = DonorProfile.objects.get(user__email="donor@setetes.test")
    andi = DonorProfile.objects.get(user__email="donor.tunggu@setetes.test")
    assert rina.next_eligible_date <= today
    assert andi.next_eligible_date > today
    last = Donation.objects.filter(donor=andi).order_by("-date").first()
    assert last.date == today - timedelta(days=18)


def test_a_real_donation_by_a_demo_donor_is_left_alone(demo):
    from donations.models import Donation

    andi = DonorProfile.objects.get(user__email="donor.tunggu@setetes.test")
    last = Donation.objects.filter(donor=andi).order_by("-date").first()
    Donation.objects.create(
        donor=andi, unit=last.unit, date=timezone.localdate(), volume_ml=350, blood_type=andi.blood_type
    )
    dates = sorted(Donation.objects.filter(donor=andi).values_list("date", flat=True))
    refresh_demo_data()
    assert sorted(Donation.objects.filter(donor=andi).values_list("date", flat=True)) == dates


def test_an_open_urgent_request_always_exists(demo):
    now = later(10)
    UrgentRequest.objects.update(status=UrgentRequest.Status.EXPIRED)
    refresh_demo_data(now=now)
    open_requests = UrgentRequest.objects.filter(status=UrgentRequest.Status.OPEN)
    assert open_requests.count() == 1
    assert open_requests.get().deadline > now
    refresh_demo_data(now=now)
    assert UrgentRequest.objects.filter(status=UrgentRequest.Status.OPEN).count() == 1


def test_demo_schedule_runs_through_the_endpoint(api, settings, demo):
    settings.CRON_SECRET = "s3cret-value"
    res = api.post(
        "/api/v1/internal/run-jobs/", {"schedule": "demo"}, format="json", HTTP_X_CRON_SECRET="s3cret-value"
    )
    assert res.status_code == 200
    assert set(res.json()["results"]) == {"refresh_demo"}
