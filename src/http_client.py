from __future__ import annotations

from typing import TYPE_CHECKING
import requests

if TYPE_CHECKING:
    from domain import AuthToken


class HTTPError(Exception):
    """Errore del client con messaggio generico"""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class HTTPClient:
    TIMEOUT = (5, 15)  # (connessione, lettura) in secondi

    def __init__(self, token: AuthToken | str | None = None) -> None:
        self._session = requests.Session()
        if token is not None:
            if hasattr(token, "authorization_header"):
                self._session.headers.update(token.authorization_header())
            else:
                self._session.headers["Authorization"] = f"Token {token}"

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
            self._session.cookies.clear()
            resp = self._session.request(
                method,
                url,
                timeout=self.TIMEOUT,
                allow_redirects=False,
                **kwargs,
            )
            self._session.cookies.clear()
            if resp.is_redirect:
                raise HTTPError("Redirect non consentiti", status_code=resp.status_code)
            resp.raise_for_status()
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            raise HTTPError("Richiesta non riuscita", status_code=status) from exc
        except requests.RequestException as exc:
            raise HTTPError("Richiesta non riuscita") from exc

        try:
            return resp.json()
        except ValueError as exc:
            raise HTTPError("Risposta non valida") from exc
