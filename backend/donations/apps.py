from django.apps import AppConfig


class DonationsConfig(AppConfig):
    name = "donations"
    verbose_name = "Donasi"

    def ready(self) -> None:
        from . import signals  # noqa: F401
