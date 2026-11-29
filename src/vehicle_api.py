from dataclasses import asdict

from valid8 import ValidationError

from config import API_URL
from domain import Brand, CarPlate, ModelName, Vehicle
from http_client import HTTPClient, HTTPError


def _url(vehicle_id: int | None = None) -> str:
    if vehicle_id is None:
        return f"{API_URL}/vehicles/"
    return f"{API_URL}/vehicles/{vehicle_id}/"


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


def list_all() -> list[dict]:
    with HTTPClient() as client:
        items = client.get(_url())
    if not isinstance(items, list):
        raise HTTPError("Risposta non valida")
    return items


def get(vehicle_id: int) -> Vehicle:
    with HTTPClient() as client:
        data = client.get(_url(vehicle_id))
    try:
        return parse_vehicle(data)
    except (KeyError, TypeError, ValueError, ValidationError) as e:
        raise HTTPError("Risposta non valida") from e


def create(vehicle: Vehicle) -> int | None:
    with HTTPClient() as client:
        created = client.post(_url(), to_payload(vehicle))
    return created.get("id") if isinstance(created, dict) else None


def update(vehicle_id: int, vehicle: Vehicle) -> None:
    with HTTPClient() as client:
        client.put(_url(vehicle_id), to_payload(vehicle))


def delete(vehicle_id: int) -> None:
    with HTTPClient() as client:
        client.delete(_url(vehicle_id))