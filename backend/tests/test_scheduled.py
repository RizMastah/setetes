from datetime import time, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from requests_app.models import UrgentRequest
from tests.factories import BookingFactory, EventFactory, SlotFactory, UrgentRequestFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/internal/run-jobs/"


def test_endpoint_is_disabled_without_secret(api, settings):
    settings.CRON_SECRET = ""
    assert api.post(URL, {"schedule": "hourly"}, format="json").status_code == 404


def test_wrong_secret_is_rejected(api, settings):
    settings.CRON_SECRET = "s3cret-value"
    res = api.post(URL, {"schedule": "hourly"}, format="json", HTTP_X_CRON_SECRET="nope")
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "forbidden"


def test_unknown_schedule(api, settings):
    settings.CRON_SECRET = "s3cret-value"
    res = api.post(URL, {"schedule": "weekly"}, format="json", HTTP_X_CRON_SECRET="s3cret-value")
    assert res.status_code == 400


def test_hourly_runs_reminders_and_expiry(api, settings, mailoutbox):
    settings.CRON_SECRET = "s3cret-value"
    soon = timezone.localtime() + timedelta(hours=3)
    if soon.date() != timezone.localdate():  # keep the slot within the next 24 hours
        soon = timezone.localtime() + timedelta(hours=1)
    slot = SlotFactory(event=EventFactory(date=soon.date()), start_time=time(soon.hour, 0))
    BookingFactory(slot=slot)
    expired = UrgentRequestFactory(deadline=timezone.now() - timedelta(hours=1))

    res = api.post(URL, {"schedule": "hourly"}, format="json", HTTP_X_CRON_SECRET="s3cret-value")
    assert res.status_code == 200
    body = res.json()
    assert body["schedule"] == "hourly"
    assert body["results"]["expire_urgent_requests"] == 1
    expired.refresh_from_db()
    assert expired.status == UrgentRequest.Status.EXPIRED
    # Running again is safe: nothing is sent or expired twice.
    again = api.post(URL, {"schedule": "hourly"}, format="json", HTTP_X_CRON_SECRET="s3cret-value").json()
    assert again["results"] == {"booking_reminders": 0, "expire_urgent_requests": 0}


def test_daily_runs_eligible_again(api, settings):
    settings.CRON_SECRET = "s3cret-value"
    res = api.post(URL, {"schedule": "daily"}, format="json", HTTP_X_CRON_SECRET="s3cret-value")
    assert res.status_code == 200
    assert set(res.json()["results"]) == {"eligible_again"}


def test_run_jobs_command(capsys):
    call_command("run_jobs", "hourly")
    out = capsys.readouterr().out
    assert "booking_reminders: 0" in out and "expire_urgent_requests: 0" in out


def test_send_test_email_command(mailoutbox):
    call_command("send_test_email", "donor@setetes.test")
    assert mailoutbox[0].to == ["donor@setetes.test"]
    assert "uji coba" in mailoutbox[0].subject


def test_schedules_are_wired_to_beat(settings):
    tasks = {entry["task"] for entry in settings.CELERY_BEAT_SCHEDULE.values()}
    assert tasks == {
        "notifications.tasks.send_booking_reminders",
        "notifications.tasks.send_eligible_again_emails",
        "requests_app.tasks.expire_urgent_requests",
    }
