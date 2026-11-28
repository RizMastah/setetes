import hmac
import logging

from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from core.exceptions import DomainError

from .scheduled import SCHEDULES, run_schedule

logger = logging.getLogger(__name__)


class RunJobsSerializer(serializers.Serializer):
    schedule = serializers.ChoiceField(choices=sorted(SCHEDULES))


@extend_schema(exclude=True)
class RunJobsView(APIView):
    """Run a group of scheduled jobs. Called by an external cron (GitHub Actions).

    Authenticated with the ``X-Cron-Secret`` header, compared in constant time
    against ``CRON_SECRET``. When ``CRON_SECRET`` is not set the endpoint does
    not exist (404).
    """

    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        expected = settings.CRON_SECRET
        if not expected:
            raise DomainError("not_found", "Tidak ditemukan.", status_code=status.HTTP_404_NOT_FOUND)
        given = request.headers.get("X-Cron-Secret", "")
        if not hmac.compare_digest(given.encode(), expected.encode()):
            raise DomainError("forbidden", "Secret tidak valid.", status_code=status.HTTP_403_FORBIDDEN)

        serializer = RunJobsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = serializer.validated_data["schedule"]
        results = run_schedule(name)
        logger.info("Ran %s jobs: %s", name, results)
        return Response({"schedule": name, "results": results})
