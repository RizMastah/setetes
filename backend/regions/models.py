from django.db import models
from django.db.models import Q


class Region(models.Model):
    """City → Kecamatan → Kelurahan hierarchy."""

    class Level(models.TextChoices):
        CITY = "city", "Kota/Kabupaten"
        KECAMATAN = "kecamatan", "Kecamatan"
        KELURAHAN = "kelurahan", "Kelurahan"

    name = models.CharField(max_length=120)
    level = models.CharField(max_length=10, choices=Level.choices)
    parent = models.ForeignKey(
        "self", null=True, blank=True, related_name="children", on_delete=models.CASCADE
    )
    # Cities next to each other, used to widen urgent-request matching.
    neighbors = models.ManyToManyField("self", blank=True, symmetrical=True)

    class Meta:
        verbose_name = "wilayah"
        verbose_name_plural = "wilayah"
        ordering = ["level", "name"]
        constraints = [
            models.CheckConstraint(
                name="region_city_has_no_parent",
                condition=(
                    Q(level="city", parent__isnull=True) | (~Q(level="city") & Q(parent__isnull=False))
                ),
            ),
            models.UniqueConstraint(fields=["parent", "name"], name="region_unique_name_per_parent"),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def city(self) -> "Region":
        """The city this region belongs to (itself if it is a city)."""
        node = self
        while node.parent_id is not None:
            node = node.parent
        return node
