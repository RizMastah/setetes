import threading
from datetime import time, timedelta

import pytest
from django.db import IntegrityError, connection, connections, transaction
from django.utils import timezone

from core.exceptions import DomainError
from events.models import Booking, DonationEvent, EventSlot
from events.services import book_slot, cancel_booking, check_in, mark_no_show
from tests.conftest import auth_client
from tests.factories import DonationFactory, DonorFactory, EventFactory, SlotFactory
from units.models import DonationPolicy

pytestmark = pytest.mark.django_db


@pytest.fixture
def slot(unit):
    return SlotFactory(event=EventFactory(unit=unit), capacity=2)


def test_book_slot_increments_counter(donor, slot):
    booking = book_slot(donor, slot.pk)
    slot.refresh_from_db()
    assert booking.status == Booking.Status.BOOKED
    assert booking.event_id == slot.event_id
    assert slot.booked_count == 1


def test_cannot_overbook(slot):
    book_slot(DonorFactory(), slot.pk)
    book_slot(DonorFactory(), slot.pk)
    with pytest.raises(DomainError) as exc:
        book_slot(DonorFactory(), slot.pk)
    assert exc.value.error_code == "slot_full"
    slot.refresh_from_db()
    assert slot.booked_count == 2


def test_database_check_rejects_overbooking(slot):
    slot.booked_count = slot.capacity
    with pytest.raises(IntegrityError), transaction.atomic():
        EventSlot.objects.filter(pk=slot.pk).update(booked_count=slot.capacity + 1)


def test_one_active_booking_per_event(donor, unit):
    event = EventFactory(unit=unit)
    s1 = SlotFactory(event=event, start_time=time(9))
    s2 = SlotFactory(event=event, start_time=time(10))
    book_slot(donor, s1.pk)
    with pytest.raises(DomainError) as exc:
        book_slot(donor, s2.pk)
    assert exc.value.error_code == "already_booked"


def test_database_unique_active_booking(donor, slot):
    Booking.objects.create(donor=donor, slot=slot, event=slot.event)
    with pytest.raises(IntegrityError), transaction.atomic():
        Booking.objects.create(donor=donor, slot=slot, event=slot.event)


def test_can_rebook_after_cancelling(donor, slot):
    booking = book_slot(donor, slot.pk)
    cancel_booking(booking)
    book_slot(donor, slot.pk)
    slot.refresh_from_db()
    assert slot.booked_count == 1


def test_ineligible_donor_cannot_book(donor, slot):
    DonationFactory(donor=donor, date=slot.event.date - timedelta(days=10))
    with pytest.raises(DomainError) as exc:
        book_slot(donor, slot.pk)
    assert exc.value.error_code == "not_eligible"
    assert "interval_not_met" in exc.value.details["reasons"]


def test_eligibility_is_checked_on_the_event_date(donor, unit):
    # Donated 55 days ago: not eligible today, but eligible for an event in 7 days.
    DonationFactory(donor=donor, date=timezone.localdate() - timedelta(days=55))
    slot = SlotFactory(event=EventFactory(unit=unit, date=timezone.localdate() + timedelta(days=7)))
    assert book_slot(donor, slot.pk).pk


@pytest.mark.parametrize("status", [DonationEvent.Status.DRAFT, DonationEvent.Status.CANCELLED])
def test_unpublished_event_cannot_be_booked(donor, unit, status):
    slot = SlotFactory(event=EventFactory(unit=unit, status=status))
    with pytest.raises(DomainError) as exc:
        book_slot(donor, slot.pk)
    assert exc.value.error_code == "event_not_open"


def test_started_slot_cannot_be_booked(donor, slot):
    with pytest.raises(DomainError) as exc:
        book_slot(donor, slot.pk, now=slot.starts_at + timedelta(minutes=1))
    assert exc.value.error_code == "slot_started"


def test_cancel_frees_seat(donor, slot):
    booking = book_slot(donor, slot.pk)
    cancel_booking(booking)
    slot.refresh_from_db()
    booking.refresh_from_db()
    assert slot.booked_count == 0
    assert booking.status == Booking.Status.CANCELLED


def test_cancel_blocked_inside_cutoff(donor, slot):
    DonationPolicy.objects.update_or_create(pk=1, defaults={"cancellation_cutoff_hours": 12})
    booking = book_slot(donor, slot.pk)
    with pytest.raises(DomainError) as exc:
        cancel_booking(booking, now=slot.starts_at - timedelta(hours=11))
    assert exc.value.error_code == "cancellation_closed"
    cancel_booking(booking, now=slot.starts_at - timedelta(hours=13))


def test_status_transitions(donor, slot):
    booking = book_slot(donor, slot.pk)
    check_in(booking)
    assert booking.status == Booking.Status.CHECKED_IN
    with pytest.raises(DomainError):
        mark_no_show(booking)
    with pytest.raises(DomainError):
        cancel_booking(booking)


def test_booking_api_flow(donor_client, slot, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        res = donor_client.post("/api/v1/bookings/", {"slot_id": slot.pk}, format="json")
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["status"] == "booked"
    assert body["can_cancel"] is True
    assert len(mailoutbox) == 1  # booking confirmation

    res = donor_client.post(f"/api/v1/bookings/{body['id']}/cancel/")
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"


def test_booking_api_error_format(donor_client, slot):
    slot.booked_count = slot.capacity
    slot.save()
    res = donor_client.post("/api/v1/bookings/", {"slot_id": slot.pk}, format="json")
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "slot_full"


def test_donor_cannot_cancel_someone_elses_booking(slot):
    other = book_slot(DonorFactory(), slot.pk)
    res = auth_client(DonorFactory().user).post(f"/api/v1/bookings/{other.pk}/cancel/")
    assert res.status_code == 404


@pytest.mark.postgres
@pytest.mark.django_db(transaction=True)
def test_concurrent_bookings_never_exceed_capacity():
    """Many donors race for a slot with capacity 3; exactly 3 succeed."""
    if connection.vendor != "postgresql":
        pytest.skip("Row-level locking needs PostgreSQL")

    slot = SlotFactory(capacity=3)
    donors = [DonorFactory() for _ in range(12)]
    barrier = threading.Barrier(len(donors))
    results: list[str] = []
    lock = threading.Lock()

    def attempt(donor):
        try:
            barrier.wait()
            book_slot(donor, slot.pk)
            outcome = "ok"
        except DomainError as exc:
            outcome = exc.error_code
        finally:
            connections.close_all()
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=attempt, args=(d,)) for d in donors]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    slot.refresh_from_db()
    assert results.count("ok") == 3
    assert results.count("slot_full") == 9
    assert slot.booked_count == 3
    assert Booking.objects.filter(slot=slot, status=Booking.Status.BOOKED).count() == 3


def test_booking_succeeds_even_if_confirmation_email_fails(
    donor_client, slot, django_capture_on_commit_callbacks, monkeypatch
):
    """Regression: a failing task after commit used to turn a saved booking into a 500."""
    from notifications import tasks

    def boom(*args, **kwargs):
        raise ModuleNotFoundError("No module named 'packaging'")

    monkeypatch.setattr(tasks.send_booking_confirmation, "delay", boom)
    with django_capture_on_commit_callbacks(execute=True):
        res = donor_client.post("/api/v1/bookings/", {"slot_id": slot.pk}, format="json")
    assert res.status_code == 201
    assert Booking.objects.filter(slot=slot, status="booked").count() == 1
