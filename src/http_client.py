from __future__ import annotations
import os
from urllib.parse import urlsplit
import requests


class HTTPError(Exception):
    """Errore del client con messaggio generico"""


class HTTPClient:
    TIMEOUT = (5, 15)  # (connessione, lettura) in secondi

    def __init__(self) -> None:
        self._session = requests.Session()


    def __enter__(self) -> HTTPClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self._session.close()

    def get(self, url: str, params: dict | None = None) -> dict:
        return self._request("GET", url, params=params)

    def post(self, url: str, json_body: dict | None = None) -> dict:
        return self._request("POST", url, json=json_body)

    def put(self, url: str, json_body: dict | None = None) -> dict:
        return self._request("PUT", url, json=json_body)

    def patch(self, url: str, json_body: dict | None = None) -> dict:
        return self._request("PATCH", url, json=json_body)

    def delete(self, url: str, json_body: dict | None = None) -> dict:
        return self._request("DELETE", url, json=json_body)

    def _request(self, method: str, url: str, **kwargs) -> dict:
        try:
            resp = self._session.request(method, url, timeout=self.TIMEOUT,
                                         allow_redirects=False, **kwargs)
            if resp.is_redirect:
                raise HTTPError("Redirect non consentiti")
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise HTTPError("Richiesta non riuscita") from exc

        try:
            return resp.json()
        except ValueError as exc:
            raise HTTPError("Risposta non valida") from exc