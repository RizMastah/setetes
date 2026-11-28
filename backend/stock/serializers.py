from rest_framework import serializers

from core.blood import BloodType, Component

from .models import StockLevel, StockLevelHistory


class StockLevelSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(choices=["safe", "low", "critical"], read_only=True)

    class Meta:
        model = StockLevel
        fields = ("blood_type", "component", "quantity", "status", "updated_at")


class UnitStockSerializer(serializers.Serializer):
    """Latest stock of one unit for the public board."""

    unit_id = serializers.IntegerField()
    unit_name = serializers.CharField()
    city = serializers.CharField()
    low_threshold = serializers.IntegerField()
    critical_threshold = serializers.IntegerField()
    updated_at = serializers.DateTimeField(allow_null=True)
    is_stale = serializers.BooleanField(help_text="True if not updated in the last 24 hours.")
    levels = StockLevelSerializer(many=True)


class StockHistoryPointSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockLevelHistory
        fields = ("blood_type", "component", "quantity", "recorded_at")


class StockUpdateSerializer(serializers.Serializer):
    blood_type = serializers.ChoiceField(choices=BloodType.choices)
    component = serializers.ChoiceField(choices=Component.choices)
    quantity = serializers.IntegerField(min_value=0, max_value=100_000)
