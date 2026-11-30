from valid8 import ValidationError

from config import API_URL
from domain import (
    AuthToken,
    Email,
    LoginPassword,
    Password,
    PersonName,
    PhoneNumber,
    UserProfile,
)
from http_client import HTTPClient, HTTPError


def _url(endpoint: str) -> str:
    return f"{API_URL}/auth/{endpoint.lstrip('/')}"


def parse_user_profile(data: dict) -> UserProfile:
    return UserProfile(
        name=PersonName(data["name"]),
        surname=PersonName(data["surname"]),
        email=Email(data["email"]),
        phone=PhoneNumber(data["phone"]) if data.get("phone") else None,
    )


def _extract_token(resp: object) -> AuthToken:
    key = resp.get("key") if isinstance(resp, dict) else None
    if not isinstance(key, str):
        raise HTTPError("Invalid response")
    try:
        return AuthToken(key)
    except (TypeError, ValueError, ValidationError) as e:
        raise HTTPError("Invalid response") from e


def login(email: Email, password: LoginPassword) -> AuthToken:
    with HTTPClient() as client:
        resp = client.post(
            _url("login/"),
            json_body={"email": str(email), "password": password.value},
        )
    return _extract_token(resp)


def register(
    name: PersonName,
    surname: PersonName,
    email: Email,
    phone: PhoneNumber,
    password1: Password,
    password2: str,
) -> AuthToken:
    with HTTPClient() as client:
        resp = client.post(
            _url("registration/"),
            json_body={
                "name": str(name),
                "surname": str(surname),
                "email": str(email),
                "phone": str(phone),
                "password1": password1.value,
                "password2": password2,
            },
        )
    return _extract_token(resp)


def get_profile(token: AuthToken) -> UserProfile:
    with HTTPClient(token=token) as client:
        data = client.get(_url("user/"))
    if not isinstance(data, dict):
        raise HTTPError("Invalid response")
    try:
        return parse_user_profile(data)
    except (KeyError, TypeError, ValueError, ValidationError) as e:
        raise HTTPError("Invalid response") from e


def logout(token: AuthToken) -> None:
    with HTTPClient(token=token) as client:
        client.post(_url("logout/"))
