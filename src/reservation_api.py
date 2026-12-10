from dataclasses import asdict
from datetime import datetime

from valid8 import ValidationError

from config import API_URL
from domain import Address, AuthToken, Money, Reservation, ReservationFilters, ReservationStatus, ReservationUser
from http_client import HTTPClient, HTTPError
from vehicle_api import parse_vehicle

PARSE_ERRORS = (KeyError, TypeError, ValueError, ValidationError)


def _url(reservation_id: int | None = None) -> str:
    if reservation_id is None:
        return f"{API_URL}/reservations/"
    return f"{API_URL}/reservations/{reservation_id}/"


def _cancel_url(reservation_id: int) -> str:
    return f"{_url(reservation_id)}cancel/"


def _end_url(reservation_id: int) -> str:
    return f"{_url(reservation_id)}end/"


def _admin_url(reservation_id: int | None = None) -> str:
    if reservation_id is None:
        return f"{API_URL}/admin/reservations/"
    return f"{API_URL}/admin/reservations/{reservation_id}/"


def _admin_cancel_url(reservation_id: int) -> str:
    return f"{_admin_url(reservation_id)}cancel/"


def _datetime(value) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("Expected an ISO 8601 date.")
    return datetime.fromisoformat(value)


def parse_user(data: dict) -> ReservationUser:
    return ReservationUser(id=data["id"], email=data["email"], name=data["name"], surname=data["surname"])


def parse_reservation(data: dict) -> Reservation:
    vehicle = data["vehicle"]
    total = data["total_cents"]
    user = data.get("user")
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
        user=None if user is None else parse_user(user),
    )


def _parsed(data) -> Reservation:
    try:
        return parse_reservation(data)
    except PARSE_ERRORS as e:
        raise HTTPError("Invalid response") from e


def _as_list(items) -> list[dict]:
    if not isinstance(items, list):
        raise HTTPError("Invalid response")
    return items


def list_mine(token: AuthToken) -> list[dict]:
    with HTTPClient(token=token) as client:
        return _as_list(client.get(_url()))


def change_vehicle(token: AuthToken, reservation_id: int, vehicle_id: int) -> Reservation:
    with HTTPClient(token=token) as client:
        data = client.patch(_url(reservation_id), {"vehicle": vehicle_id})
    return _parsed(data)


def cancel(token: AuthToken, reservation_id: int) -> Reservation:
    with HTTPClient(token=token) as client:
        data = client.patch(_cancel_url(reservation_id), {})
    return _parsed(data)


def end(reservation_id: int, dropoff_address: Address, token: AuthToken) -> dict:
    with HTTPClient(token=token) as client:
        data = client.patch(
            _end_url(reservation_id),
            json_body={"dropoff_address": asdict(dropoff_address)},
        )
    if not isinstance(data, dict):
        raise HTTPError("Invalid response")
    return data


def list_all(token: AuthToken, filters: ReservationFilters) -> list[dict]:
    with HTTPClient(token=token) as client:
        return _as_list(client.get(_admin_url(), params=filters.to_params()))


def admin_update(token: AuthToken, reservation_id: int, changes: dict) -> Reservation:
    with HTTPClient(token=token) as client:
        data = client.patch(_admin_url(reservation_id), changes)
    return _parsed(data)


def admin_cancel(token: AuthToken, reservation_id: int) -> Reservation:
    with HTTPClient(token=token) as client:
        data = client.patch(_admin_cancel_url(reservation_id), {})
    return _parsed(data)
