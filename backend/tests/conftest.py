import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from tests.factories import DonorFactory, KecamatanFactory, KelurahanFactory, StaffFactory, UnitFactory


@pytest.fixture
def api():
    return APIClient()


def auth_client(user) -> APIClient:
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return client


@pytest.fixture
def unit(db):
    return UnitFactory()


@pytest.fixture
def kelurahan(unit):
    """A kelurahan inside the unit's city."""
    return KelurahanFactory(parent=KecamatanFactory(parent=unit.region))


@pytest.fixture
def donor(kelurahan):
    return DonorFactory(region=kelurahan)


@pytest.fixture
def donor_client(donor):
    return auth_client(donor.user)


@pytest.fixture
def staff(unit):
    return StaffFactory(unit=unit)


@pytest.fixture
def staff_client(staff):
    return auth_client(staff.user)
