from datetime import date, datetime, timedelta, timezone

import pytest
from valid8 import ValidationError

from domain import ReservationFilters, ReservationStatus, ReservationUser, validate_tariff
from reservation_api import parse_reservation

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)


def _data(**changes):
    data = {
        "id": 7,
        "vehicle": {"id": 3, "brand": "Fiat", "model": "Panda", "plate": "AB123CD",
                    "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}},
        "status": "RESERVED",
        "pickup_address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
        "dropoff_address": None,
        "starts_at": None,
        "ends_at": None,
        "expires_at": (NOW + timedelta(minutes=1)).isoformat(),
        "cents_per_minute": 25,
        "total_cents": None,
        "created_at": (NOW - timedelta(minutes=1)).isoformat(),
    }
    return {**data, **changes}


def test_filters_default_to_any():
    filters = ReservationFilters()

    assert filters.is_empty()
    assert filters.to_params() == {}


def test_filters_to_params():
    filters = ReservationFilters(user="  Mario Rossi ", vehicle="AB 123", status=ReservationStatus.ACTIVE,
                                 date_from=date(2026, 12, 1), date_to=date(2026, 12, 7))

    assert not filters.is_empty()
    assert filters.to_params() == {"user": "Mario Rossi", "vehicle": "AB 123", "status": "ACTIVE",
                                   "date_from": "2026-12-01", "date_to": "2026-12-07"}


def test_filters_blank_text_is_any():
    assert ReservationFilters(user="   ", vehicle="").to_params() == {}


def test_filters_same_day_is_valid():
    day = date(2026, 12, 7)
    assert ReservationFilters(date_from=day, date_to=day).to_params() == {"date_from": "2026-12-07",
                                                                          "date_to": "2026-12-07"}


@pytest.mark.parametrize("kwargs", [
    {"user": "x" * 101},
    {"vehicle": 5},
    {"status": "ACTIVE"},
    {"date_from": "2026-12-01"},
    {"date_to": datetime(2026, 12, 1)},
    {"date_from": date(2026, 12, 2), "date_to": date(2026, 12, 1)},
])
def test_filters_invalid(kwargs):
    with pytest.raises(ValidationError):
        ReservationFilters(**kwargs)


@pytest.mark.parametrize("cents", [1, 25, 99])
def test_tariff_valid(cents):
    assert validate_tariff(cents) == cents


@pytest.mark.parametrize("cents", [0, 100, -1, True, 2.5, "25"])
def test_tariff_invalid(cents):
    with pytest.raises(ValidationError):
        validate_tariff(cents)


def test_reservation_user():
    user = ReservationUser(id=1, email="mario.rossi@example.com", name="Mario", surname="Rossi")

    assert str(user) == "Mario Rossi <mario.rossi@example.com>"
    assert str(ReservationUser(id=1, email="a@b.it", name="", surname="")) == "a@b.it"


@pytest.mark.parametrize("kwargs", [{"id": 0}, {"id": True}, {"email": None}, {"name": 5}])
def test_reservation_user_invalid(kwargs):
    data = {"id": 1, "email": "a@b.it", "name": "Mario", "surname": "Rossi", **kwargs}
    with pytest.raises(ValidationError):
        ReservationUser(**data)


def test_is_open():
    reserved = parse_reservation(_data())
    expired = parse_reservation(_data(expires_at=(NOW - timedelta(seconds=1)).isoformat()))
    active = parse_reservation(_data(status="ACTIVE", expires_at=None, starts_at=NOW.isoformat()))
    done = parse_reservation(_data(status="COMPLETED", expires_at=None, starts_at=NOW.isoformat(),
                                   ends_at=(NOW + timedelta(minutes=5)).isoformat(), total_cents=125,
                                   dropoff_address={"street": "Via Po 2", "city": "Torino", "zip_code": "10121"}))

    assert reserved.is_open(NOW)
    assert not expired.is_open(NOW)
    assert active.is_open(NOW)
    assert not done.is_open(NOW)
