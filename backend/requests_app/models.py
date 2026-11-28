from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from core.blood import BloodType, Component


class UrgentRequest(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Terbuka"
        FULFILLED = "fulfilled", "Terpenuhi"
        EXPIRED = "expired", "Kedaluwarsa"
        CANCELLED = "cancelled", "Dibatalkan"

    unit = models.ForeignKey("units.BloodUnit", on_delete=models.CASCADE, related_name="urgent_requests")
    blood_type = models.CharField(max_length=3, choices=BloodType.choices)
    component = models.CharField(max_length=3, choices=Component.choices, default=Component.PRC)
    bags_needed = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    deadline = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    matched_count = models.PositiveIntegerField(default=0, editable=False)
    widened = models.BooleanField(default=False, editable=False)

    class Meta:
        verbose_name = "permintaan darurat"
        verbose_name_plural = "permintaan darurat"
        ordering = ["deadline"]
        constraints = [
            models.CheckConstraint(name="urgent_bags_positive", condition=Q(bags_needed__gte=1)),
        ]

    def __str__(self) -> str:
        return f"{self.bags_needed}× {self.blood_type} {self.component} @ {self.unit}"


class RequestResponse(models.Model):
    class Status(models.TextChoices):
        COMING = "coming", "Saya bisa datang"
        DECLINED = "declined", "Tidak bisa"

    request = models.ForeignKey(UrgentRequest, on_delete=models.CASCADE, related_name="responses")
    donor = models.ForeignKey(
        "accounts.DonorProfile", on_delete=models.CASCADE, related_name="request_responses"
    )
    status = models.CharField(max_length=8, choices=Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "respons pendonor"
        verbose_name_plural = "respons pendonor"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["request", "donor"], name="response_unique_per_donor"),
        ]

    def __str__(self) -> str:
        return f"{self.donor} → {self.request}: {self.status}"
