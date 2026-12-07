from config import API_URL
from domain import AuthToken
from http_client import HTTPClient, HTTPError


def _url(user_id: int | None = None) -> str:
    if user_id is None:
        return f"{API_URL}/admin/users/"
    return f"{API_URL}/admin/users/{user_id}/"


def list_all(token: AuthToken) -> list[dict]:
    with HTTPClient(token=token) as client:
        items = client.get(_url())
    if not isinstance(items, list):
        raise HTTPError("Invalid response")
    return items


def update(user_id: int, payload: dict, token: AuthToken) -> dict:
    with HTTPClient(token=token) as client:
        data = client.patch(_url(user_id), json_body=payload)
    if not isinstance(data, dict):
        raise HTTPError("Invalid response")
    return data
