from django.utils import timezone
from rest_framework import serializers

from accounts.models import DonorProfile
from events.models import Booking

from .models import Donation


class MyDonationSerializer(serializers.ModelSerializer):
    unit_name = serializers.CharField(source="unit.name", read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True, allow_null=True)

    class Meta:
        model = Donation
        fields = (
            "id",
            "date",
            "unit_name",
            "event_title",
            "component",
            "volume_ml",
            "outcome",
            "deferral_until",
            "deferral_reason",
        )
        read_only_fields = fields


class StaffDonationSerializer(serializers.ModelSerializer):
    donor = serializers.PrimaryKeyRelatedField(queryset=DonorProfile.objects.all())
    booking = serializers.PrimaryKeyRelatedField(
        queryset=Booking.objects.select_related("event"), required=False, allow_null=True
    )
    donor_name = serializers.CharField(source="donor.full_name", read_only=True, allow_null=True)

    class Meta:
        model = Donation
        fields = (
            "id",
            "donor",
            "donor_name",
            "booking",
            "event",
            "date",
            "component",
            "volume_ml",
            "outcome",
            "deferral_until",
            "deferral_reason",
            "blood_type",
            "created_at",
        )
        read_only_fields = ("blood_type", "created_at", "event")
        extra_kwargs = {"date": {"required": False}}

    def validate(self, attrs):
        outcome = attrs.get("outcome", Donation.Outcome.COMPLETED)
        if outcome == Donation.Outcome.COMPLETED:
            if not attrs.get("volume_ml"):
                raise serializers.ValidationError({"volume_ml": "Wajib diisi untuk donor yang berhasil."})
            if attrs.get("deferral_until") or attrs.get("deferral_reason"):
                raise serializers.ValidationError({"deferral_until": "Hanya untuk donor yang ditunda."})
        else:
            errors = {}
            if not attrs.get("deferral_until"):
                errors["deferral_until"] = "Wajib diisi untuk donor yang ditunda."
            if not attrs.get("deferral_reason"):
                errors["deferral_reason"] = "Pilih kategori alasan penundaan."
            if attrs.get("volume_ml"):
                errors["volume_ml"] = "Tidak diisi untuk donor yang ditunda."
            if errors:
                raise serializers.ValidationError(errors)
        if not attrs.get("date") and not attrs.get("booking"):
            raise serializers.ValidationError({"date": "Wajib diisi jika tidak ada booking."})
        date = attrs.get("date") or attrs["booking"].event.date
        if date > timezone.localdate():
            raise serializers.ValidationError({"date": "Tanggal donor tidak boleh di masa depan."})
        if attrs.get("deferral_until") and attrs["deferral_until"] <= date:
            raise serializers.ValidationError({"deferral_until": "Harus setelah tanggal donor."})
        return attrs
