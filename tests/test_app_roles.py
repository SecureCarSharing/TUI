from unittest.mock import MagicMock, patch

import pytest

import app
from domain import AuthToken

PROFILE = {
    "name": "Mario",
    "surname": "Rossi",
    "email": "mario.rossi@example.com",
    "phone": "3331234567",
}

LOGIN = ["0", "mario.rossi@example.com", "Sicura2026!@#", ""]
EXIT = "5"


def _client(profile):
    client = MagicMock()
    client.__enter__.return_value = client
    client.__exit__.return_value = None
    client.post.return_value = {"key": "tok-123"}
    client.get.return_value = profile
    return client


def _run(inputs, profile):
    answers = iter(inputs)
    with (
        patch.object(app.console, "clear"),
        patch.object(app.console, "print"),
        patch.object(app.console, "input", side_effect=lambda *a, **kw: next(answers)),
        patch("app.HTTPClient", return_value=_client(profile)),
        patch("app.print_menu") as print_menu,
    ):
        app.App().run()
    return [call.args[0].plain for call in print_menu.call_args_list]


@pytest.mark.parametrize(
    "roles, fleet_visible, hr_visible",
    [
        (None, False, False),
        ([], False, False),
        (["HR"], False, True),
        (["FM"], True, False),
        (["ADMIN"], True, True),
        (["ADMIN", "FM", "HR"], True, True),
        (["SUPERUSER"], False, False),
        ("ADMIN", False, False),
    ],
)
def test_admin_section_depends_on_roles(roles, fleet_visible, hr_visible):
    profile = PROFILE if roles is None else {**PROFILE, "roles": roles}

    menus = _run(LOGIN + [EXIT], profile)

    guest_menu, user_menu = menus[0], menus[-1]
    assert "Admin" not in guest_menu
    assert ("── Admin ──" in user_menu) is (fleet_visible or hr_visible)
    assert user_menu.count("View all vehicles") == int(fleet_visible)
    assert user_menu.count("Manage vehicle") == int(fleet_visible)
    assert user_menu.count("Manage users") == int(hr_visible)


def test_admin_section_hidden_after_logout():
    menus = _run(LOGIN + ["4", "", "2"], {**PROFILE, "roles": ["ADMIN"]})

    assert "── Admin ──" in menus[1]
    assert "── Admin ──" not in menus[-1]


def test_fleet_manager_and_hr_entries_receive_token():
    show_all = MagicMock()
    manage_users = MagicMock()
    section = (
        ("View all vehicles", show_all, app.FLEET_ROLES),
        ("Manage users", manage_users, app.HR_ROLES),
    )

    with patch.object(app, "ADMIN_SECTION", section):
        _run(LOGIN + ["6", "", EXIT], {**PROFILE, "roles": ["FM"]})
        _run(LOGIN + ["6", "", EXIT], {**PROFILE, "roles": ["HR"]})

    show_all.assert_called_once_with(AuthToken("tok-123"))
    manage_users.assert_called_once_with(AuthToken("tok-123"))


@pytest.mark.parametrize("roles", [[], ["HR"], ["FM"], ["ADMIN"]])
def test_my_reservations_entry_for_every_user(roles):
    with patch.object(app, "show_my_reservations") as show_mine:
        menus = _run(LOGIN + ["1", "", EXIT], {**PROFILE, "roles": roles})

    assert "Admin" not in menus[0]
    assert menus[0].count("Show my reservations") == 0
    assert menus[-1].count("1) Show my reservations") == 1
    show_mine.assert_called_once_with(AuthToken("tok-123"))


def test_manage_reservations_entry_receives_token():
    manage = MagicMock()
    section = tuple((label, manage if action is app.manage_reservations else action, roles)
                    for label, action, roles in app.ADMIN_SECTION)

    with patch.object(app, "ADMIN_SECTION", section):
        menus = _run(LOGIN + ["8", "", EXIT], {**PROFILE, "roles": ["ADMIN"]})

    assert "8) Manage reservations" in menus[-1]
    manage.assert_called_once_with(AuthToken("tok-123"))


@pytest.mark.parametrize(
    "roles, visible",
    [([], False), (["FM"], False), (["HR"], False), (["ADMIN"], True), (["ADMIN", "FM"], True)],
)
def test_manage_reservations_only_for_admin(roles, visible):
    menus = _run(LOGIN + [EXIT], {**PROFILE, "roles": roles})

    assert menus[-1].count("Manage reservations") == int(visible)
