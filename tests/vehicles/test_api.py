import pytest

import vehicle_api
from domain import Vehicle, Brand, ModelName, CarPlate, Address
from vehicle_api import to_payload, parse_vehicle
from tests.fake_http import FakeHTTPClient
from http_client import HTTPClient, HTTPError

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
        monkeypatch.setattr(vehicle_api, "HTTPClient", lambda *a, **kw: fake)
        return fake
    return install

def test_url():
    assert vehicle_api._url().endswith("/vehicles/")
    assert vehicle_api._url(5).endswith("/vehicles/5/")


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


def test_list_all_returns_items(fake_client):
    items = [VEHICLE_DATA]
    client = fake_client(items)

    assert vehicle_api.list_all() == items
    assert client.requested == [vehicle_api._url()]

def test_list_all_invalid_response(fake_client):
    items = VEHICLE_DATA_INVALID
    fake_client(items)

    with pytest.raises(HTTPError, match="Invalid response"):
        vehicle_api.list_all()



def test_get(fake_client):
    client = fake_client(VEHICLE_DATA)
    result = vehicle_api.get(1)

    assert isinstance(result, Vehicle)
    assert result.plate == CarPlate("AB125AA")
    assert result.brand == Brand("Tesla")
    assert client.requested == [vehicle_api._url(1)]

def test_get_invalid_model(fake_client):
    fake_client(VEHICLE_DATA_INVALID)

    with pytest.raises(HTTPError, match="Invalid response"):
        vehicle_api.get(1)


def test_create_vehicle(fake_client):
    client = fake_client(None)
    v = parse_vehicle(VEHICLE_DATA)
    vehicle_api.create(v)

    assert client.requested == [vehicle_api._url()]
    assert client.sent == [to_payload(v)]


def test_update_vehicle(fake_client):
    v_updated = parse_vehicle({**VEHICLE_DATA, "plate": "AB125AB"})
    client = fake_client(None)

    vehicle_api.update(1, v_updated)

    assert client.requested == [vehicle_api._url(1)]
    assert client.sent == [to_payload(v_updated)]

def test_delete_vehicle(fake_client):
    client = fake_client(None)
    vehicle_api.delete(1)

    assert client.requested == [vehicle_api._url(1)]
    assert client.sent == []

