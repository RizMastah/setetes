from datetime import timedelta

from django.db.models import Prefetch, Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.blood import BloodType, Component
from core.exceptions import DomainError
from core.permissions import IsUnitStaff, get_staff_unit
from units.models import BloodUnit

from .models import StockLevel, StockLevelHistory
from .serializers import (
    StockHistoryPointSerializer,
    StockLevelSerializer,
    StockUpdateSerializer,
    UnitStockSerializer,
)
from .services import set_stock

STALE_AFTER = timedelta(hours=24)


def _unit_board(unit: BloodUnit, component: str | None, now) -> dict:
    levels = [lvl for lvl in unit.stock_levels.all() if component is None or lvl.component == component]
    updated_at = max((lvl.updated_at for lvl in levels), default=None)
    return {
        "unit_id": unit.pk,
        "unit_name": unit.name,
        "city": unit.region.city.name,
        "low_threshold": unit.stock_low_threshold,
        "critical_threshold": unit.stock_critical_threshold,
        "updated_at": updated_at,
        "is_stale": updated_at is None or now - updated_at > STALE_AFTER,
        "levels": levels,
    }


class StockBoardView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["public"],
        summary="Public stock board",
        description="Latest stock per unit, blood type and component, with a computed status.",
        parameters=[
            OpenApiParameter("unit", int),
            OpenApiParameter("city", int, description="City region id"),
            OpenApiParameter("component", str, enum=Component.values),
        ],
        responses=UnitStockSerializer(many=True),
    )
    def get(self, request):
        units = BloodUnit.objects.select_related("region__parent__parent").prefetch_related(
            Prefetch("stock_levels", queryset=StockLevel.objects.select_related("unit"))
        )
        if unit := request.query_params.get("unit"):
            units = units.filter(pk=unit)
        if city := request.query_params.get("city"):
            units = units.filter(
                Q(region_id=city) | Q(region__parent_id=city) | Q(region__parent__parent_id=city)
            )
        component = request.query_params.get("component")
        if component and component not in Component.values:
            raise DomainError("invalid_component", "Komponen darah tidak dikenal.")
        now = timezone.now()
        data = [_unit_board(u, component, now) for u in units]
        return Response(UnitStockSerializer(data, many=True).data)


class StockHistoryView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["public"],
        summary="Stock history for charts",
        parameters=[
            OpenApiParameter("unit", int, required=True),
            OpenApiParameter("blood_type", str, enum=BloodType.values),
            OpenApiParameter("component", str, enum=Component.values),
            OpenApiParameter("days", int, description="Look-back window, default 30, max 180"),
        ],
        responses=StockHistoryPointSerializer(many=True),
    )
    def get(self, request):
        params = request.query_params
        if not params.get("unit"):
            raise DomainError("unit_required", "Parameter unit wajib diisi.")
        try:
            days = min(max(int(params.get("days", 30)), 1), 180)
        except ValueError as exc:
            raise DomainError("invalid_days", "Parameter days harus berupa angka.") from exc
        qs = StockLevelHistory.objects.filter(
            unit_id=params["unit"], recorded_at__gte=timezone.now() - timedelta(days=days)
        ).order_by("recorded_at")
        if bt := params.get("blood_type"):
            qs = qs.filter(blood_type=bt)
        if comp := params.get("component"):
            qs = qs.filter(component=comp)
        return Response(StockHistoryPointSerializer(qs, many=True).data)


class StaffStockView(APIView):
    permission_classes = [IsUnitStaff]

    @extend_schema(tags=["staff"], summary="My unit's stock", responses=StockLevelSerializer(many=True))
    def get(self, request):
        unit = get_staff_unit(request.user)
        levels = StockLevel.objects.filter(unit=unit).select_related("unit")
        return Response(StockLevelSerializer(levels, many=True).data)

    @extend_schema(
        tags=["staff"],
        summary="Set a stock level",
        description="Sets the number of bags and appends a history entry.",
        request=StockUpdateSerializer,
        responses=StockLevelSerializer,
    )
    def post(self, request):
        unit = get_staff_unit(request.user)
        serializer = StockUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        level = set_stock(unit=unit, user=request.user, **serializer.validated_data)
        return Response(StockLevelSerializer(level).data, status=status.HTTP_200_OK)
