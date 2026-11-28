from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from notifications.models import Notification
from requests_app.matching import find_matches, is_rate_limited, select_with_widening
from requests_app.models import RequestResponse, UrgentRequest
from requests_app.tasks import expire_urgent_requests, notify_urgent_request
from tests.factories import (
    CityFactory,
    DonationFactory,
    DonorFactory,
    KecamatanFactory,
    KelurahanFactory,
    UrgentRequestFactory,
)
from units.models import DonationPolicy

NOW = datetime(2027, 1, 15, 9, 0, tzinfo=timezone.get_fixed_timezone(7 * 60))


# --- pure rules ------------------------------------------------------------


@pytest.mark.parametrize(
    ("last", "cooldown", "expected"),
    [
        (None, 7, False),
        (NOW - timedelta(days=6, hours=23), 7, True),
        (NOW - timedelta(days=7), 7, False),
        (NOW - timedelta(hours=1), 0, False),
    ],
)
def test_is_rate_limited(last, cooldown, expected):
    assert is_rate_limited(last, NOW, cooldown) is expected


def test_widening_stops_when_first_tier_is_enough():
    selected, used = select_with_widening([[1, 2, 3], [4, 5]], min_matches=3)
    assert selected == [1, 2, 3]
    assert used == 1


def test_widening_adds_next_tier_when_short():
    selected, used = select_with_widening([[1], [2, 3], [4]], min_matches=3)
    assert selected == [1, 2, 3]
    assert used == 2


def test_widening_uses_all_tiers_if_still_short():
    selected, used = select_with_widening([[1], [], [2]], min_matches=5)
    assert selected == [1, 2]
    assert used == 3


def test_widening_with_no_tiers():
    assert select_with_widening([], 3) == ([], 0)


# --- ORM -------------------------------------------------------------------


@pytest.fixture
def geo(db):
    home = CityFactory(name="Tangerang Selatan Demo")
    neighbor = CityFactory(name="Kota Tangerang Demo")
    far = CityFactory(name="Kota Jauh Demo")
    home.neighbors.add(neighbor)
    return {
        "home": home,
        "neighbor": neighbor,
        "far": far,
        "home_kel": KelurahanFactory(parent=KecamatanFactory(parent=home)),
        "neighbor_kel": KelurahanFactory(parent=KecamatanFactory(parent=neighbor)),
        "far_kel": KelurahanFactory(parent=KecamatanFactory(parent=far)),
    }


@pytest.fixture
def request_ab_pos(geo):
    from tests.factories import UnitFactory

    return UrgentRequestFactory(unit=UnitFactory(region=geo["home"]), blood_type="A+")


def _policy(**kwargs):
    DonationPolicy.objects.update_or_create(pk=1, defaults=kwargs)


def test_matches_only_compatible_consenting_eligible_local_donors(geo, request_ab_pos):
    _policy(urgent_min_matches=1)
    good = DonorFactory(region=geo["home_kel"], blood_type="O-")
    also_good = DonorFactory(region=geo["home_kel"], blood_type="A+")
    DonorFactory(region=geo["home_kel"], blood_type="B+")  # incompatible
    DonorFactory(region=geo["home_kel"], blood_type="unknown")  # unknown type
    DonorFactory(region=geo["home_kel"], blood_type="O+", consent_notifications=False)
    recent = DonorFactory(region=geo["home_kel"], blood_type="O+")
    DonationFactory(donor=recent, date=timezone.localdate() - timedelta(days=10))  # not eligible
    DonorFactory(region=geo["far_kel"], blood_type="O-")  # wrong city

    result = find_matches(request_ab_pos)
    assert {d.pk for d in result.donors} == {good.pk, also_good.pk}
    assert result.widened is False


