from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from core.exceptions import DomainError
from core.permissions import IsDonor, staff_unit_id
from units.models import DonationPolicy

from .serializers import (
    DonorProfileSerializer,
    EligibilitySerializer,
    LogoutSerializer,
    MeSerializer,
    RegisterSerializer,
)
from .services import delete_account


class AuthThrottleMixin:
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


@extend_schema(tags=["auth"], summary="Register a donor account")
class RegisterView(AuthThrottleMixin, generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes: list = []


@extend_schema(tags=["auth"], summary="Log in (obtain JWT pair)")
class LoginView(AuthThrottleMixin, TokenObtainPairView):
    pass


@extend_schema(tags=["auth"], summary="Refresh the access token")
class RefreshView(AuthThrottleMixin, TokenRefreshView):
    pass


class LogoutView(AuthThrottleMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["auth"],
        summary="Log out (blacklist the refresh token)",
        request=LogoutSerializer,
        responses={204: None},
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data["refresh"]).blacklist()
        except TokenError as exc:
            raise DomainError("invalid_token", "Token tidak valid atau sudah kedaluwarsa.") from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


def _role(user) -> str:
    if user.is_superuser:
        return "admin"
    if staff_unit_id(user):
        return "staff"
    if hasattr(user, "donor_profile"):
        return "donor"
    return "user"


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(tags=["me"], summary="Current user and role", responses=MeSerializer)
    def get(self, request):
        user = request.user
        profile = getattr(user, "donor_profile", None)
        data = {
            "id": user.pk,
            "email": user.email,
            "role": _role(user),
            "donor_profile": DonorProfileSerializer(profile).data if profile else None,
        }
        return Response(data)

    @extend_schema(
        tags=["me"],
        summary="Delete my account",
        description="Deletes personal data. Donation records are kept as anonymized statistics.",
        responses={204: None},
    )
    def delete(self, request):
        delete_account(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["me"])
class MyProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = DonorProfileSerializer
    permission_classes = [IsDonor]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user.donor_profile

    def perform_update(self, serializer):
        from donations.services import refresh_next_eligible_date

        profile = serializer.save()
        refresh_next_eligible_date(profile)


class MyEligibilityView(APIView):
    permission_classes = [IsDonor]

    @extend_schema(tags=["me"], summary="Can I donate today?", responses=EligibilitySerializer)
    def get(self, request):
        from donations.services import eligibility_for

        today = timezone.localdate()
        policy = DonationPolicy.get_solo().to_policy()
        result = eligibility_for(request.user.donor_profile, on=today, policy=policy)
        data = {
            "eligible": result.eligible,
            "next_eligible_date": result.next_eligible_date,
            "days_until_eligible": result.days_until_eligible(today),
            "reasons": list(result.reasons),
            "checked_on": today,
            "policy": {
                "min_age": policy.min_age,
                "max_age": policy.max_age,
                "min_weight_kg": policy.min_weight_kg,
                "interval_days": policy.interval_days,
                "max_donations_per_12_months": policy.max_donations_per_12_months,
            },
        }
        return Response(EligibilitySerializer(data).data)
