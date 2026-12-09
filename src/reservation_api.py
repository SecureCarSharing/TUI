from datetime import datetime

from valid8 import ValidationError

from config import API_URL
from domain import AuthToken, Money, Reservation, ReservationStatus
from http_client import HTTPClient, HTTPError
from vehicle_api import parse_vehicle

PARSE_ERRORS = (KeyError, TypeError, ValueError, ValidationError)


def _url(reservation_id: int | None = None) -> str:
    if reservation_id is None:
        return f"{API_URL}/reservations/"
    return f"{API_URL}/reservations/{reservation_id}/"


def _cancel_url(reservation_id: int) -> str:
    return f"{_url(reservation_id)}cancel/"


def _datetime(value) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("Expected an ISO 8601 date.")
    return datetime.fromisoformat(value)


def parse_reservation(data: dict) -> Reservation:
    vehicle = data["vehicle"]
    total = data["total_cents"]
    return Reservation(
        id=data["id"],
        vehicle_id=vehicle["id"],
        vehicle=parse_vehicle(vehicle),
        status=ReservationStatus(data["status"]),
        tariff=Money(data["cents_per_minute"]),
        created_at=_datetime(data["created_at"]),
        pickup_address=data["pickup_address"],
        dropoff_address=data["dropoff_address"],
        expires_at=_datetime(data["expires_at"]),
        starts_at=_datetime(data["starts_at"]),
        ends_at=_datetime(data["ends_at"]),
        total=None if total is None else Money(total),
    )


def _parsed(data) -> Reservation:
    try:
        return parse_reservation(data)
    except PARSE_ERRORS as e:
        raise HTTPError("Invalid response") from e


def list_mine(token: AuthToken) -> list[dict]:
    with HTTPClient(token=token) as client:
        items = client.get(_url())
    if not isinstance(items, list):
        raise HTTPError("Invalid response")
    return items


def change_vehicle(token: AuthToken, reservation_id: int, vehicle_id: int) -> Reservation:
    with HTTPClient(token=token) as client:
        data = client.patch(_url(reservation_id), {"vehicle": vehicle_id})
    return _parsed(data)


def cancel(token: AuthToken, reservation_id: int) -> Reservation:
    with HTTPClient(token=token) as client:
        data = client.patch(_cancel_url(reservation_id), {})
    return _parsed(data)
