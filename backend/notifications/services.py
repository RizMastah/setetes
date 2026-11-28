import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Notification

logger = logging.getLogger(__name__)

# Main call to action per email (path on the frontend, button label).
ACTIONS = {
    Notification.Type.BOOKING_CONFIRMED: ("/dasbor", "Lihat booking"),
    Notification.Type.BOOKING_REMINDER: ("/dasbor", "Lihat booking"),
    Notification.Type.ELIGIBLE_AGAIN: ("/acara", "Cari acara donor"),
    Notification.Type.URGENT_REQUEST: ("/dasbor#permintaan", "Saya bisa datang"),
}

SUBJECTS = {
    Notification.Type.BOOKING_CONFIRMED: "Booking donor darah kamu sudah tercatat",
    Notification.Type.BOOKING_REMINDER: "Pengingat: jadwal donor darah kamu besok",
    Notification.Type.ELIGIBLE_AGAIN: "Kamu sudah bisa donor darah lagi",
    Notification.Type.URGENT_REQUEST: "Dibutuhkan segera: darah {blood_type}",
}


def notify(user, type_: str, payload: dict, *, email: bool = True) -> Notification:
    """Store an in-app notification and send the matching email."""
    notification = Notification.objects.create(user=user, type=type_, payload=payload)
    if email:
        context = {**payload, "frontend_url": settings.FRONTEND_URL}
        subject = SUBJECTS[type_].format(**payload)
        body = render_to_string(f"notifications/email/{type_}.txt", context)
        path, label = ACTIONS[type_]
        html = render_to_string(
            "notifications/email/layout.html",
            {
                "subject": subject,
                # The HTML layout has its own footer, so drop the text signature block.
                "body": body.split("\n--\n")[0].strip(),
                "action_url": f"{settings.FRONTEND_URL}{path}",
                "action_label": label,
            },
        )
        message = EmailMultiAlternatives(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email])
        message.attach_alternative(html, "text/html")
        try:
            message.send()
        except Exception:  # SMTP down or misconfigured: keep the in-app notification
            logger.exception("Failed to send %s email to user %s", type_, user.pk)
            return notification
        notification.sent_at = timezone.now()
        notification.save(update_fields=["sent_at"])
    return notification
