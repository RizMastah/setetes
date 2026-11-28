"""Scheduled jobs that can run without a Celery worker.

Celery Beat runs these on a schedule when a worker is available (Docker
Compose, or a paid Render worker). On the free deployment, a GitHub Actions
cron calls ``POST /api/v1/internal/run-jobs/`` (or ``manage.py run_jobs``),
which runs them inline. Every job is idempotent, so running one twice is safe.
"""

from collections.abc import Callable

from notifications.tasks import send_booking_reminders, send_eligible_again_emails
from requests_app.tasks import expire_urgent_requests

# Calling a Celery task object directly runs it in this process.
JOBS: dict[str, Callable[[], int]] = {
    "booking_reminders": send_booking_reminders,
    "expire_urgent_requests": expire_urgent_requests,
    "eligible_again": send_eligible_again_emails,
}

SCHEDULES: dict[str, tuple[str, ...]] = {
    "hourly": ("booking_reminders", "expire_urgent_requests"),
    "daily": ("eligible_again",),
}


def run_schedule(name: str) -> dict[str, int]:
    """Run every job in schedule ``name`` and return how many items each one handled."""
    if name not in SCHEDULES:
        raise KeyError(name)
    return {job: int(JOBS[job]() or 0) for job in SCHEDULES[name]}
