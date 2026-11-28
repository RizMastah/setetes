"""Staff see and change only their own unit's data (API and Django Admin)."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.test import Client
from django.utils import timezone

from events.models import Booking
from stock.models import StockLevelHistory
from tests.factories import (
    BookingFactory,
    DonationFactory,
    DonorFactory,
    EventFactory,
    SlotFactory,
    StaffFactory,
    UnitFactory,
    UrgentRequestFactory,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def other_unit(db):
    return UnitFactory()


def test_donor_cannot_use_staff_api(donor_client):
    assert donor_client.get("/api/v1/staff/events/").status_code == 403


def test_staff_events_scoped_to_unit(staff_client, unit, other_unit):
    mine = EventFactory(unit=unit)
    EventFactory(unit=other_unit)
    ids = [e["id"] for e in staff_client.get("/api/v1/staff/events/").json()["results"]]
    assert ids == [mine.pk]


def test_staff_cannot_touch_other_units_event(staff_client, other_unit):
    theirs = EventFactory(unit=other_unit)
    assert staff_client.patch(f"/api/v1/staff/events/{theirs.pk}/", {"title": "x"}).status_code == 404


def test_staff_creates_event_for_own_unit(staff_client, unit):
    res = staff_client.post(
        "/api/v1/staff/events/",
        {
            "title": "Donor Darah RW 05",
            "location_name": "Balai RW 05",
            "address": "Jl. Demo 5",
            "region": unit.region_id,
            "date": (timezone.localdate() + timedelta(days=10)).isoformat(),
            "start_time": "08:00",
            "end_time": "12:00",
            "status": "published",
        },
        format="json",
    )
    assert res.status_code == 201, res.json()
    assert res.json()["unit"] == unit.pk


def test_staff_cannot_add_slot_to_other_units_event(staff_client, other_unit):
    theirs = EventFactory(unit=other_unit)
    res = staff_client.post(
        "/api/v1/staff/slots/", {"event": theirs.pk, "start_time": "09:00", "capacity": 5}, format="json"
    )
    assert res.status_code == 403


def test_staff_bookings_show_phone_and_check_in(staff_client, unit, other_unit):
    mine = BookingFactory(slot=SlotFactory(event=EventFactory(unit=unit)))
    BookingFactory(slot=SlotFactory(event=EventFactory(unit=other_unit)))
    results = staff_client.get("/api/v1/staff/bookings/").json()["results"]
    assert [b["id"] for b in results] == [mine.pk]
    assert results[0]["donor"]["phone"] == "081234567890"

    res = staff_client.post(f"/api/v1/staff/bookings/{mine.pk}/check-in/")
    assert res.status_code == 200
    assert res.json()["status"] == "checked_in"


def test_staff_records_donation_from_booking(staff_client, unit):
    event = EventFactory(unit=unit, date=timezone.localdate())
    booking = BookingFactory(slot=SlotFactory(event=event))
    res = staff_client.post(
        "/api/v1/staff/donations/",
        {"donor": booking.donor_id, "booking": booking.pk, "volume_ml": 350},
        format="json",
    )
    assert res.status_code == 201, res.json()
    booking.refresh_from_db()
    booking.donor.refresh_from_db()
    assert booking.status == Booking.Status.DONATED
    assert booking.donor.next_eligible_date == booking.event.date + timedelta(days=60)


def test_staff_records_deferral_with_category_only(staff_client, donor):
    res = staff_client.post(
        "/api/v1/staff/donations/",
        {
            "donor": donor.pk,
            "date": timezone.localdate().isoformat(),
            "outcome": "deferred",
            "deferral_until": (timezone.localdate() + timedelta(days=14)).isoformat(),
            "deferral_reason": "low_hb",
        },
        format="json",
    )
    assert res.status_code == 201, res.json()
    donor.refresh_from_db()
    assert donor.next_eligible_date == timezone.localdate() + timedelta(days=14)


def test_deferral_requires_reason_and_date(staff_client, donor):
    res = staff_client.post(
        "/api/v1/staff/donations/",
        {"donor": donor.pk, "date": timezone.localdate().isoformat(), "outcome": "deferred"},
        format="json",
    )
    assert res.status_code == 400
    assert {"deferral_until", "deferral_reason"} <= set(res.json()["error"]["details"])


def test_staff_cannot_record_with_other_units_booking(staff_client, other_unit):
    booking = BookingFactory(slot=SlotFactory(event=EventFactory(unit=other_unit)))
    res = staff_client.post(
        "/api/v1/staff/donations/",
        {"donor": booking.donor_id, "booking": booking.pk, "volume_ml": 350, "date": timezone.localdate()},
        format="json",
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "booking_mismatch"


def test_donation_date_cannot_be_in_future(staff_client, donor):
    res = staff_client.post(
        "/api/v1/staff/donations/",
        {"donor": donor.pk, "date": (timezone.localdate() + timedelta(days=1)).isoformat(), "volume_ml": 350},
        format="json",
    )
    assert res.status_code == 400
    assert "date" in res.json()["error"]["details"]


def test_staff_sets_stock_and_history_is_kept(staff_client, unit):
    for qty in (12, 3):
        res = staff_client.post(
            "/api/v1/staff/stock/", {"blood_type": "O-", "component": "PRC", "quantity": qty}, format="json"
        )
        assert res.status_code == 200
    assert res.json()["status"] == "critical"
    assert StockLevelHistory.objects.filter(unit=unit).count() == 2


def test_staff_urgent_request_triggers_matching(
    staff_client, unit, kelurahan, django_capture_on_commit_callbacks
):
    donor = DonorFactory(region=kelurahan, blood_type="O-")
    with django_capture_on_commit_callbacks(execute=True):
        res = staff_client.post(
            "/api/v1/staff/urgent-requests/",
            {
                "blood_type": "B-",
                "component": "PRC",
                "bags_needed": 2,
                "deadline": (timezone.now() + timedelta(days=1)).isoformat(),
            },
            format="json",
        )
    assert res.status_code == 201, res.json()
    assert donor.user.notifications.filter(type="urgent_request").exists()


def test_responder_phone_masked_unless_booked_with_unit(staff_client, unit, kelurahan):
    from requests_app.models import RequestResponse

    request = UrgentRequestFactory(unit=unit)
    stranger = DonorFactory(region=kelurahan, phone="081211112222")
    regular = DonorFactory(region=kelurahan, phone="081233334444")
    BookingFactory(donor=regular, slot=SlotFactory(event=EventFactory(unit=unit)))
    RequestResponse.objects.create(request=request, donor=stranger, status="coming")
    RequestResponse.objects.create(request=request, donor=regular, status="coming")

    rows = staff_client.get(f"/api/v1/staff/urgent-requests/{request.pk}/responses/").json()
    phones = {r["donor_id"]: r["phone"] for r in rows}
    assert phones[stranger.pk] == "0812******22"
    assert phones[regular.pk] == "081233334444"


# --- Django Admin ------------------------------------------------------------


def _admin_client(staff_profile) -> Client:
    user = staff_profile.user
    user.user_permissions.set(
        Permission.objects.filter(
            content_type__app_label__in=["events", "donations", "stock", "requests_app", "units", "accounts"]
        )
    )
    client = Client()
    client.force_login(user)
    return client


def test_admin_event_changelist_scoped(unit, other_unit):
    staff = StaffFactory(unit=unit)
    mine = EventFactory(unit=unit, title="Acara Unit Saya")
    EventFactory(unit=other_unit, title="Acara Unit Lain")
    client = _admin_client(staff)
    html = client.get("/admin/events/donationevent/").content.decode()
    assert mine.title in html
    assert "Acara Unit Lain" not in html


def test_admin_cannot_open_other_units_donation(unit, other_unit):
    staff = StaffFactory(unit=unit)
    theirs = DonationFactory(unit=other_unit)
    client = _admin_client(staff)
    res = client.get(f"/admin/donations/donation/{theirs.pk}/change/")
    assert res.status_code == 302  # redirected: object does not exist for this user


def test_admin_stock_and_units_scoped(unit, other_unit):
    staff = StaffFactory(unit=unit)
    client = _admin_client(staff)
    html = client.get("/admin/units/bloodunit/").content.decode()
    assert unit.name in html
    assert other_unit.name not in html


def test_admin_bulk_check_in(unit):
    staff = StaffFactory(unit=unit)
    booking = BookingFactory(slot=SlotFactory(event=EventFactory(unit=unit)))
    client = _admin_client(staff)
    res = client.post(
        "/admin/events/booking/",
        {"action": "check_in", "_selected_action": [booking.pk]},
    )
    assert res.status_code == 302
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CHECKED_IN


def test_admin_hides_user_management_from_staff(unit):
    client = _admin_client(StaffFactory(unit=unit))
    assert client.get("/admin/accounts/user/").status_code == 403


def test_superuser_sees_everything(unit, other_unit, django_user_model):
    admin_user = django_user_model.objects.create_superuser(email="admin@setetes.test", password="x")
    EventFactory(unit=unit, title="Acara A")
    EventFactory(unit=other_unit, title="Acara B")
    client = Client()
    client.force_login(admin_user)
    html = client.get("/admin/events/donationevent/").content.decode()
    assert "Acara A" in html and "Acara B" in html
