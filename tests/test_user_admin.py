from unittest.mock import MagicMock, patch

import pytest

import user_admin_api
import user_admin_views
from domain import AuthToken
from http_client import HTTPError


def _mock_client(get_return=None, patch_return=None):
    client = MagicMock()
    client.__enter__.return_value = client
    client.__exit__.return_value = None
    client.get.return_value = get_return
    client.patch.return_value = patch_return
    return client


def test_user_admin_api_list_and_update():
    token = AuthToken("tok-hr")
    client = _mock_client(
        get_return=[{"id": 2, "email": "a@b.it", "roles": ["FM"], "is_active": True}],
        patch_return={"id": 2, "roles": ["HR"]},
    )
    with patch("user_admin_api.HTTPClient", return_value=client):
        assert len(user_admin_api.list_all(token)) == 1
        updated = user_admin_api.update(2, {"roles": ["HR"]}, token)
    assert updated["roles"] == ["HR"]

    bad = _mock_client(get_return={}, patch_return=[])
    with patch("user_admin_api.HTTPClient", return_value=bad):
        with pytest.raises(HTTPError):
            user_admin_api.list_all(token)
        with pytest.raises(HTTPError):
            user_admin_api.update(2, {"roles": ["HR"]}, token)


def test_manage_users_view_updates_roles_and_rejects_unknown():
    token = AuthToken("tok-admin")
    users = [{"id": 2, "name": "Mario", "surname": "Rossi", "email": "mario@example.com", "is_active": True, "roles": []}]

    inputs_ok = iter(["y", "2", "FM, HR"])
    with (
        patch.object(user_admin_views.console, "print") as mock_print,
        patch.object(user_admin_views.console, "input", side_effect=lambda *a, **kw: next(inputs_ok)),
        patch("user_admin_api.list_all", return_value=users),
        patch("user_admin_api.update", return_value={"id": 2, "roles": ["FM", "HR"]}) as mock_update,
    ):
        user_admin_views.manage_users(token)
    mock_update.assert_called_once_with(2, {"roles": ["FM", "HR"]}, token)
    assert "User #2 updated:" in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)

    inputs_bad = iter(["y", "2", "SUPERHACKER"])
    with (
        patch.object(user_admin_views.console, "print") as mock_print,
        patch.object(user_admin_views.console, "input", side_effect=lambda *a, **kw: next(inputs_bad)),
        patch("user_admin_api.list_all", return_value=users),
    ):
        user_admin_views.manage_users(token)
    assert "Invalid role specified." in " ".join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
