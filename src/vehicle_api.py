from dataclasses import asdict

from valid8 import ValidationError

from config import API_URL
from domain import AuthToken, Brand, CarPlate, ModelName, Vehicle
from http_client import HTTPClient, HTTPError


def _url(vehicle_id: int | None = None) -> str:
    if vehicle_id is None:
        return f"{API_URL}/vehicles/"
    return f"{API_URL}/vehicles/{vehicle_id}/"


def _admin_url(vehicle_id: int | None = None) -> str:
    if vehicle_id is None:
        return f"{API_URL}/admin/vehicles/"
    return f"{API_URL}/admin/vehicles/{vehicle_id}/"


def parse_vehicle(data: dict) -> Vehicle:
    return Vehicle(
        brand=Brand(data["brand"]),
        model=ModelName(data["model"]),
        plate=CarPlate(data["plate"]),
        address=data["address"],
    )


def to_payload(v: Vehicle) -> dict:
    return {
        "brand": v.brand.name,
        "model": v.model.name,
        "plate": v.plate.number,
        "address": asdict(v.address),
    }


def _as_list(items) -> list[dict]:
    if not isinstance(items, list):
        raise HTTPError("Invalid response")
    return items


def list_available(token: AuthToken) -> list[dict]:
    with HTTPClient(token=token) as client:
        return _as_list(client.get(_url()))


def list_all(token: AuthToken) -> list[dict]:
    with HTTPClient(token=token) as client:
        return _as_list(client.get(_admin_url()))


def get(token: AuthToken, vehicle_id: int) -> Vehicle:
    with HTTPClient(token=token) as client:
        data = client.get(_admin_url(vehicle_id))
    try:
        return parse_vehicle(data)
    except (KeyError, TypeError, ValueError, ValidationError) as e:
        raise HTTPError("Invalid response") from e


def create(token: AuthToken, vehicle: Vehicle) -> int | None:
    with HTTPClient(token=token) as client:
        created = client.post(_admin_url(), to_payload(vehicle))
    return created.get("id") if isinstance(created, dict) else None


def update(token: AuthToken, vehicle_id: int, vehicle: Vehicle) -> None:
    with HTTPClient(token=token) as client:
        client.put(_admin_url(vehicle_id), to_payload(vehicle))


def delete(token: AuthToken, vehicle_id: int) -> None:
    with HTTPClient(token=token) as client:
        client.delete(_admin_url(vehicle_id))