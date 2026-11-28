from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.privacy import mask_phone
from regions.models import Region

from .models import DonorProfile, User


class RegionBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Region
        fields = ("id", "name", "level")


class DonorProfileSerializer(serializers.ModelSerializer):
    """The donor's own profile. ``phone`` is write-only; responses show it masked."""

    email = serializers.EmailField(source="user.email", read_only=True)
    phone = serializers.CharField(write_only=True, required=False, allow_blank=True, max_length=16)
    phone_masked = serializers.SerializerMethodField()
    region = serializers.PrimaryKeyRelatedField(queryset=Region.objects.filter(level="kelurahan"))
    region_detail = serializers.SerializerMethodField()

    class Meta:
        model = DonorProfile
        fields = (
            "id",
            "email",
            "full_name",
            "birth_date",
            "sex",
            "blood_type",
            "weight_kg",
            "region",
            "region_detail",
            "phone",
            "phone_masked",
            "consent_notifications",
            "next_eligible_date",
        )
        read_only_fields = ("next_eligible_date",)

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_phone_masked(self, obj: DonorProfile) -> str | None:
        return mask_phone(obj.phone)

    @extend_schema_field(RegionBriefSerializer(many=True))
    def get_region_detail(self, obj: DonorProfile) -> list[dict]:
        """Kelurahan → kecamatan → city."""
        chain, node = [], obj.region
        while node is not None:
            chain.append(RegionBriefSerializer(node).data)
            node = node.parent
        return chain

    def validate_phone(self, value: str) -> str:
        from .models import phone_validator

        if value:
            phone_validator(value)
        return value

    def validate_birth_date(self, value):
        if value >= timezone.localdate():
            raise serializers.ValidationError("Tanggal lahir harus di masa lalu.")
        return value


class RegisterSerializer(DonorProfileSerializer):
    email = serializers.EmailField(write_only=True)
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})

    class Meta(DonorProfileSerializer.Meta):
        fields = (*DonorProfileSerializer.Meta.fields, "password")

    def validate_email(self, value: str) -> str:
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Email ini sudah terdaftar.")
        return value

    def validate(self, attrs):
        validate_password(attrs["password"], User(email=attrs["email"]))
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        from donations.services import refresh_next_eligible_date

        email = validated_data.pop("email")
        password = validated_data.pop("password")
        user = User.objects.create_user(email=email, password=password)
        profile = DonorProfile.objects.create(user=user, **validated_data)
        refresh_next_eligible_date(profile)
        return profile

    def to_representation(self, instance):
        return DonorProfileSerializer(instance, context=self.context).data


class EligibilitySerializer(serializers.Serializer):
    eligible = serializers.BooleanField()
    next_eligible_date = serializers.DateField(allow_null=True)
    days_until_eligible = serializers.IntegerField(allow_null=True)
    reasons = serializers.ListField(child=serializers.CharField())
    checked_on = serializers.DateField()
    policy = serializers.DictField(help_text="Configurable demo thresholds used for this check.")


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class MeSerializer(serializers.Serializer):
    """Who is logged in and which role they have."""

    id = serializers.IntegerField()
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=["donor", "staff", "admin", "user"])
    donor_profile = DonorProfileSerializer(allow_null=True)
