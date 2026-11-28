"""Role-based DRF permission classes."""

from rest_framework.permissions import BasePermission


def staff_unit_id(user) -> int | None:
    """The blood unit a staff user belongs to, or None."""
    profile = getattr(user, "staff_profile", None)
    return profile.unit_id if profile else None


def get_staff_unit(user):
    """The staff user's ``BloodUnit``; raises a 403 domain error if they have none."""
    from core.exceptions import DomainError
    from units.models import BloodUnit

    unit_id = staff_unit_id(user)
    if unit_id is None:
        raise DomainError("no_unit", "Akun ini tidak terhubung ke unit mana pun.", status_code=403)
    return BloodUnit.objects.get(pk=unit_id)


def is_unit_staff(user) -> bool:
    return bool(user and user.is_authenticated and (user.is_superuser or staff_unit_id(user)))


class IsDonor(BasePermission):
    """Authenticated user with a donor profile."""

    message = "Fitur ini hanya untuk pendonor yang sudah masuk."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and hasattr(user, "donor_profile"))


class IsUnitStaff(BasePermission):
    """Staff of a blood unit (or a superuser)."""

    message = "Fitur ini hanya untuk staf unit donor darah."

    def has_permission(self, request, view) -> bool:
        return is_unit_staff(request.user)


class UnitScopedQuerysetMixin:
    """Limit a staff viewset's queryset to the user's unit.

    Set ``unit_field`` to the lookup path from the model to ``BloodUnit``.
    Superusers see everything.
    """

    unit_field = "unit"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        return qs.filter(**{f"{self.unit_field}_id": staff_unit_id(user)})
