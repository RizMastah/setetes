from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q


class BloodUnit(models.Model):
    """A blood donation unit (UDD). Demo units are fictional."""

    name = models.CharField(max_length=150, unique=True)
    address = models.CharField(max_length=255)
    region = models.ForeignKey("regions.Region", on_delete=models.PROTECT, related_name="units")
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    opening_hours = models.CharField(max_length=150, blank=True)
    # Stock thresholds (bags). quantity <= critical → critical; <= low → low.
    stock_low_threshold = models.PositiveIntegerField(default=10)
    stock_critical_threshold = models.PositiveIntegerField(default=4)

    class Meta:
        verbose_name = "unit donor darah"
        verbose_name_plural = "unit donor darah"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                name="unit_critical_below_low",
                condition=Q(stock_critical_threshold__lt=F("stock_low_threshold")),
            ),
        ]

    def __str__(self) -> str:
        return self.name


class DonationPolicy(models.Model):
    """Admin-editable eligibility and operational thresholds (singleton).

    Defaults are demo values and must be verified against current Indonesian
    regulation before real use. The UI labels them as configurable.
    """

    min_age = models.PositiveSmallIntegerField(default=17)
    max_age = models.PositiveSmallIntegerField(default=60)
    min_weight_kg = models.PositiveSmallIntegerField(default=45)
    component_min_weight_kg = models.JSONField(
        default=dict,
        blank=True,
        help_text='Per-component overrides, e.g. {"TC": 55}. Empty means min_weight_kg for all.',
    )
    interval_days = models.PositiveSmallIntegerField(
        default=60, validators=[MinValueValidator(1)], help_text="Days between whole-blood donations."
    )
    max_donations_per_12_months = models.PositiveSmallIntegerField(
        default=5, validators=[MinValueValidator(1)]
    )
    cancellation_cutoff_hours = models.PositiveSmallIntegerField(default=12)
    urgent_cooldown_days = models.PositiveSmallIntegerField(
        default=7, help_text="A donor gets at most one urgent notification per this many days."
    )
    urgent_min_matches = models.PositiveSmallIntegerField(
        default=20,
        validators=[MinValueValidator(1), MaxValueValidator(10_000)],
        help_text="Widen to neighboring cities when fewer donors than this match.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "aturan donor"
        verbose_name_plural = "aturan donor"
        constraints = [
            models.CheckConstraint(name="policy_age_range_valid", condition=Q(min_age__lt=F("max_age"))),
            models.CheckConstraint(name="policy_singleton", condition=Q(id=1)),
        ]

    def __str__(self) -> str:
        return "Aturan donor"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls) -> "DonationPolicy":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def to_policy(self):
        """Convert to the pure ``Policy`` value used by the eligibility engine."""
        from donations.eligibility import Policy

        return Policy(
            min_age=self.min_age,
            max_age=self.max_age,
            min_weight_kg=self.min_weight_kg,
            component_min_weight_kg=dict(self.component_min_weight_kg or {}),
            interval_days=self.interval_days,
            max_donations_per_12_months=self.max_donations_per_12_months,
        )
