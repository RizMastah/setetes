"""Scheduled jobs that can run without a Celery worker.

Celery Beat runs these on a schedule when a worker is available (Docker
Compose, or a paid Render worker). On the free deployment, a GitHub Actions
cron calls ``POST /api/v1/internal/run-jobs/`` (or ``manage.py run_jobs``),
which runs them inline. Every job is idempotent, so running one twice is safe.
"""

from collections.abc import Callable

from django.conf import settings
from django.core.mail import send_mail

from core.demo import refresh_demo_data
from notifications.tasks import send_booking_reminders, send_eligible_again_emails
from requests_app.tasks import expire_urgent_requests

SMTP_CHECK_RECIPIENT = "smtp-check@setetes.test"


def send_smtp_check() -> int:
    """Send one test email so the email setup can be checked from the cron workflow."""
    return send_mail(
        "Setetes: email uji coba",
        "Kalau email ini sampai, pengaturan email Setetes sudah benar.\n\n"
        "Setetes adalah proyek portofolio. Bukan layanan resmi PMI.",
        settings.DEFAULT_FROM_EMAIL,
        [SMTP_CHECK_RECIPIENT],
    )


# Calling a Celery task object directly runs it in this process.
JOBS: dict[str, Callable[[], int]] = {
    "booking_reminders": send_booking_reminders,
    "expire_urgent_requests": expire_urgent_requests,
    "eligible_again": send_eligible_again_emails,
    "smtp_check": send_smtp_check,
    "refresh_demo": refresh_demo_data,
}

SCHEDULES: dict[str, tuple[str, ...]] = {
    "hourly": ("booking_reminders", "expire_urgent_requests"),
    "daily": ("eligible_again",),
    # Early morning: wakes the sleeping free instance before the day starts and keeps
    # the demo's events and stock current. Does nothing unless DEMO_MODE is on.
    "demo": ("refresh_demo",),
    # Manual only: sends one test email to check the SMTP settings.
    "check": ("smtp_check",),
}


def run_schedule(name: str) -> dict[str, int]:
    """Run every job in schedule ``name`` and return how many items each one handled."""
    if name not in SCHEDULES:
        raise KeyError(name)
    return {job: int(JOBS[job]() or 0) for job in SCHEDULES[name]}
