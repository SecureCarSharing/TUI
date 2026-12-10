import pytest

import booking_api
from domain import AuthToken, Money, ReservationStatus
from http_client import HTTPError
from tests.fake_http import FakeHTTPClient

TOKEN = AuthToken("tok-123")

ADDRESS = {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}

RESERVED = {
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
    "created_at": "2026-12-07T10:00:00Z",
}

ACTIVE = {**RESERVED, "status": "ACTIVE", "expires_at": None, "starts_at": "2026-12-07T10:01:00Z"}


@pytest.fixture
def fake_client(monkeypatch):
    def install(response):
        fake = FakeHTTPClient(response)

        def factory(*a, **kw):
            fake.tokens.append(kw.get("token"))
            return fake

        monkeypatch.setattr(booking_api, "HTTPClient", factory)
        return fake
    return install


def test_urls():
    assert booking_api._book_url().endswith("/reservations/")
    assert booking_api._start_url(7).endswith("/reservations/7/start/")
    assert "/admin/" not in booking_api._start_url(7)


def test_book(fake_client):
    fake = fake_client(RESERVED)

    r = booking_api.book(TOKEN, 3)

    assert fake.requested == [booking_api._book_url()]
    assert fake.sent == [{"vehicle": 3}]
    assert fake.tokens == [TOKEN]
    assert r.id == 7
    assert r.status is ReservationStatus.RESERVED
    assert r.tariff == Money(25)


def test_start(fake_client):
    fake = fake_client(ACTIVE)

    r = booking_api.start(TOKEN, 7)

    assert fake.requested == [booking_api._start_url(7)]
    assert fake.sent == [{}]
    assert fake.tokens == [TOKEN]
    assert r.status is ReservationStatus.ACTIVE
    assert r.starts_at is not None


@pytest.mark.parametrize("response", [
    None,
    [],
    {},
    {**RESERVED, "status": "PAID"},
    {**RESERVED, "cents_per_minute": -1},
    {**RESERVED, "created_at": "yesterday"},
])
@pytest.mark.parametrize("call", [
    lambda: booking_api.book(TOKEN, 3),
    lambda: booking_api.start(TOKEN, 7),
])
def test_invalid_response(fake_client, response, call):
    fake_client(response)

    with pytest.raises(HTTPError, match="Unexpected server response"):
        call()
