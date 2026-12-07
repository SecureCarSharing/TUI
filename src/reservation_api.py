from dataclasses import asdict

from config import API_URL
from domain import Address, AuthToken
from http_client import HTTPClient, HTTPError


def _url(path: str = "") -> str:
    if not path:
        return f"{API_URL}/reservations/"
    return f"{API_URL}/reservations/{path.lstrip('/')}"


def list_mine(token: AuthToken) -> list[dict]:
    with HTTPClient(token=token) as client:
        items = client.get(_url())
    if not isinstance(items, list):
        raise HTTPError("Invalid response")
    return items


def end(reservation_id: int, dropoff_address: Address, token: AuthToken) -> dict:
    with HTTPClient(token=token) as client:
        data = client.patch(
            _url(f"{reservation_id}/end/"),
            json_body={"dropoff_address": asdict(dropoff_address)},
        )
    if not isinstance(data, dict):
        raise HTTPError("Invalid response")
    return data
