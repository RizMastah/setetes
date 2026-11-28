from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import DonorProfile, User
from donations.models import Donation
from events.models import EventSlot
from events.services import book_slot
from tests.factories import DonationFactory, KelurahanFactory, SlotFactory

pytestmark = pytest.mark.django_db


def register_payload(region_id, **overrides):
    data = {
        "email": "Budi.Demo@setetes.test",
        "password": "Rahasia-demo-123",
        "full_name": "Budi Demo",
        "birth_date": "1995-05-17",
        "sex": "M",
        "blood_type": "unknown",
        "weight_kg": "62.5",
        "region": region_id,
        "phone": "081298765432",
        "consent_notifications": False,
    }
    data.update(overrides)
    return data


def test_register_login_me_logout(api):
    kel = KelurahanFactory()
    res = api.post("/api/v1/auth/register/", register_payload(kel.pk), format="json")
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["email"] == "budi.demo@setetes.test"
    assert "phone" not in body
    assert body["phone_masked"] == "0812******32"
    assert body["next_eligible_date"] == timezone.localdate().isoformat()

    res = api.post(
        "/api/v1/auth/token/",
        {"email": "budi.demo@setetes.test", "password": "Rahasia-demo-123"},
        format="json",
    )
    assert res.status_code == 200
    tokens = res.json()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    me = api.get("/api/v1/me/").json()
    assert me["role"] == "donor"
    assert me["donor_profile"]["full_name"] == "Budi Demo"

    assert api.post("/api/v1/auth/logout/", {"refresh": tokens["refresh"]}, format="json").status_code == 204
    res = api.post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
    assert res.status_code == 401


def test_register_validation_errors(api):
    kel = KelurahanFactory()
    res = api.post(
        "/api/v1/auth/register/",
        register_payload(kel.pk, password="123", birth_date="2999-01-01", region=kel.parent_id),
        format="json",
    )
    assert res.status_code == 400
    err = res.json()["error"]
    assert err["code"] == "validation_error"
    assert {"password", "birth_date", "region"} <= set(err["details"])


def test_duplicate_email(api, donor):
    res = api.post(
        "/api/v1/auth/register/", register_payload(donor.region_id, email=donor.user.email), format="json"
    )
    assert res.status_code == 400
    assert "email" in res.json()["error"]["details"]


def test_eligibility_endpoint(donor_client, donor):
    DonationFactory(donor=donor, date=timezone.localdate() - timedelta(days=15))
    body = donor_client.get("/api/v1/me/eligibility/").json()
    assert body["eligible"] is False
    assert body["reasons"] == ["interval_not_met"]
    assert body["days_until_eligible"] == 45
    assert body["policy"]["interval_days"] == 60


def test_recording_donation_updates_cached_eligibility(donor):
    DonationFactory(donor=donor, date=timezone.localdate())
    donor.refresh_from_db()
    assert donor.next_eligible_date == timezone.localdate() + timedelta(days=60)


def test_profile_patch_keeps_phone_masked(donor_client):
    res = donor_client.patch(
        "/api/v1/me/profile/", {"phone": "0857111122223", "weight_kg": "70"}, format="json"
    )
    assert res.status_code == 200
    assert res.json()["phone_masked"] == "0857*******23"


def test_delete_account_keeps_anonymized_donations(donor_client, donor):
    slot = SlotFactory(capacity=2)
    book_slot(donor, slot.pk)
    DonationFactory(donor=donor)
    user_id = donor.user_id

    assert donor_client.delete("/api/v1/me/").status_code == 204
    assert not User.objects.filter(pk=user_id).exists()
    assert not DonorProfile.objects.filter(pk=donor.pk).exists()
    donation = Donation.objects.get()
    assert donation.donor is None
    assert donation.blood_type == "O+"
    assert EventSlot.objects.get(pk=slot.pk).booked_count == 0


def test_anonymous_cannot_access_me(api):
    res = api.get("/api/v1/me/")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "not_authenticated"


def test_my_donations_lists_only_mine(donor_client, donor):
    DonationFactory(donor=donor)
    DonationFactory()
    assert donor_client.get("/api/v1/me/donations/").json()["count"] == 1
