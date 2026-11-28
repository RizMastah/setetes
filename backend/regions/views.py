from rest_framework import permissions, viewsets

from .models import Region
from .serializers import RegionSerializer


class RegionViewSet(viewsets.ReadOnlyModelViewSet):
    """Region hierarchy. Filter by `level` and `parent`."""

    queryset = Region.objects.all()
    serializer_class = RegionSerializer
    permission_classes = [permissions.AllowAny]
    filterset_fields = ("level", "parent")
    pagination_class = None
