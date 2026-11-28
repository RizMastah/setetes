from django.core.management.base import BaseCommand, CommandError

from core.scheduled import SCHEDULES, run_schedule


class Command(BaseCommand):
    help = "Run scheduled jobs inline (without a Celery worker): hourly or daily."

    def add_arguments(self, parser):
        parser.add_argument("schedule", choices=sorted(SCHEDULES))

    def handle(self, *args, schedule, **opts):
        try:
            results = run_schedule(schedule)
        except KeyError as exc:  # pragma: no cover - argparse already validates
            raise CommandError(str(exc)) from exc
        for job, count in results.items():
            self.stdout.write(f"{job}: {count}")
