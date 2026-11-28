from celery import shared_task
from django.db import transaction
from django.utils import timezone
from django.utils.formats import date_format

from notifications.models import Notification
from notifications.services import notify

from .matching import find_matches
from .models import UrgentRequest


@shared_task
def notify_urgent_request(request_id: int) -> int:
    """Find matching donors for an open request and notify them."""
    request = UrgentRequest.objects.select_related("unit__region").get(pk=request_id)
    if request.status != UrgentRequest.Status.OPEN:
        return 0
    result = find_matches(request)
    deadline_local = timezone.localtime(request.deadline)
    payload = {
        "request_id": request.pk,
        "blood_type": request.blood_type,
        "component": request.component,
        "bags_needed": request.bags_needed,
        "unit": request.unit.name,
        "unit_address": request.unit.address,
        "deadline": request.deadline.isoformat(),
        "deadline_display": date_format(deadline_local, "l, j F Y H:i"),
    }
    for donor in result.donors:
        notify(donor.user, Notification.Type.URGENT_REQUEST, payload)
    UrgentRequest.objects.filter(pk=request.pk).update(
        matched_count=len(result.donors), widened=result.widened
    )
    return len(result.donors)


@shared_task
def expire_urgent_requests(now=None) -> int:
    now = now or timezone.now()
    with transaction.atomic():
        return UrgentRequest.objects.filter(status=UrgentRequest.Status.OPEN, deadline__lt=now).update(
            status=UrgentRequest.Status.EXPIRED
        )
