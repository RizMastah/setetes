from datetime import timedelta

from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from units.models import DonationPolicy
from units.serializers import BloodUnitBriefSerializer

from .models import Booking, DonationEvent, EventSlot


class SlotSerializer(serializers.ModelSerializer):
    remaining = serializers.IntegerField(read_only=True)
    is_full = serializers.SerializerMethodField()

    class Meta:
        model = EventSlot
        fields = ("id", "start_time", "capacity", "booked_count", "remaining", "is_full")
        read_only_fields = ("booked_count",)

    def get_is_full(self, obj: EventSlot) -> bool:
        return obj.remaining == 0


def _region_names(region) -> dict:
    """Kelurahan/kecamatan/city names for an event or unit region."""
    names = {"kelurahan": None, "kecamatan": None, "city": None}
    node = region
    while node is not None:
        names[node.level] = node.name
        node = node.parent
    return names


class EventListSerializer(serializers.ModelSerializer):
    unit = BloodUnitBriefSerializer(read_only=True)
    area = serializers.SerializerMethodField()
    total_capacity = serializers.IntegerField(read_only=True)
    remaining_slots = serializers.IntegerField(read_only=True)

    class Meta:
        model = DonationEvent
        fields = (
            "id",
            "title",
            "unit",
            "location_name",
            "address",
            "region",
            "area",
            "date",
            "start_time",
            "end_time",
            "status",
            "total_capacity",
            "remaining_slots",
        )

    @extend_schema_field(
        {
            "type": "object",
            "properties": {
                "kelurahan": {"type": "string", "nullable": True},
                "kecamatan": {"type": "string", "nullable": True},
                "city": {"type": "string", "nullable": True},
            },
        }
    )
    def get_area(self, obj: DonationEvent) -> dict:
        return _region_names(obj.region)


class EventDetailSerializer(EventListSerializer):
    slots = SlotSerializer(many=True, read_only=True)

    class Meta(EventListSerializer.Meta):
        fields = (*EventListSerializer.Meta.fields, "map_url", "slots")


class BookingSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventSlot
        fields = ("id", "start_time")


class BookingSerializer(serializers.ModelSerializer):
    """A donor's own booking."""

    slot = BookingSlotSerializer(read_only=True)
    slot_id = serializers.PrimaryKeyRelatedField(
        queryset=EventSlot.objects.all(), source="slot", write_only=True
    )
    event = EventListSerializer(read_only=True)
    can_cancel = serializers.SerializerMethodField()
    cancel_deadline = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = (
            "id",
            "status",
            "slot",
            "slot_id",
            "event",
            "created_at",
            "can_cancel",
            "cancel_deadline",
        )
        read_only_fields = ("status", "created_at")

    def _deadline(self, obj: Booking):
        hours = self.context.get("cutoff_hours")
        if hours is None:
            hours = DonationPolicy.get_solo().cancellation_cutoff_hours
            self.context["cutoff_hours"] = hours
        return obj.slot.starts_at - timedelta(hours=hours)

    @extend_schema_field(serializers.DateTimeField())
    def get_cancel_deadline(self, obj: Booking):
        return self._deadline(obj)

    def get_can_cancel(self, obj: Booking) -> bool:
        return obj.status == Booking.Status.BOOKED and timezone.now() <= self._deadline(obj)


class StaffDonorSerializer(serializers.Serializer):
    """Donor details for staff. The phone is shown because the donor booked with this unit."""

    id = serializers.IntegerField()
    full_name = serializers.CharField()
    blood_type = serializers.CharField()
    sex = serializers.CharField()
    phone = serializers.CharField(allow_null=True)


class StaffBookingSerializer(serializers.ModelSerializer):
    donor = serializers.SerializerMethodField()
    slot = BookingSlotSerializer(read_only=True)
    event_id = serializers.IntegerField(read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True)

    class Meta:
        model = Booking
        fields = ("id", "status", "donor", "slot", "event_id", "event_title", "created_at", "checked_in_at")
        read_only_fields = fields

    @extend_schema_field(StaffDonorSerializer)
    def get_donor(self, obj: Booking) -> dict:
        d = obj.donor
        return {
            "id": d.pk,
            "full_name": d.full_name,
            "blood_type": d.blood_type,
            "sex": d.sex,
            "phone": d.phone or None,
        }


class StaffEventSerializer(serializers.ModelSerializer):
    slots = SlotSerializer(many=True, read_only=True)

    class Meta:
        model = DonationEvent
        fields = (
            "id",
            "unit",
            "title",
            "location_name",
            "address",
            "region",
            "date",
            "start_time",
            "end_time",
            "status",
            "map_url",
            "slots",
        )
        read_only_fields = ("unit",)

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"end_time": "Jam selesai harus setelah jam mulai."})
        return attrs


class StaffSlotSerializer(serializers.ModelSerializer):
    remaining = serializers.IntegerField(read_only=True)

    class Meta:
        model = EventSlot
        fields = ("id", "event", "start_time", "capacity", "booked_count", "remaining")
        read_only_fields = ("booked_count",)

    def validate_capacity(self, value):
        if self.instance and value < self.instance.booked_count:
            raise serializers.ValidationError("Kapasitas tidak boleh lebih kecil dari jumlah booking.")
        return value
