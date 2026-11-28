"""Helpers that keep personal data out of API responses."""


def mask_phone(phone: str | None) -> str | None:
    """Mask a phone number, keeping only the first 4 and last 2 digits.

    >>> mask_phone("081234567890")
    '0812******90'
    """
    if not phone:
        return None
    digits = "".join(ch for ch in phone if ch.isdigit() or ch == "+")
    if len(digits) <= 6:
        return "*" * len(digits)
    return f"{digits[:4]}{'*' * (len(digits) - 6)}{digits[-2:]}"
