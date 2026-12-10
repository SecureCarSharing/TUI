import pytest

import reservation_api
from domain import AuthToken, Money, ReservationFilters, ReservationStatus, ReservationUser
from http_client import HTTPError
from tests.fake_http import FakeHTTPClient

TOKEN = AuthToken("tok-123")

USER = {"id": 4, "email": "mario.rossi@example.com", "name": "Mario", "surname": "Rossi"}

DATA = {
    "id": 7,
    "user": USER,
    "vehicle": {"id": 3, "brand": "Fiat", "model": "Panda", "plate": "AB123CD",
                "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}},
    "status": "ACTIVE",
    "pickup_address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
    "dropoff_address": None,
    "starts_at": "2026-12-07T10:00:00Z",
    "ends_at": None,
    "expires_at": None,
    "cents_per_minute": 10,
    "total_cents": None,
    "created_at": "2026-12-07T09:59:00Z",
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


def test_admin_urls():
    assert reservation_api._admin_url().endswith("/admin/reservations/")
    assert reservation_api._admin_url(5).endswith("/admin/reservations/5/")
    assert reservation_api._admin_cancel_url(5).endswith("/admin/reservations/5/cancel/")


def test_parse_reservation_with_user():
    r = reservation_api.parse_reservation(DATA)

    assert r.user == ReservationUser(id=4, email="mario.rossi@example.com", name="Mario", surname="Rossi")
    assert r.status is ReservationStatus.ACTIVE
    assert r.tariff == Money(10)


def test_parse_reservation_without_user():
    data = {k: v for k, v in DATA.items() if k != "user"}
    assert reservation_api.parse_reservation(data).user is None


@pytest.mark.parametrize("user", [{}, {**USER, "id": "4"}, {**USER, "email": None}, "mario"])
def test_parse_reservation_invalid_user(user):
    with pytest.raises(reservation_api.PARSE_ERRORS):
        reservation_api.parse_reservation({**DATA, "user": user})


def test_list_all_sends_filters(fake_client):
    fake = fake_client([DATA])
    filters = ReservationFilters(user="rossi", status=ReservationStatus.ACTIVE)

    assert reservation_api.list_all(TOKEN, filters) == [DATA]
    assert fake.requested == [reservation_api._admin_url()]
    assert fake.params == [{"user": "rossi", "status": "ACTIVE"}]
    assert fake.tokens == [TOKEN]


def test_list_all_without_filters(fake_client):
    fake = fake_client([])

    assert reservation_api.list_all(TOKEN, ReservationFilters()) == []
    assert fake.params == [{}]


def test_list_all_rejects_non_list(fake_client):
    fake_client({"detail": "x"})
    with pytest.raises(HTTPError):
        reservation_api.list_all(TOKEN, ReservationFilters())


def test_admin_update(fake_client):
    fake = fake_client(DATA)

    updated = reservation_api.admin_update(TOKEN, 7, {"cents_per_minute": 10})
    assert updated.id == 7
    assert fake.requested == [reservation_api._admin_url(7)]
    assert fake.sent == [{"cents_per_minute": 10}]
    assert fake.tokens == [TOKEN]


def test_admin_cancel(fake_client):
    fake = fake_client({**DATA, "status": "CANCELLED", "ends_at": "2026-12-07T10:05:00Z"})

    cancelled = reservation_api.admin_cancel(TOKEN, 7)
    assert cancelled.status is ReservationStatus.CANCELLED
    assert fake.requested == [reservation_api._admin_cancel_url(7)]
    assert fake.sent == [{}]


@pytest.mark.parametrize("call", [
    lambda: reservation_api.admin_update(TOKEN, 7, {"cents_per_minute": 10}),
    lambda: reservation_api.admin_cancel(TOKEN, 7),
])
def test_invalid_response(fake_client, call):
    fake_client({"id": 7})
    with pytest.raises(HTTPError):
        call()
