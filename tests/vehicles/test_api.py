import pytest

import vehicle_api
from domain import Vehicle, Brand, ModelName, CarPlate, Address
from vehicle_api import to_payload, parse_vehicle
from tests.fake_http import FakeHTTPClient
from domain import AuthToken
from http_client import HTTPClient, HTTPError

TOKEN = AuthToken("tok-123")

VEHICLE_DATA = {
    "brand": "Tesla",
    "model": "Model Y",
    "plate": "AB125AA",
    "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
}

VEHICLE_DATA_INVALID = {
    "brand": "Tesla",
    "plate": "AB125AA",
    "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
}



@pytest.fixture
def fake_client(monkeypatch):
    def install(response):
        fake = FakeHTTPClient(response)

        def factory(*a, **kw):
            fake.tokens.append(kw.get("token"))
            return fake

        monkeypatch.setattr(vehicle_api, "HTTPClient", factory)
        return fake
    return install

def test_url():
    assert vehicle_api._url().endswith("/vehicles/")
    assert vehicle_api._url(5).endswith("/vehicles/5/")


def test_admin_url():
    assert vehicle_api._admin_url().endswith("/admin/vehicles/")
    assert vehicle_api._admin_url(5).endswith("/admin/vehicles/5/")


def test_parse_vehicle():
    v = Vehicle(
        brand=Brand(str(VEHICLE_DATA["brand"])),
        model=ModelName(str(VEHICLE_DATA["model"])),
        plate=CarPlate(str(VEHICLE_DATA["plate"])),
        address=Address(street=str(VEHICLE_DATA["address"]["street"]), city=str(VEHICLE_DATA["address"]["city"]), zip_code=str(VEHICLE_DATA["address"]["zip_code"])),
    )
    v_parsed = parse_vehicle(VEHICLE_DATA)

    assert v.plate == v_parsed.plate
    assert v.address == v_parsed.address
    assert v.brand == v_parsed.brand
    assert v.model == v_parsed.model


def test_to_payload():
    v = parse_vehicle(VEHICLE_DATA)
    v_dict = to_payload(v)
    assert v_dict["brand"] == "Tesla"
    assert v_dict["model"] == "Model Y"
    assert v_dict["plate"] == "AB125AA"
    assert v_dict["address"]["street"] == "Via Roma 1"
    assert v_dict["address"]["city"] == "Milano"
    assert v_dict["address"]["zip_code"] == "20100"


def test_list_available_uses_customer_endpoint(fake_client):
    items = [VEHICLE_DATA]
    client = fake_client(items)

    assert vehicle_api.list_available(TOKEN) == items
    assert client.requested == [vehicle_api._url()]
    assert client.tokens == [TOKEN]


def test_list_available_invalid_response(fake_client):
    fake_client(VEHICLE_DATA)

    with pytest.raises(HTTPError, match="Invalid response"):
        vehicle_api.list_available(TOKEN)


def test_list_all_uses_admin_endpoint(fake_client):
    items = [VEHICLE_DATA]
    client = fake_client(items)

    assert vehicle_api.list_all(TOKEN) == items
    assert client.requested == [vehicle_api._admin_url()]
    assert client.tokens == [TOKEN]

def test_list_all_invalid_response(fake_client):
    items = VEHICLE_DATA_INVALID
    fake_client(items)

    with pytest.raises(HTTPError, match="Invalid response"):
        vehicle_api.list_all(TOKEN)



def test_get(fake_client):
    client = fake_client(VEHICLE_DATA)
    result = vehicle_api.get(TOKEN, 1)

    assert isinstance(result, Vehicle)
    assert result.plate == CarPlate("AB125AA")
    assert result.brand == Brand("Tesla")
    assert client.requested == [vehicle_api._admin_url(1)]
    assert client.tokens == [TOKEN]

def test_get_invalid_model(fake_client):
    fake_client(VEHICLE_DATA_INVALID)

    with pytest.raises(HTTPError, match="Invalid response"):
        vehicle_api.get(TOKEN, 1)


def test_create_vehicle(fake_client):
    client = fake_client(None)
    v = parse_vehicle(VEHICLE_DATA)
    vehicle_api.create(TOKEN, v)

    assert client.requested == [vehicle_api._admin_url()]
    assert client.tokens == [TOKEN]
    assert client.sent == [to_payload(v)]


def test_update_vehicle(fake_client):
    v_updated = parse_vehicle({**VEHICLE_DATA, "plate": "AB125AB"})
    client = fake_client(None)

    vehicle_api.update(TOKEN, 1, v_updated)

    assert client.requested == [vehicle_api._admin_url(1)]
    assert client.tokens == [TOKEN]
    assert client.sent == [to_payload(v_updated)]

def test_delete_vehicle(fake_client):
    client = fake_client(None)
    vehicle_api.delete(TOKEN, 1)

    assert client.requested == [vehicle_api._admin_url(1)]
    assert client.tokens == [TOKEN]
    assert client.sent == []

