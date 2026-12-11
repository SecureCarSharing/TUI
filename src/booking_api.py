from config import API_URL
from domain import AuthToken, Reservation
from http_client import HTTPClient, HTTPError
from reservation_api import PARSE_ERRORS, parse_reservation


def _book_url() -> str:
    return f"{API_URL}/reservations/"


def _start_url(reservation_id: int) -> str:
    return f"{API_URL}/reservations/{reservation_id}/start/"


def _parsed(data) -> Reservation:
    try:
        return parse_reservation(data)
    except PARSE_ERRORS as e:
        raise HTTPError("Unexpected server response: check 'Show my reservations'.") from e


def book(token: AuthToken, vehicle_id: int) -> Reservation:
    with HTTPClient(token=token) as client:
        data = client.post(_book_url(), {"vehicle": vehicle_id})
    return _parsed(data)


def start(token: AuthToken, reservation_id: int) -> Reservation:
    with HTTPClient(token=token) as client:
        data = client.patch(_start_url(reservation_id), {})
    return _parsed(data)
