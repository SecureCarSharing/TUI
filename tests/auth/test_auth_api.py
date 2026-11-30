from unittest.mock import MagicMock, patch

import pytest

import auth_api
from domain import AuthToken, Email, LoginPassword, Password, PersonName, PhoneNumber
from http_client import HTTPError


def _mock_client(get_return=None, post_return=None):
    client = MagicMock()
    client.__enter__.return_value = client
    client.__exit__.return_value = None
    client.get.return_value = get_return
    client.post.return_value = post_return
    return client


class TestAuthAPI:
    def test_login_success_and_invalid_responses(self):
        client = _mock_client(post_return={"key": "tok-123"})
        with patch("auth_api.HTTPClient", return_value=client):
            token = auth_api.login(Email("mario.rossi@example.com"), LoginPassword("Sicura2026!@#"))
        assert token.key == "tok-123"

        for bad_resp in ("not-a-dict", {}, {"key": "   "}):
            bad_client = _mock_client(post_return=bad_resp)
            with patch("auth_api.HTTPClient", return_value=bad_client):
                with pytest.raises(HTTPError):
                    auth_api.login(Email("mario.rossi@example.com"), LoginPassword("Sicura2026!@#"))

    def test_register_success(self):
        client = _mock_client(post_return={"key": "tok-reg"})
        with patch("auth_api.HTTPClient", return_value=client):
            token = auth_api.register(
                PersonName("Luca"),
                PersonName("Bianchi"),
                Email("luca.bianchi@example.com"),
                PhoneNumber("3479876543"),
                Password("AltraPass2026!"),
                "AltraPass2026!",
            )
        assert token.key == "tok-reg"
        client.post.assert_called_once()

    def test_get_profile_success_and_invalid_payload(self):
        valid_data = {
            "name": "Mario",
            "surname": "Rossi",
            "email": "mario.rossi@example.com",
            "phone": "3331234567",
        }
        client = _mock_client(get_return=valid_data)
        with patch("auth_api.HTTPClient", return_value=client):
            profile = auth_api.get_profile(AuthToken("tok-123"))
        assert str(profile) == "Mario Rossi (mario.rossi@example.com)"

        for bad_data in (["not-a-dict"], {"name": "Mario"}):
            bad_client = _mock_client(get_return=bad_data)
            with patch("auth_api.HTTPClient", return_value=bad_client):
                with pytest.raises(HTTPError):
                    auth_api.get_profile(AuthToken("tok-123"))

    def test_logout_calls_endpoint(self):
        client = _mock_client(post_return={"detail": "Successfully logged out."})
        with patch("auth_api.HTTPClient", return_value=client):
            auth_api.logout(AuthToken("tok-123"))
        client.post.assert_called_once()
