"""Seed the database with generated demo data.

Everything here is fictional: names come from Faker (id_ID), phone numbers use
an obviously fake ``0899-000x-xxxx`` range, and unit names start with
"UDD Demo". Region names are real Indonesian place names (geography only).
"""

import random
from datetime import datetime, time, timedelta

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from faker import Faker

from accounts.models import DonorProfile, StaffProfile, User
from donations.models import Donation
from donations.services import refresh_next_eligible_date
from events.models import Booking, DonationEvent, EventSlot
from regions.models import Region
from requests_app.models import RequestResponse, UrgentRequest
from stock.models import StockLevel, StockLevelHistory
from units.models import BloodUnit, DonationPolicy

DEMO_PASSWORD = "setetes-demo-2026"

GEOGRAPHY = {
    "Kota Tangerang Selatan": {
        "Serpong": ["Lengkong Gudang", "Rawa Mekar Jaya", "Cilenggang", "Buaran"],
        "Serpong Utara": ["Pondok Jagung", "Paku Jaya", "Pakualam"],
        "Ciputat": ["Cipayung", "Serua", "Jombang", "Sawah Baru"],
        "Ciputat Timur": ["Pisangan", "Cireundeu", "Rempoa"],
        "Pamulang": ["Pamulang Barat", "Benda Baru", "Pondok Benda", "Bambu Apus"],
        "Pondok Aren": ["Jurang Mangu Barat", "Pondok Kacang Timur", "Pondok Betung"],
        "Setu": ["Babakan", "Bakti Jaya", "Kademangan"],
    },
    "Kota Tangerang": {
        "Ciledug": ["Sudimara Barat", "Paninggilan"],
        "Karawaci": ["Bojong Jaya", "Nusa Jaya"],
        "Cipondoh": ["Poris Plawad", "Kenanga"],
    },
    "Kota Jakarta Selatan": {
        "Cilandak": ["Lebak Bulus", "Pondok Labu"],
        "Pesanggrahan": ["Bintaro", "Ulujami"],
    },
}
NEIGHBORS = [("Kota Tangerang Selatan", "Kota Tangerang"), ("Kota Tangerang Selatan", "Kota Jakarta Selatan")]

UNITS = [
    ("UDD Demo Tangerang Selatan", "Kota Tangerang Selatan", "Jl. Contoh Raya No. 10, Serpong"),
    ("UDD Demo Kota Tangerang", "Kota Tangerang", "Jl. Contoh Merdeka No. 22, Karawaci"),
    ("UDD Demo Jakarta Selatan", "Kota Jakarta Selatan", "Jl. Contoh Fatmawati No. 5, Cilandak"),
]

# Roughly Indonesian ABO distribution; Rh− raised a little so the demo shows it.
BLOOD_WEIGHTS = {
    "O+": 36,
    "B+": 28,
    "A+": 21,
    "AB+": 6,
    "O-": 1.5,
    "B-": 1,
    "A-": 1,
    "AB-": 0.5,
    "unknown": 5,
}
COMPONENTS = ["WB", "PRC", "TC", "FFP"]
BLOOD_TYPES = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
STAFF_APPS = ["events", "donations", "stock", "requests_app"]


