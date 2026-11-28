from django.conf import settings
from django.db import models

from core.blood import BloodType, Component

from .thresholds import stock_status


class StockLevel(models.Model):
    """Current number of bags per unit, blood type and component."""

    unit = models.ForeignKey("units.BloodUnit", on_delete=models.CASCADE, related_name="stock_levels")
    blood_type = models.CharField(max_length=3, choices=BloodType.choices)
    component = models.CharField(max_length=3, choices=Component.choices)
    quantity = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "stok darah"
        verbose_name_plural = "stok darah"
        ordering = ["unit", "blood_type", "component"]
        constraints = [
            models.UniqueConstraint(
                fields=["unit", "blood_type", "component"], name="stock_unique_unit_type_component"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.unit} {self.blood_type} {self.component}: {self.quantity}"

    @property
    def status(self) -> str:
        return stock_status(self.quantity, self.unit.stock_low_threshold, self.unit.stock_critical_threshold)


class StockLevelHistory(models.Model):
    """Append-only log of every stock change, used for charts."""

    unit = models.ForeignKey("units.BloodUnit", on_delete=models.CASCADE, related_name="stock_history")
    blood_type = models.CharField(max_length=3, choices=BloodType.choices)
    component = models.CharField(max_length=3, choices=Component.choices)
    quantity = models.PositiveIntegerField()
    recorded_at = models.DateTimeField(db_index=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "riwayat stok"
        verbose_name_plural = "riwayat stok"
        ordering = ["-recorded_at"]
        indexes = [models.Index(fields=["unit", "blood_type", "component", "recorded_at"])]

    def __str__(self) -> str:
        when = f"{self.recorded_at:%Y-%m-%d %H:%M}"
        return f"{self.unit} {self.blood_type} {self.component}: {self.quantity} @ {when}"
