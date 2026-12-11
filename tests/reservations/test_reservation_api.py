from datetime import datetime, timezone

import pytest

import reservation_api
from domain import Address, AuthToken, CarPlate, Money, ReservationStatus
from http_client import HTTPError
from tests.fake_http import FakeHTTPClient

TOKEN = AuthToken("tok-123")

ADDRESS = {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}
OTHER_ADDRESS = {"street": "Via Po 2", "city": "Torino", "zip_code": "10121"}

DATA = {
    "id": 7,
    "vehicle": {"id": 3, "brand": "FIAT", "model": "Panda", "plate": "AB 123 CD", "address": ADDRESS},
    "status": "RESERVED",
    "pickup_address": ADDRESS,
    "dropoff_address": None,
    "starts_at": None,
    "ends_at": None,
    "expires_at": "2026-12-07T10:02:00Z",
    "cents_per_minute": 25,
    "total_cents": None,
    "created_at": "2026-12-07T10:00:00.123456Z",
    "updated_at": "2026-12-07T10:00:00.123456Z",
}

COMPLETED = {
    **DATA,
    "status": "COMPLETED",
    "expires_at": None,
    "starts_at": "2026-12-07T10:01:00+00:00",
    "ends_at": "2026-12-07T10:06:00+00:00",
    "dropoff_address": OTHER_ADDRESS,
    "total_cents": 125,
}


@pytest.fixture
def fake_client(monkeypatch):
    def install(response):
        fake = FakeHTTPClient(response)

        def factory(*a, **kw):
            fake.tokens.append(kw.get("token"))
            return fake

        monkeypatch.setattr(reservation_api, "HTTPClient", factory)
        return fake
    return install


def test_urls():
    assert reservation_api._url().endswith("/reservations/")
    assert reservation_api._url(5).endswith("/reservations/5/")
    assert reservation_api._cancel_url(5).endswith("/reservations/5/cancel/")
    assert "/admin/" not in reservation_api._cancel_url(5)
    assert reservation_api._end_url(5).endswith("/reservations/5/end/")


def test_parse_reserved():
    r = reservation_api.parse_reservation(DATA)

    assert r.id == 7
    assert r.vehicle_id == 3
    assert r.vehicle.plate == CarPlate("AB123CD")
    assert r.status is ReservationStatus.RESERVED
    assert r.tariff == Money(25)
    assert r.pickup_address == Address(**ADDRESS)
    assert r.dropoff_address is None
    assert r.created_at == datetime(2026, 12, 7, 10, 0, 0, 123456, tzinfo=timezone.utc)
    assert r.expires_at == datetime(2026, 12, 7, 10, 2, tzinfo=timezone.utc)
    assert r.starts_at is r.ends_at is r.total is r.user is None


def test_parse_completed():
    r = reservation_api.parse_reservation(COMPLETED)

    assert r.status is ReservationStatus.COMPLETED
    assert r.dropoff_address == Address(**OTHER_ADDRESS)
    assert r.total == Money(125)
    assert r.starts_at == datetime(2026, 12, 7, 10, 1, tzinfo=timezone.utc)
    assert r.ends_at == datetime(2026, 12, 7, 10, 6, tzinfo=timezone.utc)
    assert r.expires_at is None


@pytest.mark.parametrize("changes", [
    {"id": 0},
    {"id": "7"},
    {"status": "PAID"},
    {"status": None},
    {"cents_per_minute": -1},
    {"cents_per_minute": "25"},
    {"total_cents": 2.5},
    {"created_at": "2026-12-07T10:00:00"},
    {"created_at": None},
    {"created_at": 1765101600},
    {"expires_at": "domani"},
    {"starts_at": "2026-12-07 10:01"},
    {"pickup_address": None},
    {"pickup_address": {"street": "Via Roma 1", "city": "Milano"}},
    {"dropoff_address": {"street": "", "city": "Milano", "zip_code": "20100"}},
    {"vehicle": {**DATA["vehicle"], "plate": "AB12"}},
    {"vehicle": {k: v for k, v in DATA["vehicle"].items() if k != "id"}},
    {"vehicle": None},
])
def test_parse_invalid(changes):
    with pytest.raises(reservation_api.PARSE_ERRORS):
        reservation_api.parse_reservation({**DATA, **changes})


