"""Blood types, components, and red-cell compatibility.

The compatibility table is the single source of truth for urgent-request
matching. ``CAN_GIVE_TO[donor]`` lists every recipient type the donor's red
cells are compatible with.
"""

from django.db import models


class BloodType(models.TextChoices):
    A_POS = "A+", "A+"
    A_NEG = "A-", "A−"
    B_POS = "B+", "B+"
    B_NEG = "B-", "B−"
    AB_POS = "AB+", "AB+"
    AB_NEG = "AB-", "AB−"
    O_POS = "O+", "O+"
    O_NEG = "O-", "O−"


UNKNOWN_BLOOD_TYPE = "unknown"


class DonorBloodType(models.TextChoices):
    """Blood types a donor can declare, including 'unknown'."""

    A_POS = "A+", "A+"
    A_NEG = "A-", "A−"
    B_POS = "B+", "B+"
    B_NEG = "B-", "B−"
    AB_POS = "AB+", "AB+"
    AB_NEG = "AB-", "AB−"
    O_POS = "O+", "O+"
    O_NEG = "O-", "O−"
    UNKNOWN = UNKNOWN_BLOOD_TYPE, "Belum tahu"


class Component(models.TextChoices):
    WB = "WB", "Whole Blood"
    PRC = "PRC", "Packed Red Cells"
    TC = "TC", "Thrombocyte Concentrate"
    FFP = "FFP", "Fresh Frozen Plasma"


ALL_TYPES: tuple[str, ...] = tuple(BloodType.values)

CAN_GIVE_TO: dict[str, frozenset[str]] = {
    "O-": frozenset(ALL_TYPES),
    "O+": frozenset({"O+", "A+", "B+", "AB+"}),
    "A-": frozenset({"A-", "A+", "AB-", "AB+"}),
    "A+": frozenset({"A+", "AB+"}),
    "B-": frozenset({"B-", "B+", "AB-", "AB+"}),
    "B+": frozenset({"B+", "AB+"}),
    "AB-": frozenset({"AB-", "AB+"}),
    "AB+": frozenset({"AB+"}),
}


def can_give(donor_type: str, recipient_type: str) -> bool:
    """True if red cells of ``donor_type`` are compatible with ``recipient_type``."""
    return recipient_type in CAN_GIVE_TO.get(donor_type, frozenset())


def donor_types_for(recipient_type: str) -> frozenset[str]:
    """All donor blood types whose red cells can be given to ``recipient_type``."""
    if recipient_type not in CAN_GIVE_TO:
        raise ValueError(f"Unknown blood type: {recipient_type!r}")
    return frozenset(d for d, recipients in CAN_GIVE_TO.items() if recipient_type in recipients)
