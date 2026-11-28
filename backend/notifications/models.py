from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Type(models.TextChoices):
        BOOKING_CONFIRMED = "booking_confirmed", "Booking terkonfirmasi"
        BOOKING_REMINDER = "booking_reminder", "Pengingat booking"
        ELIGIBLE_AGAIN = "eligible_again", "Sudah bisa donor lagi"
        URGENT_REQUEST = "urgent_request", "Permintaan darah mendesak"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=20, choices=Type.choices, db_index=True)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "notifikasi"
        verbose_name_plural = "notifikasi"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "type", "created_at"])]

    def __str__(self) -> str:
        return f"{self.user} · {self.type}"
