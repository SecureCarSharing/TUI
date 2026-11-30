import re

import pytest

from validation import pattern

PLATE = r"[A-Z]{2}\d{3}[A-Z]{2}"


@pytest.mark.parametrize("value", ["AB125AA", "ZZ999ZZ"])
def test_accepts_full_match(value):
    assert pattern(PLATE)(value) is True


@pytest.mark.parametrize("value", [
    "",
    "ab125aa",
    "AB125A",
    "AB125AAX",
    "XAB125AA",
    " AB125AA",
    "AB125AA\n",
])
def test_rejects_wrong_or_partial_match(value):
    assert pattern(PLATE)(value) is False


def test_empty_string_accepted_if_regex_allows_it():
    assert pattern(r"[a-z]*")("") is True


def test_name_describes_regex():
    assert pattern(PLATE).__name__ == f"pattern({PLATE})"


def test_invalid_regex_fails_immediately():
    with pytest.raises(re.error):
        pattern(r"[A-Z")


def test_non_string_value_raises():
    with pytest.raises(TypeError):
        pattern(PLATE)(None)


def test_validators_are_independent():
    digits = pattern(r"\d+")
    letters = pattern(r"[a-z]+")

    assert digits("123") and not digits("abc")
    assert letters("abc") and not letters("123")