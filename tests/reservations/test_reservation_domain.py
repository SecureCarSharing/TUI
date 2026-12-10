from datetime import datetime, timedelta, timezone

import pytest
from valid8 import ValidationError

from domain import (Address, Brand, CarPlate, ModelName, Money, Reservation, ReservationStatus, ReservationUser,
                    Vehicle)

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
ADDRESS = Address("Via Roma 1", "Milano", "20100")
VEHICLE = Vehicle(Brand("Fiat"), ModelName("Panda"), CarPlate("AB123CD"), ADDRESS)


def make(**changes):
    data = {
        "id": 7,
        "vehicle_id": 3,
        "vehicle": VEHICLE,
        "status": ReservationStatus.RESERVED,
        "tariff": Money(25),
        "created_at": NOW - timedelta(seconds=30),
        "pickup_address": ADDRESS,
        "expires_at": NOW + timedelta(seconds=90),
    }
    return Reservation(**{**data, **changes})


@pytest.mark.parametrize("cents, text", [(0, "€0.00"), (5, "€0.05"), (25, "€0.25"), (125, "€1.25"),
                                         (1_000_000, "€10000.00")])
def test_money_str(cents, text):
    assert str(Money(cents)) == text


@pytest.mark.parametrize("cents", [-1, 1_000_001, True, 2.5, "25", None])
def test_money_invalid(cents):
    with pytest.raises(ValidationError):
        Money(cents)


@pytest.mark.parametrize("status, text", [
    (ReservationStatus.RESERVED, "Reserved"),
    (ReservationStatus.ACTIVE, "In progress"),
    (ReservationStatus.COMPLETED, "Completed"),
    (ReservationStatus.CANCELLED, "Cancelled"),
])
def test_status_str(status, text):
    assert str(status) == text
    assert ReservationStatus(status.value) is status


def test_reservation_defaults():
    r = make()

    assert r.dropoff_address is None
    assert r.starts_at is r.ends_at is r.total is r.user is None
    assert r.pickup_address == ADDRESS


def test_reservation_accepts_address_as_dict():
    r = make(pickup_address={"street": "Via Po 2", "city": "Torino", "zip_code": "10121"},
             dropoff_address='{"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}')

    assert r.pickup_address == Address("Via Po 2", "Torino", "10121")
    assert r.dropoff_address == ADDRESS


def test_reservation_is_immutable():
    r = make()
    with pytest.raises(AttributeError):
        r.status = ReservationStatus.CANCELLED


@pytest.mark.parametrize("changes", [
    {"id": 0},
    {"id": -1},
    {"id": True},
    {"id": "7"},
    {"vehicle_id": 0},
    {"vehicle_id": None},
    {"vehicle": "Fiat Panda"},
    {"status": "RESERVED"},
    {"tariff": 25},
    {"created_at": datetime(2026, 12, 7, 10, 0)},
    {"created_at": "2026-12-07T10:00:00Z"},
    {"expires_at": datetime(2026, 12, 7, 10, 2)},
    {"starts_at": NOW.date()},
    {"ends_at": "later"},
    {"total": 125},
    {"user": {"id": 4, "email": "a@b.it", "name": "", "surname": ""}},
])
def test_reservation_invalid(changes):
    with pytest.raises(ValidationError):
        make(**changes)


@pytest.mark.parametrize("changes", [{"pickup_address": None}, {"pickup_address": {"street": "Via Roma 1"}},
                                     {"dropoff_address": {"street": "", "city": "Milano", "zip_code": "20100"}}])
def test_reservation_invalid_address(changes):
    with pytest.raises(ValueError):
        make(**changes)


def test_reservation_with_user():
    user = ReservationUser(id=4, email="mario.rossi@example.com", name="Mario", surname="Rossi")
    assert make(user=user).user == user


@pytest.mark.parametrize("left, seconds", [
    (timedelta(seconds=90), 90),
    (timedelta(seconds=1), 1),
    (timedelta(milliseconds=1), 1),
    (timedelta(seconds=59, milliseconds=1), 60),
    (timedelta(0), 0),
    (-timedelta(seconds=1), 0),
    (-timedelta(days=1), 0),
])
def test_seconds_left(left, seconds):
    assert make(expires_at=NOW + left).seconds_left(NOW) == seconds


def test_seconds_left_other_timezone():
    rome = timezone(timedelta(hours=1))
    assert make().seconds_left(NOW.astimezone(rome)) == 90


def test_seconds_left_without_expiry():
    assert make(expires_at=None).seconds_left(NOW) == 0


@pytest.mark.parametrize("status", [ReservationStatus.ACTIVE, ReservationStatus.COMPLETED,
                                    ReservationStatus.CANCELLED])
def test_seconds_left_only_while_reserved(status):
    assert make(status=status).seconds_left(NOW) == 0


def test_is_open_until_expiry():
    r = make()

    assert r.is_open(NOW)
    assert r.is_open(NOW + timedelta(seconds=89))
    assert not r.is_open(NOW + timedelta(seconds=90))


def test_is_open_while_riding():
    r = make(status=ReservationStatus.ACTIVE, expires_at=None, starts_at=NOW - timedelta(minutes=5))
    assert r.is_open(NOW + timedelta(days=1))


@pytest.mark.parametrize("status", [ReservationStatus.COMPLETED, ReservationStatus.CANCELLED])
def test_is_open_closed(status):
    assert not make(status=status).is_open(NOW)
