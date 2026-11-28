from datetime import date, time, timedelta

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from accounts.models import DonorProfile, StaffProfile, User
from donations.models import Donation
from events.models import Booking, DonationEvent, EventSlot
from regions.models import Region
from requests_app.models import UrgentRequest
from units.models import BloodUnit


class CityFactory(DjangoModelFactory):
    class Meta:
        model = Region

    name = factory.Sequence(lambda n: f"Kota Demo {n}")
    level = Region.Level.CITY
    parent = None


class KecamatanFactory(DjangoModelFactory):
    class Meta:
        model = Region

    name = factory.Sequence(lambda n: f"Kecamatan {n}")
    level = Region.Level.KECAMATAN
    parent = factory.SubFactory(CityFactory)


class KelurahanFactory(DjangoModelFactory):
    class Meta:
        model = Region

    name = factory.Sequence(lambda n: f"Kelurahan {n}")
    level = Region.Level.KELURAHAN
    parent = factory.SubFactory(KecamatanFactory)


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"user{n}@setetes.test")
    password = factory.PostGenerationMethodCall("set_password", "Rahasia-demo-123")

    @factory.post_generation
    def _save(obj, create, extracted, **kwargs):
        if create:
            obj.save()


class DonorFactory(DjangoModelFactory):
    class Meta:
        model = DonorProfile

    user = factory.SubFactory(UserFactory)
    full_name = factory.Faker("name", locale="id_ID")
    birth_date = factory.LazyFunction(lambda: timezone.localdate() - timedelta(days=30 * 365))
    sex = DonorProfile.Sex.MALE
    blood_type = "O+"
    weight_kg = 65
    region = factory.SubFactory(KelurahanFactory)
    phone = "081234567890"
    consent_notifications = True


class UnitFactory(DjangoModelFactory):
    class Meta:
        model = BloodUnit

    name = factory.Sequence(lambda n: f"UDD Demo {n}")
    address = "Jl. Contoh No. 1"
    region = factory.SubFactory(CityFactory)


class StaffFactory(DjangoModelFactory):
    class Meta:
        model = StaffProfile

    user = factory.SubFactory(UserFactory, is_staff=True)
    unit = factory.SubFactory(UnitFactory)


class EventFactory(DjangoModelFactory):
    class Meta:
        model = DonationEvent

    unit = factory.SubFactory(UnitFactory)
    title = factory.Sequence(lambda n: f"Donor Darah Bersama {n}")
    location_name = "Balai Warga"
    address = "Jl. Contoh No. 2"
    region = factory.LazyAttribute(lambda o: o.unit.region)
    date = factory.LazyFunction(lambda: timezone.localdate() + timedelta(days=7))
    start_time = time(8, 0)
    end_time = time(12, 0)
    status = DonationEvent.Status.PUBLISHED


class SlotFactory(DjangoModelFactory):
    class Meta:
        model = EventSlot

    event = factory.SubFactory(EventFactory)
    start_time = time(9, 0)
    capacity = 5


class BookingFactory(DjangoModelFactory):
    class Meta:
        model = Booking

    donor = factory.SubFactory(DonorFactory)
    slot = factory.SubFactory(SlotFactory)
    event = factory.LazyAttribute(lambda o: o.slot.event)


class DonationFactory(DjangoModelFactory):
    class Meta:
        model = Donation

    donor = factory.SubFactory(DonorFactory)
    unit = factory.SubFactory(UnitFactory)
    date = factory.LazyFunction(lambda: timezone.localdate() - timedelta(days=100))
    component = "WB"
    volume_ml = 350
    outcome = Donation.Outcome.COMPLETED
    blood_type = factory.LazyAttribute(lambda o: o.donor.blood_type if o.donor else "")


class UrgentRequestFactory(DjangoModelFactory):
    class Meta:
        model = UrgentRequest

    unit = factory.SubFactory(UnitFactory)
    blood_type = "O+"
    component = "PRC"
    bags_needed = 3
    deadline = factory.LazyFunction(lambda: timezone.now() + timedelta(days=2))


def years_ago(n: int, today: date | None = None) -> date:
    today = today or timezone.localdate()
    try:
        return today.replace(year=today.year - n)
    except ValueError:
        return today.replace(year=today.year - n, day=28)
