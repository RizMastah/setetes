from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from core.blood import Component, DonorBloodType


class Donation(models.Model):
    """A donation attempt recorded by staff.

    When a donor deletes their account, ``donor`` becomes NULL and the row is
    kept as an anonymized statistic.
    """

    class Outcome(models.TextChoices):
        COMPLETED = "completed", "Berhasil"
        DEFERRED = "deferred", "Ditunda"

    class DeferralReason(models.TextChoices):
        LOW_HB = "low_hb", "Hemoglobin rendah"
        BLOOD_PRESSURE = "blood_pressure", "Tekanan darah"
        RECENT_ILLNESS = "recent_illness", "Baru sakit"
        OTHER = "other", "Lainnya"

    donor = models.ForeignKey(
        "accounts.DonorProfile",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="donations",
    )
    unit = models.ForeignKey("units.BloodUnit", on_delete=models.PROTECT, related_name="donations")
    event = models.ForeignKey(
        "events.DonationEvent", null=True, blank=True, on_delete=models.SET_NULL, related_name="donations"
    )
    booking = models.OneToOneField(
        "events.Booking", null=True, blank=True, on_delete=models.SET_NULL, related_name="donation"
    )
    date = models.DateField(db_index=True)
    component = models.CharField(max_length=3, choices=Component.choices, default=Component.WB)
    volume_ml = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(1000)]
    )
    # Snapshot so anonymized rows still count towards per-type statistics.
    blood_type = models.CharField(max_length=7, choices=DonorBloodType.choices, blank=True)
    outcome = models.CharField(max_length=9, choices=Outcome.choices, default=Outcome.COMPLETED)
    deferral_until = models.DateField(null=True, blank=True)
    deferral_reason = models.CharField(max_length=20, choices=DeferralReason.choices, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "donasi"
        verbose_name_plural = "donasi"
        ordering = ["-date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                name="donation_outcome_fields_consistent",
                condition=(
                    Q(
                        outcome="completed",
                        volume_ml__isnull=False,
                        deferral_until__isnull=True,
                        deferral_reason="",
                    )
                    | (Q(outcome="deferred", deferral_until__isnull=False) & ~Q(deferral_reason=""))
                ),
            ),
            models.CheckConstraint(
                name="donation_deferral_after_date",
                condition=Q(deferral_until__isnull=True) | Q(deferral_until__gt=models.F("date")),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.donor or 'anonim'} · {self.date} · {self.get_outcome_display()}"
