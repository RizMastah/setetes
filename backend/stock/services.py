from django.db import transaction
from django.utils import timezone

from .models import StockLevel, StockLevelHistory


@transaction.atomic
def set_stock(*, unit, blood_type: str, component: str, quantity: int, user=None, at=None) -> StockLevel:
    """Set the stock level and append a history row."""
    level, _ = StockLevel.objects.select_for_update().get_or_create(
        unit=unit, blood_type=blood_type, component=component
    )
    level.quantity = quantity
    level.updated_by = user
    level.save()
    record_history(level, user=user, at=at)
    return level


def record_history(level: StockLevel, *, user=None, at=None) -> StockLevelHistory:
    return StockLevelHistory.objects.create(
        unit_id=level.unit_id,
        blood_type=level.blood_type,
        component=level.component,
        quantity=level.quantity,
        recorded_at=at or timezone.now(),
        recorded_by=user,
    )
