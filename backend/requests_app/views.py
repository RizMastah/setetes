from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.blood import CAN_GIVE_TO, UNKNOWN_BLOOD_TYPE
from core.exceptions import DomainError
from core.permissions import IsDonor, IsUnitStaff, UnitScopedQuerysetMixin, get_staff_unit
from events.models import Booking

from .models import RequestResponse, UrgentRequest
from .serializers import (
    DonorUrgentRequestSerializer,
    ResponderSerializer,
    RespondSerializer,
    StaffUrgentRequestSerializer,
)


@extend_schema_view(
    list=extend_schema(
        tags=["donor"],
        summary="Open urgent requests I can help with",
        description="Open requests in my city or a neighboring city that my blood type can give to.",
    ),
    retrieve=extend_schema(tags=["donor"]),
)
class DonorUrgentRequestViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DonorUrgentRequestSerializer
    permission_classes = [IsDonor]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UrgentRequest.objects.none()
        donor = self.request.user.donor_profile
        if donor.blood_type == UNKNOWN_BLOOD_TYPE:
            return UrgentRequest.objects.none()
        city = donor.region.city
        city_ids = [city.pk, *city.neighbors.values_list("pk", flat=True)]
        return (
            UrgentRequest.objects.filter(
                status=UrgentRequest.Status.OPEN,
                deadline__gt=timezone.now(),  # hide expired ones even before the expiry task runs
                blood_type__in=CAN_GIVE_TO[donor.blood_type],
            )
            .filter(
                Q(unit__region_id__in=city_ids)
                | Q(unit__region__parent_id__in=city_ids)
                | Q(unit__region__parent__parent_id__in=city_ids)
            )
            .select_related("unit")
            .prefetch_related(
                Prefetch(
                    "responses",
                    queryset=RequestResponse.objects.filter(donor=donor),
                    to_attr="my_responses",
                )
            )
        )

    @extend_schema(tags=["donor"], summary="Respond to an urgent request", request=RespondSerializer)
    @action(detail=True, methods=["post"])
    def respond(self, request, pk=None):
        urgent = self.get_object()
        serializer = RespondSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        RequestResponse.objects.update_or_create(
            request=urgent,
            donor=request.user.donor_profile,
            defaults={"status": serializer.validated_data["status"]},
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=urgent.pk)).data)


@extend_schema(tags=["staff"])
class StaffUrgentRequestViewSet(
    UnitScopedQuerysetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = UrgentRequest.objects.annotate(
        coming_count=Count("responses", filter=Q(responses__status=RequestResponse.Status.COMING))
    )
    serializer_class = StaffUrgentRequestSerializer
    permission_classes = [IsUnitStaff]
    filterset_fields = ("status", "blood_type", "component")

    def perform_create(self, serializer):
        from .tasks import notify_urgent_request

        urgent = serializer.save(unit=get_staff_unit(self.request.user), created_by=self.request.user)
        transaction.on_commit(lambda: notify_urgent_request.delay(urgent.pk))

    def perform_update(self, serializer):
        new_status = serializer.validated_data.get("status")
        if (
            new_status
            and serializer.instance.status != UrgentRequest.Status.OPEN
            and new_status != serializer.instance.status
        ):
            raise DomainError("request_closed", "Permintaan yang sudah ditutup tidak bisa dibuka lagi.")
        serializer.save()

    @extend_schema(summary="Donors who responded", responses=ResponderSerializer(many=True))
    @action(detail=True, methods=["get"])
    def responses(self, request, pk=None):
        urgent = self.get_object()
        responses = urgent.responses.select_related("donor")
        visible = set(
            Booking.objects.filter(
                event__unit_id=urgent.unit_id, donor_id__in=responses.values("donor_id")
            ).values_list("donor_id", flat=True)
        )
        serializer = ResponderSerializer(responses, many=True, context={"phone_visible_donor_ids": visible})
        return Response(serializer.data)