class Command(BaseCommand):
    help = "Create demo regions, units, ~200 donors, events, stock and history."

    def add_arguments(self, parser):
        parser.add_argument("--donors", type=int, default=200)
        parser.add_argument("--seed", type=int, default=2026)
        parser.add_argument("--reset", action="store_true", help="Delete existing data first.")
        parser.add_argument(
            "--if-empty",
            action="store_true",
            help="Do nothing (and exit successfully) when data already exists. Safe to run on every deploy.",
        )

    def handle(self, *args, **opts):
        if BloodUnit.objects.exists() and opts["if_empty"] and not opts["reset"]:
            self.stdout.write("Demo data already present; skipping.")
            return
        if BloodUnit.objects.exists() and not opts["reset"]:
            raise CommandError("Data already exists. Run with --reset to wipe and reseed.")
        self.rng = random.Random(opts["seed"])
        self.fake = Faker("id_ID")
        self.fake.seed_instance(opts["seed"])
        self.today = timezone.localdate()
        self.phone_seq = 0
        # Hash the shared demo password once: PBKDF2 per user takes minutes on a small instance.
        self.password_hash = make_password(DEMO_PASSWORD)

        with transaction.atomic():
            if opts["reset"]:
                self._reset()
            DonationPolicy.get_solo()
            cities, kelurahans = self._regions()
            units = self._units(cities)
            self._accounts(units, kelurahans)
            donors = self._donors(opts["donors"], kelurahans)
            self._history(donors, units)
            self._events(units, cities, donors)
            self._stock(units)
            self._urgent_requests(units, donors)
            for donor in DonorProfile.objects.all():
                refresh_next_eligible_date(donor)

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write(f"  Admin : admin@setetes.test / {DEMO_PASSWORD}")
        self.stdout.write(f"  Staf  : staf@setetes.test / {DEMO_PASSWORD}  (UDD Demo Tangerang Selatan)")
        self.stdout.write(f"  Donor : donor@setetes.test / {DEMO_PASSWORD}  (sudah bisa donor)")
        self.stdout.write(f"  Donor : donor.tunggu@setetes.test / {DEMO_PASSWORD}  (belum bisa donor)")

    # --- helpers -----------------------------------------------------------

    def _reset(self):
        for model in (
            RequestResponse,
            UrgentRequest,
            StockLevelHistory,
            StockLevel,
            Donation,
            Booking,
            EventSlot,
            DonationEvent,
            StaffProfile,
            DonorProfile,
        ):
            model.objects.all().delete()
        User.objects.all().delete()
        BloodUnit.objects.all().delete()
        Region.objects.all().delete()

    def _user(self, email: str, **extra) -> User:
        return User.objects.create(email=email, password=self.password_hash, **extra)

    def _phone(self) -> str:
        self.phone_seq += 1
        return f"08990{self.phone_seq:07d}"

    def _regions(self):
        cities, kelurahans = {}, {}
        for city_name, kecamatans in GEOGRAPHY.items():
            city = Region.objects.create(name=city_name, level=Region.Level.CITY)
            cities[city_name] = city
            kelurahans[city_name] = []
            for kec_name, kel_names in kecamatans.items():
                kec = Region.objects.create(name=kec_name, level=Region.Level.KECAMATAN, parent=city)
                for kel_name in kel_names:
                    kelurahans[city_name].append(
                        Region.objects.create(name=kel_name, level=Region.Level.KELURAHAN, parent=kec)
                    )
        for a, b in NEIGHBORS:
            cities[a].neighbors.add(cities[b])
        return cities, kelurahans

    def _units(self, cities):
        units = {}
        for name, city, address in UNITS:
            units[city] = BloodUnit.objects.create(
                name=name,
                address=address,
                region=cities[city],
                phone="021-0000-0000",
                email=f"{name.lower().replace(' ', '.')}@setetes.test",
                opening_hours="Senin–Sabtu 08.00–20.00 · Minggu 08.00–14.00",
            )
        return units

    def _accounts(self, units, kelurahans):
        self._user("admin@setetes.test", is_staff=True, is_superuser=True)

        group, _ = Group.objects.get_or_create(name="Staf UDD")
        perms = Permission.objects.filter(content_type__app_label__in=STAFF_APPS)
        perms = perms | Permission.objects.filter(
            content_type__app_label="accounts", codename__in=["view_donorprofile", "change_donorprofile"]
        )
        perms = perms | Permission.objects.filter(
            content_type__app_label="units",
            codename__in=["view_bloodunit", "change_bloodunit", "view_donationpolicy"],
        )
        group.permissions.set(perms)

        for city, unit in units.items():
            slug = "staf" if city == "Kota Tangerang Selatan" else f"staf.{unit.pk}"
            user = self._user(f"{slug}@setetes.test", is_staff=True)
            user.groups.add(group)
            StaffProfile.objects.create(user=user, unit=unit)

        home = kelurahans["Kota Tangerang Selatan"]
        self.demo_donor = self._make_donor(
            "donor@setetes.test", home[0], blood_type="O+", consent=True, full_name="Rina Demo"
        )
        self.waiting_donor = self._make_donor(
            "donor.tunggu@setetes.test", home[5], blood_type="B+", consent=True, full_name="Andi Demo"
        )

    def _make_donor(self, email, region, *, blood_type=None, consent=None, full_name=None):
        rng = self.rng
        user = self._user(email)
        sex = rng.choice(["M", "F"])
        name = full_name or (self.fake.name_male() if sex == "M" else self.fake.name_female())
        age_days = rng.randint(18 * 365, 58 * 365)
        weight = rng.randint(44, 95) if rng.random() > 0.03 else rng.randint(38, 44)
        return DonorProfile.objects.create(
            user=user,
            full_name=name,
            birth_date=self.today - timedelta(days=age_days),
            sex=sex,
            blood_type=blood_type
            or rng.choices(list(BLOOD_WEIGHTS), weights=list(BLOOD_WEIGHTS.values()))[0],
            weight_kg=weight,
            region=region,
            phone=self._phone() if rng.random() > 0.2 else "",
            consent_notifications=consent if consent is not None else rng.random() < 0.7,
        )

    def _donors(self, count, kelurahans):
        weights = {"Kota Tangerang Selatan": 0.6, "Kota Tangerang": 0.25, "Kota Jakarta Selatan": 0.15}
        donors = [self.demo_donor, self.waiting_donor]
        for i in range(count - 2):
            city = self.rng.choices(list(weights), weights=list(weights.values()))[0]
            region = self.rng.choice(kelurahans[city])
            donors.append(self._make_donor(f"donor{i + 1:03d}@setetes.test", region))
        return donors

    def _unit_for(self, donor, units):
        return units.get(donor.region.city.name, units["Kota Tangerang Selatan"])

    def _history(self, donors, units):
        rng = self.rng
        rows = []
        for donor in donors:
            if donor in (self.demo_donor, self.waiting_donor):
                continue
            n = rng.choices([0, 1, 2, 3, 4, 5, 6], weights=[25, 20, 18, 14, 10, 8, 5])[0]
            day = self.today - timedelta(days=rng.randint(5, 120))
            unit = self._unit_for(donor, units)
            for _ in range(n):
                if rng.random() < 0.08:
                    rows.append(
                        Donation(
                            donor=donor,
                            unit=unit,
                            date=day,
                            component="WB",
                            outcome=Donation.Outcome.DEFERRED,
                            deferral_until=day + timedelta(days=rng.choice([7, 14, 28])),
                            deferral_reason=rng.choice(
                                ["low_hb", "blood_pressure", "recent_illness", "other"]
                            ),
                            blood_type=donor.blood_type,
                        )
                    )
                else:
                    rows.append(
                        Donation(
                            donor=donor,
                            unit=unit,
                            date=day,
                            component="WB",
                            volume_ml=rng.choice([250, 350, 350, 450]),
                            blood_type=donor.blood_type,
                        )
                    )
                day -= timedelta(days=rng.randint(70, 150))
        home = units["Kota Tangerang Selatan"]
        for days_ago in (75, 170, 290):
            rows.append(
                Donation(
                    donor=self.demo_donor,
                    unit=home,
                    date=self.today - timedelta(days=days_ago),
                    volume_ml=350,
                    blood_type="O+",
                )
            )
        for days_ago in (18, 130):
            rows.append(
                Donation(
                    donor=self.waiting_donor,
                    unit=home,
                    date=self.today - timedelta(days=days_ago),
                    volume_ml=350,
                    blood_type="B+",
                )
            )
        Donation.objects.bulk_create(rows)

    def _events(self, units, cities, donors):
        rng = self.rng
        venues = [
            ("Donor Darah Warga RW 04", "Balai Warga RW 04"),
            ("Aksi Donor Kampus", "Aula Kampus Demo"),
            ("Donor Darah Masjid Al-Ikhlas", "Serambi Masjid Al-Ikhlas"),
            ("Donor Darah Kantor Kecamatan", "Pendopo Kecamatan"),
            ("Donor Darah Komunitas Lari", "Taman Kota Demo"),
            ("Donor Darah Gereja", "Aula Gereja Demo"),
            ("Donor Darah Pusat Belanja", "Atrium Mal Demo"),
            ("Donor Darah Karang Taruna", "Gedung Serbaguna"),
        ]
        schedule = [-40, -21, -7, 2, 5, 9, 12, 16, 20, 26, 33, 41]
        for i, offset in enumerate(schedule):
            city_name = [
                "Kota Tangerang Selatan",
                "Kota Tangerang Selatan",
                "Kota Tangerang",
                "Kota Jakarta Selatan",
            ][i % 4]
            unit = units[city_name]
            kec = rng.choice(list(cities[city_name].children.all()))
            kel = rng.choice(list(kec.children.all()))
            title, place = venues[i % len(venues)]
            date = self.today + timedelta(days=offset)
            status = DonationEvent.Status.COMPLETED if offset < 0 else DonationEvent.Status.PUBLISHED
            event = DonationEvent.objects.create(
                unit=unit,
                title=f"{title} {kel.name}",
                location_name=place,
                address=f"Jl. Contoh {kel.name} No. {rng.randint(1, 99)}",
                region=kel,
                date=date,
                start_time=time(8, 0),
                end_time=time(12, 0),
                status=status,
                map_url="https://www.openstreetmap.org/search?query=" + kel.name.replace(" ", "+"),
            )
            for hour in (8, 9, 10, 11):
                EventSlot.objects.create(
                    event=event, start_time=time(hour, 0), capacity=rng.choice([8, 10, 12])
                )
            self._book(event, donors, past=offset < 0)

        # One draft event that the public cannot see yet.
        DonationEvent.objects.create(
            unit=units["Kota Tangerang Selatan"],
            title="Donor Darah Akhir Tahun (draft)",
            location_name="Lapangan Demo",
            address="Jl. Contoh Lapangan No. 1",
            region=cities["Kota Tangerang Selatan"],
            date=self.today + timedelta(days=50),
            start_time=time(7, 30),
            end_time=time(11, 30),
        )

    def _book(self, event, donors, *, past):
        rng = self.rng
        city = event.unit.region
        local = [
            d
            for d in donors
            if d.region.city.pk == city.pk and d not in (self.demo_donor, self.waiting_donor)
        ]
        rng.shuffle(local)
        pool = iter(local)
        slots = list(event.slots.all())
        for idx, slot in enumerate(slots):
            # Make the first slot of the nearest upcoming event full.
            fill = (
                slot.capacity
                if (not past and idx == 0 and event.date <= self.today + timedelta(days=5))
                else (rng.randint(0, slot.capacity - 2))
            )
            booked = 0
            for _ in range(fill):
                donor = next(pool, None)
                if donor is None:
                    break
                if past:
                    status = rng.choices(
                        [Booking.Status.DONATED, Booking.Status.NO_SHOW, Booking.Status.CANCELLED],
                        weights=[80, 12, 8],
                    )[0]
                else:
                    status = Booking.Status.BOOKED
                Booking.objects.create(donor=donor, slot=slot, event=event, status=status)
                if status != Booking.Status.CANCELLED:
                    booked += 1
            EventSlot.objects.filter(pk=slot.pk).update(booked_count=booked)

    def _stock(self, units):
        rng = self.rng
        now = timezone.now()
        critical_combo = {("O-", "PRC"), ("AB-", "TC"), ("B-", "PRC")}
        low_combo = {("A-", "WB"), ("O+", "TC"), ("AB+", "FFP")}
        histories = []
        for city, unit in units.items():
            updated = (
                now - timedelta(hours=30) if city == "Kota Jakarta Selatan" else now - timedelta(hours=2)
            )
            for bt in BLOOD_TYPES:
                for comp in COMPONENTS:
                    if (bt, comp) in critical_combo:
                        target = rng.randint(0, 3)
                    elif (bt, comp) in low_combo:
                        target = rng.randint(6, 10)
                    else:
                        base = 60 if bt in ("O+", "B+", "A+") else 25
                        target = rng.randint(base // 2, base)
                    qty = target + rng.randint(5, 15)
                    for days_ago in range(30, 0, -1):
                        qty = max(0, qty + rng.randint(-3, 3))
                        histories.append(
                            StockLevelHistory(
                                unit=unit,
                                blood_type=bt,
                                component=comp,
                                quantity=qty,
                                recorded_at=updated - timedelta(days=days_ago),
                            )
                        )
                    histories.append(
                        StockLevelHistory(
                            unit=unit, blood_type=bt, component=comp, quantity=target, recorded_at=updated
                        )
                    )
                    StockLevel.objects.create(unit=unit, blood_type=bt, component=comp, quantity=target)
            StockLevel.objects.filter(unit=unit).update(updated_at=updated)
        StockLevelHistory.objects.bulk_create(histories, batch_size=2000)

    def _urgent_requests(self, units, donors):
        home = units["Kota Tangerang Selatan"]
        now = timezone.now()
        open_request = UrgentRequest.objects.create(
            unit=home,
            blood_type="O+",
            component="PRC",
            bags_needed=3,
            deadline=timezone.make_aware(datetime.combine(self.today + timedelta(days=3), time(17, 0))),
        )
        UrgentRequest.objects.create(
            unit=home,
            blood_type="AB-",
            component="TC",
            bags_needed=2,
            deadline=now - timedelta(days=5),
            status=UrgentRequest.Status.FULFILLED,
        )
        responders = [
            d for d in donors if d.blood_type in ("O+", "O-") and d.region.city.pk == home.region_id
        ]
        for donor in responders[:4]:
            RequestResponse.objects.create(request=open_request, donor=donor, status="coming")
