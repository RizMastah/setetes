from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Q

from core.admin_mixins import SuperuserOnlyAdmin
from core.permissions import staff_unit_id
from core.privacy import mask_phone

from .models import DonorProfile, StaffProfile, User


@admin.register(User)
class UserAdmin(SuperuserOnlyAdmin, BaseUserAdmin):
    ordering = ("email",)
    list_display = ("email", "is_staff", "is_superuser", "is_active", "date_joined")
    search_fields = ("email",)
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),)


@admin.register(DonorProfile)
class DonorProfileAdmin(admin.ModelAdmin):
    """Staff see only donors who booked or donated with their unit."""

    list_display = ("full_name", "blood_type", "sex", "region", "phone_display", "next_eligible_date")
    list_filter = ("blood_type", "sex", "consent_notifications")
    search_fields = ("full_name", "user__email")
    autocomplete_fields = ("region",)
    readonly_fields = ("next_eligible_date",)

    def get_queryset(self, request):
        qs = super().get_queryset(request).select_related("region", "user")
        if request.user.is_superuser:
            return qs
        unit_id = staff_unit_id(request.user)
        return qs.filter(Q(bookings__event__unit_id=unit_id) | Q(donations__unit_id=unit_id)).distinct()

    @admin.display(description="Phone")
    def phone_display(self, obj):
        # Masked in lists; the full number is on the change page, which staff
        # can only open for donors who booked or donated with their unit.
        return mask_phone(obj.phone) or "—"

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(StaffProfile)
class StaffProfileAdmin(SuperuserOnlyAdmin, admin.ModelAdmin):
    list_display = ("user", "unit")
    list_filter = ("unit",)
    autocomplete_fields = ("user",)
