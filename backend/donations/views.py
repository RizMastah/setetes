from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, mixins, viewsets

from core.permissions import IsDonor, IsUnitStaff, UnitScopedQuerysetMixin, get_staff_unit

from .models import Donation
from .serializers import MyDonationSerializer, StaffDonationSerializer
from .services import record_donation


@extend_schema(tags=["me"], summary="My donation history")
class MyDonationsView(generics.ListAPIView):
    serializer_class = MyDonationSerializer
    permission_classes = [IsDonor]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Donation.objects.none()
        return Donation.objects.filter(donor=self.request.user.donor_profile).select_related("unit", "event")


@extend_schema_view(
    list=extend_schema(tags=["staff"], summary="Donations recorded at my unit"),
    retrieve=extend_schema(tags=["staff"]),
    create=extend_schema(
        tags=["staff"],
        summary="Record a donation",
        description=(
            "Completed donations need `volume_ml`. Deferrals need `deferral_until` and a "
            "`deferral_reason` category; no free-text medical notes are stored."
        ),
    ),
)
class StaffDonationViewSet(
    UnitScopedQuerysetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Donation.objects.select_related("donor", "event")
    serializer_class = StaffDonationSerializer
    permission_classes = [IsUnitStaff]
    filterset_fields = ("outcome", "component", "date", "event")

    def perform_create(self, serializer):
        data = dict(serializer.validated_data)
        donor = data.pop("donor")
        serializer.instance = record_donation(
            recorded_by=self.request.user, unit=get_staff_unit(self.request.user), donor=donor, **data
        )
