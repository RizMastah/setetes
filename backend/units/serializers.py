from rest_framework import serializers

from .models import BloodUnit, DonationPolicy


class BloodUnitSerializer(serializers.ModelSerializer):
    city = serializers.SerializerMethodField()

    class Meta:
        model = BloodUnit
        fields = (
            "id",
            "name",
            "address",
            "region",
            "city",
            "phone",
            "email",
            "opening_hours",
            "stock_low_threshold",
            "stock_critical_threshold",
        )

    def get_city(self, obj: BloodUnit) -> str:
        return obj.region.city.name


class BloodUnitBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = BloodUnit
        fields = ("id", "name")


class DonationPolicySerializer(serializers.ModelSerializer):
    is_demo_configurable = serializers.SerializerMethodField(
        help_text="Always true: these thresholds are demo values that admins can change."
    )

    class Meta:
        model = DonationPolicy
        fields = (
            "min_age",
            "max_age",
            "min_weight_kg",
            "component_min_weight_kg",
            "interval_days",
            "max_donations_per_12_months",
            "cancellation_cutoff_hours",
            "urgent_cooldown_days",
            "updated_at",
            "is_demo_configurable",
        )

    def get_is_demo_configurable(self, obj) -> bool:
        return True
