from unittest.mock import MagicMock, patch

import app
from http_client import HTTPError


def _mock_client_factory(get_side_effect=None, post_side_effect=None):
    client = MagicMock()
    client.__enter__.return_value = client
    client.__exit__.return_value = None
    if get_side_effect is not None:
        client.get.side_effect = get_side_effect
    if post_side_effect is not None:
        client.post.side_effect = post_side_effect
    return client


class TestAppAuthFlows:
    def test_login_show_profile_and_logout_flow(self):
        profile_data = {
            "pk": 3,
            "name": "Mario",
            "surname": "Rossi",
            "email": "mario.rossi@example.com",
            "phone": "3331234567",
        }
        inputs = iter(
            [
                "0",  # Login
                "mario.rossi@example.com",
                "Sicura2026!@#",
                "",  # Press Enter
                "1",  # Show my profile
                "",  # Press Enter
                "2",  # Logout
                "",  # Press Enter
                "3",  # Exit (guest menu)
            ]
        )
        client = _mock_client_factory(
            get_side_effect=[profile_data, profile_data],
            post_side_effect=[{"key": "tok-123"}, {"detail": "Successfully logged out."}],
        )

        with (
            patch.object(app.console, "clear"),
            patch.object(app.console, "print") as mock_print,
            patch.object(app.console, "input", side_effect=lambda *a, **kw: next(inputs)),
            patch("app.HTTPClient", return_value=client),
        ):
            app.App().run()

        printed = " ".join(str(call.args[0]) for call in mock_print.call_args_list if call.args)
        assert "Welcome, Mario Rossi!" in printed
        assert "Logged out successfully." in printed
        assert "Bye!" in printed

    def test_login_invalid_credentials_shows_generic_error(self):
        inputs = iter(
            [
                "0",  # Login
                "mario.rossi@example.com",
                "Sbagliata2026!",
                "",  # Press Enter
                "3",  # Exit
            ]
        )
        client = _mock_client_factory(
            post_side_effect=HTTPError("Richiesta non riuscita", status_code=400)
        )

        with (
            patch.object(app.console, "clear"),
            patch.object(app.console, "print") as mock_print,
            patch.object(app.console, "input", side_effect=lambda *a, **kw: next(inputs)),
            patch("app.HTTPClient", return_value=client),
        ):
            app.App().run()

        printed = " ".join(str(call.args[0]) for call in mock_print.call_args_list if call.args)
        assert "Invalid credentials." in printed

    def test_register_success_and_password_mismatch(self):
        profile_data = {
            "pk": 4,
            "name": "Luca",
            "surname": "Bianchi",
            "email": "luca.bianchi@example.com",
            "phone": "3479876543",
        }
        inputs = iter(
            [
                "1",  # Register (mismatch)
                "Luca",
                "Bianchi",
                "luca.bianchi@example.com",
                "3479876543",
                "AltraPass2026!",
                "DiversaPass2026!",
                "",  # Press Enter
                "1",  # Register (success)
                "Luca",
                "Bianchi",
                "luca.bianchi@example.com",
                "3479876543",
                "AltraPass2026!",
                "AltraPass2026!",
                "",  # Press Enter
                "3",  # Exit (authenticated menu)
            ]
        )
        client = _mock_client_factory(
            get_side_effect=[profile_data],
            post_side_effect=[{"key": "tok-luca"}],
        )

        with (
            patch.object(app.console, "clear"),
            patch.object(app.console, "print") as mock_print,
            patch.object(app.console, "input", side_effect=lambda *a, **kw: next(inputs)),
            patch("app.HTTPClient", return_value=client),
        ):
            app.App().run()

        printed = " ".join(str(call.args[0]) for call in mock_print.call_args_list if call.args)
        assert "did not match" in printed
        assert "Registration successful!" in printed

    def test_register_400_generic_error(self):
        inputs = iter(
            [
                "1",  # Register
                "Mario",
                "Rossi",
                "mario.rossi@example.com",
                "3331234567",
                "Sicura2026!@#",
                "Sicura2026!@#",
                "",  # Press Enter
                "3",  # Exit
            ]
        )
        client = _mock_client_factory(
            post_side_effect=HTTPError("Richiesta non riuscita", status_code=400)
        )

        with (
            patch.object(app.console, "clear"),
            patch.object(app.console, "print") as mock_print,
            patch.object(app.console, "input", side_effect=lambda *a, **kw: next(inputs)),
            patch("app.HTTPClient", return_value=client),
        ):
            app.App().run()

        printed = " ".join(str(call.args[0]) for call in mock_print.call_args_list if call.args)
        assert "Unable to complete registration with the provided data." in printed
