from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Send one test email with the configured backend to check SMTP settings."

    def add_arguments(self, parser):
        parser.add_argument("to", help="Recipient address, e.g. donor@setetes.test")

    def handle(self, *args, to, **opts):
        self.stdout.write(f"Backend: {settings.EMAIL_BACKEND}")
        if "smtp" in settings.EMAIL_BACKEND:
            self.stdout.write(
                f"Host: {settings.EMAIL_HOST}:{settings.EMAIL_PORT} (TLS={settings.EMAIL_USE_TLS})"
            )
        sent = send_mail(
            "Setetes: email uji coba",
            "Kalau email ini sampai, pengaturan email Setetes sudah benar.\n\n"
            "Setetes adalah proyek portofolio. Bukan layanan resmi PMI.",
            settings.DEFAULT_FROM_EMAIL,
            [to],
        )
        self.stdout.write(self.style.SUCCESS(f"Sent {sent} message to {to}."))
