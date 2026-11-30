from unittest.mock import MagicMock, patch

import app
import auth_views
from domain import AuthToken, Email, PersonName, PhoneNumber, UserProfile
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


class TestAuthViews:
    def test_login_show_profile_and_logout_flow(self):
        profile_data = {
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
            patch("auth_api.HTTPClient", return_value=client),
        ):
            app.App().run()

        printed = " ".join(str(call.args[0]) for call in mock_print.call_args_list if call.args)
        assert "Welcome, Mario Rossi!" in printed
        assert "Logged out successfully." in printed
        assert "Bye!" in printed

    def test_login_errors_and_fallback_when_profile_fails(self):
        inputs = iter(["mario.rossi@example.com", "Sbagliata2026!"])
        with (
            patch.object(auth_views.console, "print") as mock_print,
            patch.object(auth_views.console, "input", side_effect=lambda *a, **kw: next(inputs)),
            patch("auth_api.login", side_effect=HTTPError("Richiesta non riuscita", status_code=400)),
        ):
            assert auth_views.login_view() is None
        printed = " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
        assert "Invalid credentials." in printed

        inputs = iter(["mario.rossi@example.com", "Sicura2026!@#"])
        with (
            patch.object(auth_views.console, "print") as mock_print,
            patch.object(auth_views.console, "input", side_effect=lambda *a, **kw: next(inputs)),
            patch("auth_api.login", side_effect=HTTPError("Server down", status_code=500)),
        ):
            assert auth_views.login_view() is None
        printed = " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
        assert "Could not log in:" in printed

        inputs = iter(["mario.rossi@example.com", "Sicura2026!@#"])
        with (
            patch.object(auth_views.console, "print") as mock_print,
            patch.object(auth_views.console, "input", side_effect=lambda *a, **kw: next(inputs)),
            patch("auth_api.login", return_value=AuthToken("tok-123")),
            patch("auth_api.get_profile", side_effect=HTTPError("Temporary error", status_code=500)),
        ):
            res = auth_views.login_view()
        assert res is not None and res[1] is None
        printed = " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
        assert "Login successful!" in printed

    def test_register_success_mismatch_and_errors(self):
        profile = UserProfile(
            name=PersonName("Luca"),
            surname=PersonName("Bianchi"),
            email=Email("luca.bianchi@example.com"),
            phone=PhoneNumber("3479876543"),
        )
        inputs_mismatch = iter(
            ["Luca", "Bianchi", "luca.bianchi@example.com", "3479876543", "AltraPass2026!", "DiversaPass2026!"]
        )
        with (
            patch.object(auth_views.console, "print") as mock_print,
            patch.object(auth_views.console, "input", side_effect=lambda *a, **kw: next(inputs_mismatch)),
        ):
            assert auth_views.register_view() is None
        assert "did not match" in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)

        for status, expected_msg in (
            (400, "Unable to complete registration with the provided data."),
            (500, "Could not register:"),
        ):
            inputs_err = iter(
                ["Luca", "Bianchi", "luca.bianchi@example.com", "3479876543", "AltraPass2026!", "AltraPass2026!"]
            )
            with (
                patch.object(auth_views.console, "print") as mock_print,
                patch.object(auth_views.console, "input", side_effect=lambda *a, **kw: next(inputs_err)),
                patch("auth_api.register", side_effect=HTTPError("fail", status_code=status)),
            ):
                assert auth_views.register_view() is None
            assert expected_msg in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)

        inputs_ok = iter(
            ["Luca", "Bianchi", "luca.bianchi@example.com", "3479876543", "AltraPass2026!", "AltraPass2026!"]
        )
        with (
            patch.object(auth_views.console, "print") as mock_print,
            patch.object(auth_views.console, "input", side_effect=lambda *a, **kw: next(inputs_ok)),
            patch("auth_api.register", return_value=AuthToken("tok-luca")),
            patch("auth_api.get_profile", return_value=profile),
        ):
            res = auth_views.register_view()
        assert res is not None and res[1] == profile
        assert "Registration successful!" in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)

    def test_show_profile_error_and_logout_error(self):
        with (
            patch.object(auth_views.console, "print") as mock_print,
            patch("auth_api.get_profile", side_effect=HTTPError("fail", status_code=500)),
        ):
            auth_views.show_profile(AuthToken("tok-1"))
        assert "Could not load profile:" in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)

        with (
            patch.object(auth_views.console, "print") as mock_print,
            patch("auth_api.logout", side_effect=HTTPError("fail", status_code=500)),
        ):
            auth_views.logout_view(AuthToken("tok-1"))
        assert "Logged out successfully." in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