def test_widens_to_neighbor_city_when_too_few(geo, request_ab_pos):
    _policy(urgent_min_matches=3)
    local = DonorFactory(region=geo["home_kel"], blood_type="A+")
    neighbor = DonorFactory(region=geo["neighbor_kel"], blood_type="O+")
    DonorFactory(region=geo["far_kel"], blood_type="O+")

    result = find_matches(request_ab_pos)
    assert {d.pk for d in result.donors} == {local.pk, neighbor.pk}
    assert result.widened is True


def test_does_not_widen_when_enough_local(geo, request_ab_pos):
    _policy(urgent_min_matches=1)
    DonorFactory(region=geo["home_kel"], blood_type="A+")
    DonorFactory(region=geo["neighbor_kel"], blood_type="A+")
    assert find_matches(request_ab_pos).widened is False


def test_rate_limited_donor_is_skipped(geo, request_ab_pos):
    _policy(urgent_min_matches=1, urgent_cooldown_days=7)
    donor = DonorFactory(region=geo["home_kel"], blood_type="A+")
    Notification.objects.create(user=donor.user, type=Notification.Type.URGENT_REQUEST, payload={})
    assert find_matches(request_ab_pos).donors == []


def test_notify_task_creates_notifications_and_emails(geo, request_ab_pos, mailoutbox):
    _policy(urgent_min_matches=1)
    donor = DonorFactory(region=geo["home_kel"], blood_type="A+")
    assert notify_urgent_request(request_ab_pos.pk) == 1
    assert Notification.objects.filter(user=donor.user, type="urgent_request").count() == 1
    assert len(mailoutbox) == 1
    assert "A+" in mailoutbox[0].subject
    request_ab_pos.refresh_from_db()
    assert request_ab_pos.matched_count == 1

    # Second run: the donor is now rate-limited.
    assert notify_urgent_request(request_ab_pos.pk) == 0


def test_closed_request_notifies_nobody(geo, request_ab_pos):
    DonorFactory(region=geo["home_kel"], blood_type="A+")
    request_ab_pos.status = UrgentRequest.Status.CANCELLED
    request_ab_pos.save()
    assert notify_urgent_request(request_ab_pos.pk) == 0


def test_expire_task(db):
    old = UrgentRequestFactory(deadline=timezone.now() - timedelta(minutes=1))
    fresh = UrgentRequestFactory()
    assert expire_urgent_requests() == 1
    old.refresh_from_db()
    fresh.refresh_from_db()
    assert old.status == UrgentRequest.Status.EXPIRED
    assert fresh.status == UrgentRequest.Status.OPEN


def test_donor_sees_and_responds_to_matching_request(geo, request_ab_pos):
    from tests.conftest import auth_client

    donor = DonorFactory(region=geo["neighbor_kel"], blood_type="O+")
    client = auth_client(donor.user)
    res = client.get("/api/v1/urgent-requests/")
    assert res.status_code == 200
    assert [r["id"] for r in res.json()["results"]] == [request_ab_pos.pk]

    res = client.post(f"/api/v1/urgent-requests/{request_ab_pos.pk}/respond/", {"status": "coming"})
    assert res.status_code == 200
    assert res.json()["my_response"] == "coming"
    assert RequestResponse.objects.get(donor=donor).status == "coming"


def test_incompatible_donor_does_not_see_request(geo, request_ab_pos):
    from tests.conftest import auth_client

    donor = DonorFactory(region=geo["home_kel"], blood_type="B+")
    res = auth_client(donor.user).get("/api/v1/urgent-requests/")
    assert res.json()["results"] == []


def test_donor_does_not_see_request_past_deadline(geo, request_ab_pos):
    from tests.conftest import auth_client

    request_ab_pos.deadline = timezone.now() - timedelta(minutes=1)
    request_ab_pos.save()  # still "open": the expiry task has not run yet
    donor = DonorFactory(region=geo["home_kel"], blood_type="O+")
    assert auth_client(donor.user).get("/api/v1/urgent-requests/").json()["results"] == []