@pytest.mark.parametrize("missing", ["id", "vehicle", "status", "pickup_address", "dropoff_address", "starts_at",
                                     "ends_at", "expires_at", "cents_per_minute", "total_cents", "created_at"])
def test_parse_missing_field(missing):
    with pytest.raises(reservation_api.PARSE_ERRORS):
        reservation_api.parse_reservation({k: v for k, v in DATA.items() if k != missing})


def test_list_mine(fake_client):
    fake = fake_client([DATA, COMPLETED])

    assert reservation_api.list_mine(TOKEN) == [DATA, COMPLETED]
    assert fake.requested == [reservation_api._url()]
    assert fake.params == [None]
    assert fake.tokens == [TOKEN]


def test_list_mine_empty(fake_client):
    fake_client([])
    assert reservation_api.list_mine(TOKEN) == []


@pytest.mark.parametrize("response", [{"detail": "x"}, None, "[]"])
def test_list_mine_rejects_non_list(fake_client, response):
    fake_client(response)
    with pytest.raises(HTTPError):
        reservation_api.list_mine(TOKEN)


def test_change_vehicle(fake_client):
    moved = {**DATA, "vehicle": {"id": 9, "brand": "Volkswagen", "model": "Golf", "plate": "EF456GH",
                                 "address": OTHER_ADDRESS}, "pickup_address": OTHER_ADDRESS}
    fake = fake_client(moved)

    updated = reservation_api.change_vehicle(TOKEN, 7, 9)

    assert (updated.id, updated.vehicle_id) == (7, 9)
    assert updated.pickup_address == Address(**OTHER_ADDRESS)
    assert fake.requested == [reservation_api._url(7)]
    assert fake.sent == [{"vehicle": 9}]
    assert fake.tokens == [TOKEN]


def test_cancel(fake_client):
    fake = fake_client({**DATA, "status": "CANCELLED", "expires_at": None, "ends_at": "2026-12-07T10:01:00Z"})

    cancelled = reservation_api.cancel(TOKEN, 7)

    assert cancelled.status is ReservationStatus.CANCELLED
    assert fake.requested == [reservation_api._cancel_url(7)]
    assert fake.sent == [{}]
    assert fake.tokens == [TOKEN]


def test_end(fake_client):
    fake = fake_client(COMPLETED)

    ended = reservation_api.end(TOKEN, 7, Address(**OTHER_ADDRESS))

    assert ended.status is ReservationStatus.COMPLETED
    assert ended.total == Money(125)
    assert ended.dropoff_address == Address(**OTHER_ADDRESS)
    assert fake.requested == [reservation_api._end_url(7)]
    assert fake.sent == [{"dropoff_address": OTHER_ADDRESS}]
    assert fake.tokens == [TOKEN]


@pytest.mark.parametrize("call", [
    lambda: reservation_api.change_vehicle(TOKEN, 7, 9),
    lambda: reservation_api.cancel(TOKEN, 7),
    lambda: reservation_api.end(TOKEN, 7, Address(**OTHER_ADDRESS)),
])
@pytest.mark.parametrize("response", [{"id": 7}, [], None, {**DATA, "status": "LOST"}])
def test_invalid_response(fake_client, call, response):
    fake_client(response)
    with pytest.raises(HTTPError, match="Invalid response"):
        call()


@pytest.mark.parametrize("call", [
    lambda: reservation_api.list_mine(TOKEN),
    lambda: reservation_api.change_vehicle(TOKEN, 7, 9),
    lambda: reservation_api.cancel(TOKEN, 7),
    lambda: reservation_api.end(TOKEN, 7, Address(**OTHER_ADDRESS)),
])
def test_http_errors_propagate(monkeypatch, call):
    class Failing(FakeHTTPClient):
        def get(self, url, params=None):
            raise HTTPError("Richiesta non riuscita", status_code=409)

        def patch(self, url, payload):
            raise HTTPError("Richiesta non riuscita", status_code=409)

    monkeypatch.setattr(reservation_api, "HTTPClient", lambda *a, **kw: Failing(None))

    with pytest.raises(HTTPError) as e:
        call()
    assert e.value.status_code == 409
