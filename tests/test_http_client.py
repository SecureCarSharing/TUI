from unittest.mock import MagicMock, patch

import pytest
import requests

from domain import AuthToken
from http_client import HTTPClient, HTTPError


class TestHTTPClient:
    def test_sets_token_header_from_auth_token_and_string(self):
        with HTTPClient(token=AuthToken("tok-1")) as client:
            assert client._session.headers["Authorization"] == "Token tok-1"
        with HTTPClient(token="tok-2") as client:
            assert client._session.headers["Authorization"] == "Token tok-2"

    def test_get_and_post_success(self):
        mock_resp = MagicMock()
        mock_resp.is_redirect = False
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {"key": "abc"}

        with patch.object(requests.Session, "request", return_value=mock_resp) as req_mock:
            with HTTPClient(token=AuthToken("tok-1")) as client:
                assert client.get("http://localhost:8000/api/v1/auth/user/") == {"key": "abc"}
                assert client.post(
                    "http://localhost:8000/api/v1/auth/login/",
                    json_body={"email": "a@b.it", "password": "x"},
                ) == {"key": "abc"}
            assert req_mock.call_count == 2

    def test_rejects_redirect(self):
        mock_resp = MagicMock()
        mock_resp.is_redirect = True
        mock_resp.status_code = 302

        with patch.object(requests.Session, "request", return_value=mock_resp):
            with HTTPClient() as client:
                with pytest.raises(HTTPError) as exc_info:
                    client.get("http://localhost:8000/api/v1/vehicles/")
                assert exc_info.value.status_code == 302

    def test_propagates_http_error_status_code(self):
        mock_resp = MagicMock()
        mock_resp.is_redirect = False
        mock_resp.status_code = 400
        http_err = requests.HTTPError(response=mock_resp)
        mock_resp.raise_for_status.side_effect = http_err

        with patch.object(requests.Session, "request", return_value=mock_resp):
            with HTTPClient() as client:
                with pytest.raises(HTTPError) as exc_info:
                    client.post("http://localhost:8000/api/v1/auth/login/", json_body={})
                assert exc_info.value.status_code == 400

    def test_handles_network_error_and_invalid_json(self):
        with patch.object(
            requests.Session, "request", side_effect=requests.ConnectionError("down")
        ):
            with HTTPClient() as client:
                with pytest.raises(HTTPError) as exc_info:
                    client.get("http://localhost:8000/api/v1/vehicles/")
                assert exc_info.value.status_code is None

        mock_resp = MagicMock()
        mock_resp.is_redirect = False
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.side_effect = ValueError("not json")
        with patch.object(requests.Session, "request", return_value=mock_resp):
            with HTTPClient() as client:
                with pytest.raises(HTTPError):
                    client.get("http://localhost:8000/api/v1/vehicles/")
