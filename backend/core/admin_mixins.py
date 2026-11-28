"""Admin helpers that keep staff inside their own blood unit."""

from core.permissions import staff_unit_id


class UnitScopedAdmin:
    """ModelAdmin mixin: staff see and edit only their unit's rows.

    ``unit_field`` is the lookup path from the model to ``BloodUnit``.
    When the model has a direct ``unit`` FK, new rows get the staff's unit.
    """

    unit_field = "unit"

    def _unit_id(self, request):
        return None if request.user.is_superuser else staff_unit_id(request.user)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        unit_id = staff_unit_id(request.user)
        if unit_id is None:
            return qs.none()
        return qs.filter(**{f"{self.unit_field}_id": unit_id})

    def get_exclude(self, request, obj=None):
        exclude = list(super().get_exclude(request, obj) or [])
        if not request.user.is_superuser and self.unit_field == "unit":
            exclude.append("unit")
        return exclude

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser and self.unit_field == "unit" and not change:
            obj.unit_id = staff_unit_id(request.user)
        super().save_model(request, obj, form, change)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        unit_id = self._unit_id(request)
        if unit_id is not None:
            related = db_field.related_model
            if related._meta.label == "units.BloodUnit":
                kwargs["queryset"] = related.objects.filter(pk=unit_id)
            elif related._meta.label == "events.DonationEvent":
                kwargs["queryset"] = related.objects.filter(unit_id=unit_id)
            elif related._meta.label == "events.Booking" or related._meta.label == "events.EventSlot":
                kwargs["queryset"] = related.objects.filter(event__unit_id=unit_id)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class SuperuserOnlyAdmin:
    """Hide a model from unit staff entirely."""

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
