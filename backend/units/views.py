from drf_spectacular.utils import extend_schema
from rest_framework import permissions, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import BloodUnit, DonationPolicy
from .serializers import BloodUnitSerializer, DonationPolicySerializer


@extend_schema(tags=["public"])
class BloodUnitViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BloodUnit.objects.select_related("region__parent__parent")
    serializer_class = BloodUnitSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class DonationPolicyView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["public"], summary="Configurable eligibility thresholds", responses=DonationPolicySerializer
    )
    def get(self, request):
        return Response(DonationPolicySerializer(DonationPolicy.get_solo()).data)
