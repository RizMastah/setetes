from django.db.models import Prefetch, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.exceptions import DomainError
from core.permissions import (
    IsDonor,
    IsUnitStaff,
    UnitScopedQuerysetMixin,
    get_staff_unit,
    staff_unit_id,
)

from . import services
from .filters import EventFilter
from .models import Booking, DonationEvent, EventSlot
from .serializers import (
    BookingSerializer,
    EventDetailSerializer,
    EventListSerializer,
    StaffBookingSerializer,
    StaffEventSerializer,
    StaffSlotSerializer,
)

REGION_CHAIN = ("region__parent__parent",)


def with_capacity(qs):
    return qs.annotate(
        total_capacity=Coalesce(Sum("slots__capacity"), 0),
        remaining_slots=Coalesce(Sum("slots__capacity"), 0) - Coalesce(Sum("slots__booked_count"), 0),
    )


@extend_schema_view(
    list=extend_schema(
        tags=["public"],
        summary="Upcoming published donation events",
        parameters=[OpenApiParameter("include_past", bool, description="Include past events.")],
    ),
    retrieve=extend_schema(tags=["public"], summary="Event detail with slots"),
)
class EventViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.AllowAny]
    filterset_class = EventFilter
    ordering_fields = ("date", "start_time")

    def get_queryset(self):
        qs = DonationEvent.objects.filter(
            status__in=[DonationEvent.Status.PUBLISHED, DonationEvent.Status.COMPLETED]
        ).select_related("unit", *REGION_CHAIN)
        if self.action == "list":
            if self.request.query_params.get("include_past") not in ("1", "true", "True"):
                qs = qs.filter(date__gte=timezone.localdate(), status=DonationEvent.Status.PUBLISHED)
        else:
            qs = qs.prefetch_related(Prefetch("slots", queryset=EventSlot.objects.order_by("start_time")))
        return with_capacity(qs).order_by("date", "start_time")

    def get_serializer_class(self):
        return EventDetailSerializer if self.action == "retrieve" else EventListSerializer


def _booking_qs():
    return Booking.objects.select_related(
        "slot__event", "event__unit", *(f"event__{p}" for p in REGION_CHAIN)
    )


@extend_schema_view(
    list=extend_schema(tags=["donor"], summary="My bookings"),
    retrieve=extend_schema(tags=["donor"], summary="One of my bookings"),
    create=extend_schema(
        tags=["donor"],
        summary="Book a slot",
        description=(
            "Fails with `not_eligible`, `already_booked`, `slot_full`, `event_not_open` or "
            "`slot_started`. Overbooking is prevented with `select_for_update` and a database check."
        ),
    ),
)
class BookingViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    queryset = Booking.objects.none()  # for schema generation
    serializer_class = BookingSerializer
    permission_classes = [IsDonor]
    filterset_fields = ("status",)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Booking.objects.none()
        return (
            _booking_qs()
            .filter(donor=self.request.user.donor_profile)
            .order_by("event__date", "slot__start_time")
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = services.book_slot(request.user.donor_profile, serializer.validated_data["slot"].pk)
        booking = self.get_queryset().get(pk=booking.pk)
        return Response(self.get_serializer(booking).data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["donor"], summary="Cancel my booking", request=None, responses=BookingSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = services.cancel_booking(self.get_object())
        return Response(self.get_serializer(self.get_queryset().get(pk=booking.pk)).data)


# --- staff -----------------------------------------------------------------


@extend_schema(tags=["staff"])
class StaffEventViewSet(UnitScopedQuerysetMixin, viewsets.ModelViewSet):
    queryset = DonationEvent.objects.prefetch_related("slots").order_by("-date")
    serializer_class = StaffEventSerializer
    permission_classes = [IsUnitStaff]
    filterset_fields = ("status", "date")

    def perform_create(self, serializer):
        serializer.save(unit=get_staff_unit(self.request.user))


@extend_schema(tags=["staff"])
class StaffSlotViewSet(UnitScopedQuerysetMixin, viewsets.ModelViewSet):
    queryset = EventSlot.objects.select_related("event")
    serializer_class = StaffSlotSerializer
    permission_classes = [IsUnitStaff]
    unit_field = "event__unit"
    filterset_fields = ("event",)

    def _check_event(self, serializer):
        event = serializer.validated_data.get("event")
        if event and not self.request.user.is_superuser and event.unit_id != staff_unit_id(self.request.user):
            raise DomainError("forbidden_event", "Acara ini milik unit lain.", status_code=403)

    def perform_create(self, serializer):
        self._check_event(serializer)
        serializer.save()

    def perform_update(self, serializer):
        self._check_event(serializer)
        serializer.save()

    def perform_destroy(self, instance):
        if instance.booked_count:
            raise DomainError("slot_has_bookings", "Slot yang sudah punya booking tidak bisa dihapus.")
        instance.delete()


@extend_schema(tags=["staff"])
class StaffBookingViewSet(UnitScopedQuerysetMixin, viewsets.ReadOnlyModelViewSet):
    queryset = Booking.objects.select_related("donor", "slot", "event").order_by("slot__start_time")
    serializer_class = StaffBookingSerializer
    permission_classes = [IsUnitStaff]
    unit_field = "event__unit"
    filterset_fields = ("event", "status", "slot")

    @extend_schema(summary="Check in a booking", request=None)
    @action(detail=True, methods=["post"], url_path="check-in")
    def check_in(self, request, pk=None):
        return Response(self.get_serializer(services.check_in(self.get_object())).data)

    @extend_schema(summary="Mark a booking as no-show", request=None)
    @action(detail=True, methods=["post"], url_path="no-show")
    def no_show(self, request, pk=None):
        return Response(self.get_serializer(services.mark_no_show(self.get_object())).data)
