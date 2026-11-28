import logging

from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from core.exceptions import DomainError

from .cron_auth import CronAuthError, authenticate_cron, cron_enabled
from .scheduled import SCHEDULES, run_schedule

logger = logging.getLogger(__name__)


class RunJobsSerializer(serializers.Serializer):
    schedule = serializers.ChoiceField(choices=sorted(SCHEDULES))


@extend_schema(exclude=True)
class RunJobsView(APIView):
    """Run a group of scheduled jobs. Called by an external cron (GitHub Actions).

    See ``core.cron_auth`` for the two accepted credentials (GitHub OIDC token
    or shared secret). When neither is configured the endpoint returns 404.
    """

    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        if not cron_enabled():
            raise DomainError("not_found", "Tidak ditemukan.", status_code=status.HTTP_404_NOT_FOUND)
        try:
            method = authenticate_cron(request.headers)
        except CronAuthError as exc:
            logger.warning("Rejected run-jobs call: %s", exc)
            raise DomainError(
                "forbidden", "Kredensial tidak valid.", status_code=status.HTTP_403_FORBIDDEN
            ) from exc

        serializer = RunJobsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = serializer.validated_data["schedule"]
        try:
            results = run_schedule(name)
        except Exception as exc:
            # Only reachable with valid cron credentials, so the error name is safe to return.
            logger.exception("Scheduled jobs %s failed", name)
            raise DomainError(
                "job_failed",
                f"{type(exc).__name__}: {exc}",
                details={"schedule": name},
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc
        logger.info("Ran %s jobs via %s: %s", name, method, results)
        return Response({"schedule": name, "results": results})
