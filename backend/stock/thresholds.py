"""Stock status from per-unit thresholds (pure)."""

SAFE = "safe"
LOW = "low"
CRITICAL = "critical"


def stock_status(quantity: int, low_threshold: int, critical_threshold: int) -> str:
    """``critical`` if quantity ≤ critical threshold, ``low`` if ≤ low threshold, else ``safe``."""
    if critical_threshold >= low_threshold:
        raise ValueError("critical_threshold must be below low_threshold")
    if quantity <= critical_threshold:
        return CRITICAL
    if quantity <= low_threshold:
        return LOW
    return SAFE
