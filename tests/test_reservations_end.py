from unittest.mock import MagicMock, patch

import pytest

import reservation_api
import reservation_views
from domain import Address, AuthToken
from http_client import HTTPError


def _mock_client(get_return=None, patch_return=None):
    client = MagicMock()
    client.__enter__.return_value = client
    client.__exit__.return_value = None
    client.get.return_value = get_return
    client.patch.return_value = patch_return
    return client


def test_reservation_api_list_and_end():
    token = AuthToken("tok-123")
    client = _mock_client(
        get_return=[{"id": 7, "status": "ACTIVE"}],
        patch_return={"id": 7, "status": "COMPLETED", "total_cents": 125},
    )
    with patch("reservation_api.HTTPClient", return_value=client):
        assert reservation_api.list_mine(token) == [{"id": 7, "status": "ACTIVE"}]
        res = reservation_api.end(7, Address("Via Torino 20", "Milano", "20123"), token)
    assert res["status"] == "COMPLETED"
    client.patch.assert_called_once()

    bad = _mock_client(get_return={"not": "a list"}, patch_return=["not-a-dict"])
    with patch("reservation_api.HTTPClient", return_value=bad):
        with pytest.raises(HTTPError):
            reservation_api.list_mine(token)
        with pytest.raises(HTTPError):
            reservation_api.end(7, Address("Via Torino 20", "Milano", "20123"), token)


def test_end_reservation_view_success_and_no_active():
    token = AuthToken("tok-123")
    with (
        patch.object(reservation_views.console, "print") as mock_print,
        patch("reservation_api.list_mine", return_value=[]),
    ):
        reservation_views.end_reservation(token)
    assert "No active reservation found." in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)

    inputs = iter(["Via Torino 20", "Milano", "20123"])
    with (
        patch.object(reservation_views.console, "print") as mock_print,
        patch.object(reservation_views.console, "input", side_effect=lambda *a, **kw: next(inputs)),
        patch("reservation_api.list_mine", return_value=[{"id": 7, "vehicle": 2, "status": "ACTIVE"}]),
        patch("reservation_api.end", return_value={"id": 7, "status": "COMPLETED", "total_cents": 125}),
    ):
        reservation_views.end_reservation(token)
    printed = " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
    assert "Reservation #7 completed!" in printed
    assert "1.25 EUR" in printed


def test_end_reservation_view_handles_http_errors():
    token = AuthToken("tok-123")
    for status_code, expected in (
        (409, "Reservation cannot be ended."),
        (400, "Invalid dropoff address."),
        (500, "Could not end reservation:"),
    ):
        inputs = iter(["Via Torino 20", "Milano", "20123"])
        with (
            patch.object(reservation_views.console, "print") as mock_print,
            patch.object(reservation_views.console, "input", side_effect=lambda *a, **kw: next(inputs)),
            patch("reservation_api.list_mine", return_value=[{"id": 7, "vehicle": 2, "status": "ACTIVE"}]),
            patch("reservation_api.end", side_effect=HTTPError("fail", status_code=status_code)),
        ):
            reservation_views.end_reservation(token)
        assert expected in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
