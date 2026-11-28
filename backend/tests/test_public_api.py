from datetime import timedelta

import pytest
from django.utils import timezone

from core.privacy import mask_phone
from stock.models import StockLevel
from stock.services import set_stock
from stock.thresholds import stock_status
from tests.factories import EventFactory, KecamatanFactory, KelurahanFactory, SlotFactory, UnitFactory


@pytest.mark.parametrize(
    ("qty", "expected"), [(0, "critical"), (4, "critical"), (5, "low"), (10, "low"), (11, "safe")]
)
def test_stock_status(qty, expected):
    assert stock_status(qty, low_threshold=10, critical_threshold=4) == expected


def test_stock_status_rejects_bad_thresholds():
    with pytest.raises(ValueError):
        stock_status(1, low_threshold=4, critical_threshold=4)


@pytest.mark.parametrize(
    ("phone", "masked"),
    [
        ("081234567890", "0812******90"),
        ("+6281234567", "+628*****67"),
        ("", None),
        (None, None),
        ("12345", "*****"),
    ],
)
def test_mask_phone(phone, masked):
    assert mask_phone(phone) == masked


@pytest.mark.django_db
def test_stock_board(api):
    unit = UnitFactory()
    set_stock(unit=unit, blood_type="O-", component="PRC", quantity=2)
    set_stock(unit=unit, blood_type="A+", component="WB", quantity=30)
    body = api.get("/api/v1/stock/").json()
    assert len(body) == 1
    board = body[0]
    assert board["is_stale"] is False
    statuses = {(lvl["blood_type"], lvl["component"]): lvl["status"] for lvl in board["levels"]}
    assert statuses == {("O-", "PRC"): "critical", ("A+", "WB"): "safe"}

    only_wb = api.get("/api/v1/stock/", {"component": "WB"}).json()[0]["levels"]
    assert [lvl["component"] for lvl in only_wb] == ["WB"]


@pytest.mark.django_db
def test_stock_board_marks_stale_data(api):
    unit = UnitFactory()
    set_stock(unit=unit, blood_type="O+", component="WB", quantity=20)
    StockLevel.objects.update(updated_at=timezone.now() - timedelta(hours=25))
    assert api.get("/api/v1/stock/").json()[0]["is_stale"] is True


@pytest.mark.django_db
def test_stock_history(api):
    unit = UnitFactory()
    set_stock(unit=unit, blood_type="O+", component="WB", quantity=20, at=timezone.now() - timedelta(days=40))
    set_stock(unit=unit, blood_type="O+", component="WB", quantity=15)
    rows = api.get("/api/v1/stock/history/", {"unit": unit.pk, "blood_type": "O+"}).json()
    assert [r["quantity"] for r in rows] == [15]
    assert api.get("/api/v1/stock/history/").status_code == 400


@pytest.mark.django_db
def test_events_list_filters_and_capacity(api):
    unit = UnitFactory()
    kec = KecamatanFactory(parent=unit.region)
    kel = KelurahanFactory(parent=kec)
    upcoming = EventFactory(unit=unit, region=kel)
    SlotFactory(event=upcoming, capacity=5, booked_count=2)
    EventFactory(unit=unit, date=timezone.localdate() - timedelta(days=3))  # past
    EventFactory(unit=unit, status="draft")
    EventFactory()  # other city

    body = api.get("/api/v1/events/", {"city": unit.region_id}).json()
    assert [e["id"] for e in body["results"]] == [upcoming.pk]
    event = body["results"][0]
    assert event["remaining_slots"] == 3
    assert event["area"]["kecamatan"] == kec.name

    assert api.get("/api/v1/events/", {"kecamatan": kec.pk}).json()["count"] == 1
    assert api.get("/api/v1/events/", {"include_past": "true"}).json()["count"] == 3

    detail = api.get(f"/api/v1/events/{upcoming.pk}/").json()
    assert detail["slots"][0]["remaining"] == 3


@pytest.mark.django_db
def test_policy_endpoint(api):
    body = api.get("/api/v1/policy/").json()
    assert body["interval_days"] == 60
    assert body["is_demo_configurable"] is True


@pytest.mark.django_db
def test_regions_endpoint(api):
    kel = KelurahanFactory()
    cities = api.get("/api/v1/regions/", {"level": "city"}).json()
    assert kel.parent.parent_id in [c["id"] for c in cities]


@pytest.mark.django_db
def test_openapi_schema(api):
    res = api.get("/api/schema/")
    assert res.status_code == 200
    assert b"/api/v1/bookings/" in res.content
