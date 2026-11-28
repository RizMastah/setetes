from datetime import datetime, time, timedelta

import pytest
from django.utils import timezone

from donations.models import Donation
from events.models import Booking
from notifications.models import Notification
from notifications.tasks import send_booking_reminders, send_eligible_again_emails
from tests.conftest import auth_client
from tests.factories import BookingFactory, DonationFactory, DonorFactory, EventFactory, SlotFactory

pytestmark = pytest.mark.django_db


def test_reminder_sent_once_for_slots_in_next_24h(mailoutbox):
    tomorrow = timezone.localdate() + timedelta(days=1)
    soon = BookingFactory(slot=SlotFactory(event=EventFactory(date=tomorrow), start_time=time(9)))
    later = BookingFactory(slot=SlotFactory(event=EventFactory(date=tomorrow + timedelta(days=3))))
    now = timezone.make_aware(datetime.combine(timezone.localdate(), time(10)))

    assert send_booking_reminders(now=now) == 1
    assert len(mailoutbox) == 1
    soon.refresh_from_db()
    later.refresh_from_db()
    assert soon.reminder_sent_at is not None
    assert later.reminder_sent_at is None
    assert send_booking_reminders(now=now) == 0


def test_cancelled_booking_gets_no_reminder(mailoutbox):
    tomorrow = timezone.localdate() + timedelta(days=1)
    BookingFactory(
        slot=SlotFactory(event=EventFactory(date=tomorrow), start_time=time(9)),
        status=Booking.Status.CANCELLED,
    )
    now = timezone.make_aware(datetime.combine(timezone.localdate(), time(10)))
    assert send_booking_reminders(now=now) == 0


def test_eligible_again_email(mailoutbox):
    today = timezone.localdate()
    donor = DonorFactory()
    DonationFactory(donor=donor, date=today - timedelta(days=60))
    donor.refresh_from_db()
    assert donor.next_eligible_date == today

    never_donated = DonorFactory()
    never_donated.next_eligible_date = today
    never_donated.save()
    no_consent = DonorFactory(consent_notifications=False)
    DonationFactory(donor=no_consent, date=today - timedelta(days=60))

    assert send_eligible_again_emails(today=today) == 1
    assert mailoutbox[0].to == [donor.user.email]
    assert send_eligible_again_emails(today=today) == 0  # idempotent per day


def test_my_notifications_and_mark_read(donor):
    n = Notification.objects.create(user=donor.user, type="booking_confirmed", payload={"x": 1})
    Notification.objects.create(user=DonorFactory().user, type="booking_confirmed", payload={})
    client = auth_client(donor.user)
    body = client.get("/api/v1/me/notifications/").json()
    assert [row["id"] for row in body["results"]] == [n.pk]
    assert client.post(f"/api/v1/me/notifications/{n.pk}/read/").json()["read_at"] is not None
    assert client.post("/api/v1/me/notifications/999999/read/").status_code == 404


def test_deferral_constraint_in_database():
    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        DonationFactory(outcome=Donation.Outcome.DEFERRED, volume_ml=None, deferral_until=None)


def test_emails_have_html_alternative_with_action(mailoutbox, settings):
    settings.FRONTEND_URL = "https://setetes.vercel.app"
    from notifications.services import notify

    donor = DonorFactory()
    notify(donor.user, "eligible_again", {"donor_name": donor.full_name, "date": "2027-01-01"})
    msg = mailoutbox[0]
    html, mimetype = msg.alternatives[0]
    assert mimetype == "text/html"
    assert "https://setetes.vercel.app/acara" in html
    assert "Bukan layanan resmi PMI" in html
    assert "Bukan layanan resmi PMI" in msg.body  # plain-text part keeps its footer too


def test_smtp_failure_keeps_notification(monkeypatch, mailoutbox):
    from django.core.mail import EmailMultiAlternatives

    from notifications.services import notify

    def fail(self, *a, **k):
        raise ConnectionRefusedError("smtp down")

    monkeypatch.setattr(EmailMultiAlternatives, "send", fail)
    donor = DonorFactory()
    n = notify(donor.user, "eligible_again", {"donor_name": donor.full_name, "date": "2027-01-01"})
    n.refresh_from_db()
    assert n.sent_at is None
