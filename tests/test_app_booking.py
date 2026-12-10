from unittest.mock import MagicMock, patch

import pytest

import app
from domain import AuthToken

PROFILE = {
    "name": "Mario",
    "surname": "Rossi",
    "email": "mario.rossi@example.com",
    "phone": "3331234567",
    "roles": [],
}

LOGIN = ["0", "mario.rossi@example.com", "Sicura2026!@#", ""]


def _client():
    client = MagicMock()
    client.__enter__.return_value = client
    client.__exit__.return_value = None
    client.post.return_value = {"key": "tok-123"}
    client.get.return_value = PROFILE
    return client


def test_entry_0_books_with_the_logged_user_token():
    answers = iter(LOGIN + ["0"])
    with (
        patch.object(app.console, "clear"),
        patch.object(app.console, "print"),
        patch.object(app.console, "input", side_effect=lambda *a, **kw: next(answers)),
        patch("app.HTTPClient", return_value=_client()),
        patch("app.print_menu"),
        patch.object(app, "book_vehicle") as book,
        pytest.raises(StopIteration),
    ):
        app.App().run()

    book.assert_called_once_with(AuthToken("tok-123"))
