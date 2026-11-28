import time as clock
from datetime import time, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.management import call_command
from django.utils import timezone

from core import cron_auth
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


# --- GitHub Actions OIDC ---------------------------------------------------

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeJWKS:
    def get_signing_key_from_jwt(self, token):
        return type("K", (), {"key": KEY.public_key()})()


def github_token(key=KEY, **overrides):
    now = int(clock.time())
    claims = {
        "iss": cron_auth.GITHUB_ISSUER,
        "aud": "setetes-cron",
        "iat": now,
        "exp": now + 300,
        "repository": "RizMastah/setetes",
        "ref": "refs/heads/main",
        **overrides,
    }
    return jwt.encode(claims, key, algorithm="RS256")


@pytest.fixture
def oidc(settings, monkeypatch):
    settings.CRON_SECRET = ""
    settings.CRON_OIDC_REPOSITORY = "RizMastah/setetes"
    settings.CRON_OIDC_AUDIENCE = "setetes-cron"
    monkeypatch.setattr(cron_auth, "_github_jwks", lambda: FakeJWKS())


def test_oidc_token_from_main_branch_is_accepted(api, oidc):
    res = api.post(URL, {"schedule": "hourly"}, format="json", HTTP_AUTHORIZATION=f"Bearer {github_token()}")
    assert res.status_code == 200, res.json()


@pytest.mark.parametrize(
    "overrides",
    [
        {"repository": "someone/else"},
        {"ref": "refs/heads/feature"},
        {"aud": "other-audience"},
        {"iss": "https://evil.example"},
        {"exp": int(clock.time()) - 10},
    ],
)
def test_oidc_rejects_wrong_claims(api, oidc, overrides):
    res = api.post(
        URL, {"schedule": "hourly"}, format="json", HTTP_AUTHORIZATION=f"Bearer {github_token(**overrides)}"
    )
    assert res.status_code == 403


def test_oidc_rejects_forged_signature(api, oidc):
    forged = github_token(key=OTHER_KEY)
    res = api.post(URL, {"schedule": "hourly"}, format="json", HTTP_AUTHORIZATION=f"Bearer {forged}")
    assert res.status_code == 403


def test_oidc_rejects_missing_token(api, oidc):
    assert api.post(URL, {"schedule": "hourly"}, format="json").status_code == 403


def test_check_schedule_sends_one_test_email(api, oidc, mailoutbox):
    res = api.post(URL, {"schedule": "check"}, format="json", HTTP_AUTHORIZATION=f"Bearer {github_token()}")
    assert res.status_code == 200
    assert res.json()["results"] == {"smtp_check": 1}
    assert mailoutbox[0].to == ["smtp-check@setetes.test"]


def test_failing_job_returns_502_with_reason(api, oidc, monkeypatch):
    from core import scheduled

    def broken():
        raise TimeoutError("timed out")

    monkeypatch.setitem(scheduled.JOBS, "smtp_check", broken)
    res = api.post(URL, {"schedule": "check"}, format="json", HTTP_AUTHORIZATION=f"Bearer {github_token()}")
    assert res.status_code == 502
    assert res.json()["error"]["code"] == "job_failed"
    assert "TimeoutError" in res.json()["error"]["message"]


def test_job_failure_does_not_leak_error_text(api, oidc, monkeypatch):
    import smtplib

    from core import scheduled

    def rejected():
        raise smtplib.SMTPDataError(550, b"You can only send testing emails to owner@example.com")

    monkeypatch.setitem(scheduled.JOBS, "smtp_check", rejected)
    res = api.post(URL, {"schedule": "check"}, format="json", HTTP_AUTHORIZATION=f"Bearer {github_token()}")
    assert res.status_code == 502
    message = res.json()["error"]["message"]
    assert message == "SMTPDataError (SMTP 550)"
    assert "owner@example.com" not in res.content.decode()
