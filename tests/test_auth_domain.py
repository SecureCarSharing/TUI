from dataclasses import FrozenInstanceError

import pytest
from valid8 import ValidationError

from domain import (
    AuthToken,
    Email,
    LoginPassword,
    Password,
    PersonName,
    PhoneNumber,
    Role,
    UserProfile,
)


class TestAuthDomainPrimitives:
    @pytest.mark.parametrize(
        "value",
        ["a@b.it", "mario.rossi@studenti.unical.it", f"{'a' * 88}@example.com"],
    )
    def test_valid_email(self, value):
        email = Email(value)
        assert str(email) == value

    @pytest.mark.parametrize(
        "value,exc_type",
        [
            (123, TypeError),
            ("a@b.c", ValueError),
            ("Mario@example.com", ValueError),
            (" mario@example.com", ValueError),
            ("<script>@example.com", ValueError),
        ],
    )
    def test_invalid_email(self, value, exc_type):
        with pytest.raises(exc_type) as exc_info:
            Email(value)
        if isinstance(value, str) and len(value) > 3:
            assert value not in str(exc_info.value)

    @pytest.mark.parametrize(
        "raw,expected",
        [("Mario", "Mario"), ("  D'Angelo  ", "D'Angelo"), ("De Luca", "De Luca")],
    )
    def test_valid_person_name(self, raw, expected):
        assert str(PersonName(raw)) == expected

    @pytest.mark.parametrize(
        "value,exc_type",
        [(42, TypeError), ("A", ValueError), ("mario", ValueError), ("Mario123", ValueError)],
    )
    def test_invalid_person_name(self, value, exc_type):
        with pytest.raises(exc_type):
            PersonName(value)

    @pytest.mark.parametrize(
        "value",
        ["3331234567", "0984123456", "+393331234567", "+390984123456"],
    )
    def test_valid_italian_phone(self, value):
        assert str(PhoneNumber(value)) == value

    @pytest.mark.parametrize(
        "value,exc_type",
        [
            (12345678, TypeError),
            ("1234567", ValueError),
            ("+441234567890", ValueError),
            ("333 1234567", ValueError),
            ("3001234567", ValueError),
        ],
    )
    def test_invalid_phone(self, value, exc_type):
        with pytest.raises(exc_type):
            PhoneNumber(value)

    def test_password_validation_and_masking(self):
        pwd = Password("Sicura2026!@#")
        assert pwd.value == "Sicura2026!@#"
        assert str(pwd) == "*****"
        assert "Sicura2026!@#" not in repr(pwd)

        with pytest.raises(FrozenInstanceError):
            pwd.value = "Other2026!@#"

        for bad, exc_type in [
            (None, TypeError),
            ("Short1!", ValueError),
            ("Valid1! space", ValueError),
            ("NoSpecial12345", ValueError),
        ]:
            with pytest.raises(exc_type):
                Password(bad)

    def test_login_password_validation_and_masking(self):
        pwd = LoginPassword("Sicura2026!@#")
        assert str(pwd) == "*****"
        assert "Sicura2026!@#" not in repr(pwd)
        with pytest.raises(TypeError):
            LoginPassword(123)
        with pytest.raises(ValueError):
            LoginPassword("")
        with pytest.raises(ValueError):
            LoginPassword("a" * 65)

    def test_auth_token_masking_and_header(self):
        token = AuthToken("abc123token")
        assert token.authorization_header() == {"Authorization": "Token abc123token"}
        assert str(token) == "*****"
        assert "abc123token" not in repr(token)
        with pytest.raises(ValidationError):
            AuthToken("   ")

    def test_user_profile(self):
        profile = UserProfile(
            name=PersonName("Mario"),
            surname=PersonName("Rossi"),
            email=Email("mario.rossi@example.com"),
            phone=PhoneNumber("3331234567"),
        )
        assert str(profile) == "Mario Rossi (mario.rossi@example.com)"


class TestRoles:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            (["ADMIN"], {Role.ADMIN}),
            (["HR", "FM"], {Role.HR, Role.FM}),
            (["FM", "FM"], {Role.FM}),
            (["fm", "SUPERUSER", 1, None], set()),
            ([], set()),
            ("ADMIN", set()),
            (None, set()),
            ({"ADMIN": True}, set()),
        ],
    )
    def test_parse_all(self, raw, expected):
        assert Role.parse_all(raw) == frozenset(expected)

    def test_user_profile_roles_default_empty(self):
        profile = UserProfile(
            name=PersonName("Mario"),
            surname=PersonName("Rossi"),
            email=Email("mario.rossi@example.com"),
        )
        assert profile.roles == frozenset()

    @pytest.mark.parametrize("roles", [{"ADMIN"}, frozenset({"ADMIN"}), ["FM"]])
    def test_user_profile_rejects_invalid_roles(self, roles):
        with pytest.raises(ValidationError):
            UserProfile(
                name=PersonName("Mario"),
                surname=PersonName("Rossi"),
                email=Email("mario.rossi@example.com"),
                roles=roles,
            )
