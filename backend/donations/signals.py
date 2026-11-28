from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Donation
from .services import refresh_next_eligible_date


@receiver(post_save, sender=Donation)
@receiver(post_delete, sender=Donation)
def update_donor_eligibility(sender, instance: Donation, **kwargs) -> None:
    """Recording (or removing) a donation updates the donor's eligibility."""
    if instance.donor_id:
        refresh_next_eligible_date(instance.donor)
