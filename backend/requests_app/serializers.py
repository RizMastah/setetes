from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.privacy import mask_phone
from units.serializers import BloodUnitBriefSerializer

from .models import RequestResponse, UrgentRequest


class DonorUrgentRequestSerializer(serializers.ModelSerializer):
    unit = BloodUnitBriefSerializer(read_only=True)
    unit_address = serializers.CharField(source="unit.address", read_only=True)
    my_response = serializers.SerializerMethodField()

    class Meta:
        model = UrgentRequest
        fields = (
            "id",
            "unit",
            "unit_address",
            "blood_type",
            "component",
            "bags_needed",
            "deadline",
            "status",
            "my_response",
        )
        read_only_fields = fields

    @extend_schema_field(serializers.ChoiceField(choices=RequestResponse.Status.choices, allow_null=True))
    def get_my_response(self, obj: UrgentRequest) -> str | None:
        responses = getattr(obj, "my_responses", None)
        return responses[0].status if responses else None


class RespondSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RequestResponse.Status.choices)


class StaffUrgentRequestSerializer(serializers.ModelSerializer):
    coming_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = UrgentRequest
        fields = (
            "id",
            "unit",
            "blood_type",
            "component",
            "bags_needed",
            "deadline",
            "status",
            "matched_count",
            "widened",
            "coming_count",
            "created_at",
        )
        read_only_fields = ("unit", "matched_count", "widened", "created_at")

    def validate_deadline(self, value):
        if self.instance is None and value <= timezone.now():
            raise serializers.ValidationError("Batas waktu harus di masa depan.")
        return value


class ResponderSerializer(serializers.ModelSerializer):
    donor_id = serializers.IntegerField(source="donor.id")
    full_name = serializers.CharField(source="donor.full_name")
    blood_type = serializers.CharField(source="donor.blood_type")
    phone = serializers.SerializerMethodField(
        help_text="Unmasked only if the donor has booked with this unit before."
    )

    class Meta:
        model = RequestResponse
        fields = ("id", "donor_id", "full_name", "blood_type", "phone", "status", "updated_at")

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_phone(self, obj: RequestResponse) -> str | None:
        visible_ids = self.context.get("phone_visible_donor_ids", set())
        phone = obj.donor.phone or None
        return phone if obj.donor_id in visible_ids else mask_phone(phone)
