import pytest
from django.core.management import CommandError, call_command

from accounts.models import DonorProfile
from events.models import EventSlot
from stock.models import StockLevel
from units.models import BloodUnit


@pytest.mark.django_db
def test_seed_demo_creates_consistent_data():
    call_command("seed_demo", donors=40, seed=1)
    assert BloodUnit.objects.count() == 3
    assert all(u.name.startswith("UDD Demo") for u in BloodUnit.objects.all())
    assert DonorProfile.objects.count() == 40
    assert StockLevel.objects.count() == 3 * 8 * 4
    # Phone numbers are from the obviously fake 0899-0 range.
    assert all(
        p.startswith("08990") for p in DonorProfile.objects.exclude(phone="").values_list("phone", flat=True)
    )
    for slot in EventSlot.objects.all():
        assert 0 <= slot.booked_count <= slot.capacity
        assert slot.booked_count == slot.bookings.exclude(status="cancelled").count()

    with pytest.raises(CommandError):
        call_command("seed_demo", donors=10)
    call_command("seed_demo", donors=10, if_empty=True)  # no-op, no error
    assert DonorProfile.objects.count() == 40
    call_command("seed_demo", donors=10, reset=True)
    assert DonorProfile.objects.count() == 10
