import io
from datetime import date, datetime, timedelta, timezone

import pytest
from rich.console import Console

import reservation_views as view
import ui
from domain import AuthToken, ReservationFilters, ReservationStatus
from http_client import HTTPError
import time_machine
from datetime import datetime, timezone


TOKEN = AuthToken("tok-123")
NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
ADDRESS = {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}

NO_FILTERS = {
    "User (name, surname or email): ": "",
    "Vehicle (plate, brand or model): ": "",
    "Status (reserved, active, completed, cancelled): ": "",
    "Booked from (dd/mm/yyyy): ": "",
    "Booked until (dd/mm/yyyy): ": "",
}

VEHICLE_PROMPT = "ID of the new vehicle (empty = keep the current one): "


def _tariff_prompt(cents):
    return f"New tariff in cents per minute (now {cents}, empty = keep it): "


def _cancel_prompt(reservation_id):
    return f"Cancel reservation #{reservation_id} (Fiat Panda (AB123CD))? (y/N) "


def reservation(id=7, status="RESERVED", **changes):
    data = {
        "id": id,
        "user": {"id": 4, "email": "mario.rossi@example.com", "name": "Mario", "surname": "Rossi"},
        "vehicle": {"id": 3, "brand": "Fiat", "model": "Panda", "plate": "AB123CD", "address": ADDRESS},
        "status": status,
        "pickup_address": ADDRESS,
        "dropoff_address": None,
        "starts_at": None,
        "ends_at": None,
        "expires_at": (NOW + timedelta(seconds=90)).isoformat() if status == "RESERVED" else None,
        "cents_per_minute": 25,
        "total_cents": None,
        "created_at": (NOW - timedelta(seconds=30)).isoformat(),
    }
    if status == "ACTIVE":
        data["starts_at"] = (NOW - timedelta(minutes=10)).isoformat()
    if status == "COMPLETED":
        data.update(starts_at=(NOW - timedelta(hours=1)).isoformat(), ends_at=(NOW - timedelta(minutes=50)).isoformat(),
                    dropoff_address=ADDRESS, total_cents=250)
    return {**data, **changes}


VEHICLES = [{"id": 9, "brand": "Volkswagen", "model": "Golf", "plate": "EF456GH",
             "address": {"street": "Via Po 2", "city": "Torino", "zip_code": "10121"}}]


@pytest.fixture
def screen(monkeypatch):
    console = Console(file=io.StringIO(), record=True, width=250)
    monkeypatch.setattr(view, "console", console)
    monkeypatch.setattr(ui, "console", console)
    monkeypatch.setattr(view, "_now", lambda: NOW)
    return console


@pytest.fixture
def answer(monkeypatch):
    def install(answers=None, choice=None, picked=None):
        answers = {**NO_FILTERS, **(answers or {})}
        asked = []

        def read_str(prompt):
            asked.append(prompt)
            return answers[prompt]

        monkeypatch.setattr(view, "read_str", read_str)
        monkeypatch.setattr(view, "read_int", lambda prompt: choice)
        monkeypatch.setattr(view, "read_id", lambda prompt: picked)
        return asked
    return install


@pytest.fixture
def server(monkeypatch):
    class Server:
        def __init__(self):
            self.listed, self.updated, self.cancelled = [], [], []
            self.items, self.vehicles, self.error = [], VEHICLES, None

        def list_all(self, token, filters):
            self.listed.append((token, filters))
            return self.items

        def admin_update(self, token, reservation_id, changes):
            self.updated.append((reservation_id, changes))
            if self.error:
                raise self.error
            item = next(i for i in self.items if i["id"] == reservation_id)
            new = {**item, "cents_per_minute": changes.get("cents_per_minute", item["cents_per_minute"])}
            if "vehicle" in changes:
                new["vehicle"] = VEHICLES[0]
                new["pickup_address"] = VEHICLES[0]["address"]
            return view.reservation_api.parse_reservation(new)

        def admin_cancel(self, token, reservation_id):
            self.cancelled.append(reservation_id)
            if self.error:
                raise self.error
            item = next(i for i in self.items if i["id"] == reservation_id)
            return view.reservation_api.parse_reservation({**item, "status": "CANCELLED", "expires_at": None,
                                                           "ends_at": NOW.isoformat()})

    fake = Server()
    monkeypatch.setattr(view.reservation_api, "list_all", fake.list_all)
    monkeypatch.setattr(view.reservation_api, "admin_update", fake.admin_update)
    monkeypatch.setattr(view.reservation_api, "admin_cancel", fake.admin_cancel)
    monkeypatch.setattr(view.vehicle_api, "list_available", lambda token: fake.vehicles)
    return fake


def test_read_filters(answer):
    answer({
        "User (name, surname or email): ": "Mario Rossi",
        "Vehicle (plate, brand or model): ": "AB 123",
        "Status (reserved, active, completed, cancelled): ": "active",
        "Booked from (dd/mm/yyyy): ": "01/12/2026",
        "Booked until (dd/mm/yyyy): ": "07/12/2026",
    })

    assert view.read_filters() == ReservationFilters(
        user="Mario Rossi", vehicle="AB 123", status=ReservationStatus.ACTIVE,
        date_from=date(2026, 12, 1), date_to=date(2026, 12, 7))


def test_read_filters_empty(answer):
    answer()
    assert view.read_filters().is_empty()


@time_machine.travel(datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc), tick=False)
def test_now_congelato():
    assert view._now() == datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)

@pytest.mark.parametrize("prompt, value", [
    ("Status (reserved, active, completed, cancelled): ", "lost"),
    ("Booked from (dd/mm/yyyy): ", "2026-12-01"),
    ("Booked until (dd/mm/yyyy): ", "31/02/2026"),
])
def test_read_filters_invalid(answer, prompt, value):
    answer({prompt: value})
    with pytest.raises(ValueError):
        view.read_filters()


def test_list_shows_users(screen, answer, server):
    server.items = [reservation(status="COMPLETED")]
    answer({"User (name, surname or email): ": "rossi"})

    view.manage_reservations(TOKEN)

    out = screen.export_text()
    assert "All reservations" in out
    assert "Mario Rossi" in out
    assert "mario.rossi@example.com" in out
    assert "€2.50" in out
    assert "None of these reservations can be changed" in out
    assert server.listed == [(TOKEN, ReservationFilters(user="rossi"))]


@pytest.mark.parametrize("filters, message", [
    ({}, "There are no reservations yet."),
    ({"User (name, surname or email): ": "nobody"}, "No reservation matches the filters."),
])
def test_list_empty(screen, answer, server, filters, message):
    answer(filters)

    view.manage_reservations(TOKEN)
    assert message in screen.export_text()


def test_list_forbidden(screen, answer, monkeypatch):
    answer()

    def forbidden(token, filters):
        raise HTTPError("Richiesta non riuscita", status_code=403)

    monkeypatch.setattr(view.reservation_api, "list_all", forbidden)

    view.manage_reservations(TOKEN)
    assert "Admin privileges required." in screen.export_text()


def test_edit_vehicle_and_tariff(screen, answer, server):
    server.items = [reservation()]
    answer({VEHICLE_PROMPT: "9", _tariff_prompt(25): "10"}, choice=0, picked=7)

    view.manage_reservations(TOKEN)

    assert server.updated == [(7, {"vehicle": 9, "cents_per_minute": 10})]
    out = screen.export_text()
    assert "Available vehicles" in out
    assert "Reservation #7 updated:" in out
    assert "€0.10/min" in out


def test_edit_ride_in_progress_changes_only_tariff(screen, answer, server):
    server.items = [reservation(status="ACTIVE")]
    asked = answer({_tariff_prompt(25): "30"}, choice=0, picked=7)

    view.manage_reservations(TOKEN)

    assert server.updated == [(7, {"cents_per_minute": 30})]
    assert VEHICLE_PROMPT not in asked
    assert "the vehicle cannot change" in screen.export_text()


def test_edit_nothing_to_change(screen, answer, server):
    server.items = [reservation()]
    answer({VEHICLE_PROMPT: "", _tariff_prompt(25): "25"}, choice=0, picked=7)

    view.manage_reservations(TOKEN)

    assert server.updated == []
    assert "Nothing to change." in screen.export_text()


def test_edit_when_no_vehicle_is_free(screen, answer, server):
    server.items = [reservation()]
    server.vehicles = []
    asked = answer({_tariff_prompt(25): "20"}, choice=0, picked=7)

    view.manage_reservations(TOKEN)

    assert VEHICLE_PROMPT not in asked
    assert server.updated == [(7, {"cents_per_minute": 20})]


@pytest.mark.parametrize("answers", [
    {VEHICLE_PROMPT: "8"},
    {VEHICLE_PROMPT: "golf"},
    {VEHICLE_PROMPT: "", _tariff_prompt(25): "100"},
    {VEHICLE_PROMPT: "", _tariff_prompt(25): "0,25"},
])
def test_edit_invalid_input(screen, answer, server, answers):
    server.items = [reservation()]
    answer(answers, choice=0, picked=7)

    with pytest.raises(ValueError):
        view.manage_reservations(TOKEN)
    assert server.updated == []


@pytest.mark.parametrize("picked", [8, 6])
def test_edit_only_open_reservations(screen, answer, server, picked):
    server.items = [reservation(), reservation(id=6, status="COMPLETED")]
    answer(choice=0, picked=picked)

    view.manage_reservations(TOKEN)

    assert server.updated == []
    assert "Choose, from the table above" in screen.export_text()


def test_edit_conflict(screen, answer, server):
    server.items = [reservation()]
    server.error = HTTPError("Richiesta non riuscita", status_code=409)
    answer({VEHICLE_PROMPT: "9", _tariff_prompt(25): ""}, choice=0, picked=7)

    view.manage_reservations(TOKEN)

    assert "The vehicle is no longer available" in screen.export_text()


def test_cancel_reserved(screen, answer, server):
    server.items = [reservation()]
    answer({_cancel_prompt(7): "y"}, choice=1, picked=7)

    view.manage_reservations(TOKEN)

    assert server.cancelled == [7]
    assert "Reservation #7 cancelled." in screen.export_text()


def test_cancel_ride_in_progress_warns(screen, answer, server):
    server.items = [reservation(status="ACTIVE")]
    answer({_cancel_prompt(7): "Y"}, choice=1, picked=7)

    view.manage_reservations(TOKEN)

    out = screen.export_text()
    assert "The ride of Mario Rossi <mario.rossi@example.com> is in progress" in out
    assert "nothing will be charged" in out
    assert server.cancelled == [7]


def test_cancel_declined(screen, answer, server):
    server.items = [reservation()]
    answer({_cancel_prompt(7): ""}, choice=1, picked=7)

    view.manage_reservations(TOKEN)

    assert server.cancelled == []
    assert "The reservation was kept." in screen.export_text()


def test_cancel_conflict(screen, answer, server):
    server.items = [reservation()]
    server.error = HTTPError("Richiesta non riuscita", status_code=409)
    answer({_cancel_prompt(7): "y"}, choice=1, picked=7)

    view.manage_reservations(TOKEN)

    assert "already over, cancelled or expired" in screen.export_text()


def test_back(screen, answer, server):
    server.items = [reservation()]
    answer(choice=2)

    view.manage_reservations(TOKEN)

    assert server.updated == server.cancelled == []


@pytest.mark.parametrize("picked", [8, 6])
def test_cancel_only_open_reservations(screen, answer, server, picked):
    server.items = [reservation(), reservation(id=6, status="CANCELLED", ends_at=NOW.isoformat())]
    asked = answer(choice=1, picked=picked)

    view.manage_reservations(TOKEN)

    assert server.cancelled == []
    assert "Choose, from the table above" in screen.export_text()
    assert _cancel_prompt(7) not in asked


@pytest.mark.parametrize("choice", [0, 1])
def test_pick_reservation_expired_meanwhile(screen, answer, server, monkeypatch, choice):
    server.items = [reservation()]
    asked = answer(choice=choice)

    def slow_admin(prompt):
        monkeypatch.setattr(view, "_now", lambda: NOW + timedelta(minutes=2))
        return 7

    monkeypatch.setattr(view, "read_id", slow_admin)

    view.manage_reservations(TOKEN)

    assert server.updated == server.cancelled == []
    assert "Choose, from the table above" in screen.export_text()
    assert asked == list(NO_FILTERS)


def test_edit_tariff_conflict(screen, answer, server):
    server.items = [reservation(status="ACTIVE")]
    server.error = HTTPError("Richiesta non riuscita", status_code=409)
    answer({_tariff_prompt(25): "10"}, choice=0, picked=7)

    view.manage_reservations(TOKEN)

    out = screen.export_text()
    assert "Error: The reservation can no longer be changed." in out
    assert "vehicle is no longer available" not in out


def test_edit_when_vehicles_cannot_be_loaded(screen, answer, server, monkeypatch):
    server.items = [reservation()]
    asked = answer({_tariff_prompt(25): "20"}, choice=0, picked=7)

    def unavailable(token):
        raise HTTPError("Richiesta non riuscita", status_code=401)

    monkeypatch.setattr(view.vehicle_api, "list_available", unavailable)

    view.manage_reservations(TOKEN)

    out = screen.export_text()
    assert "Could not load vehicles: Session expired: please log in again." in out
    assert "No other vehicle is available" not in out
    assert VEHICLE_PROMPT not in asked
    assert server.updated == [(7, {"cents_per_minute": 20})]


def test_list_marks_only_open_ones_editable(screen, answer, server):
    server.items = [reservation(id=9), reservation(id=8, status="ACTIVE", user=None),
                    reservation(id=6, status="COMPLETED")]
    answer(choice=2)

    view.manage_reservations(TOKEN)

    out = screen.export_text()
    assert "3 reservation(s)" in out
    assert "Reserved (expires in 1:30)" in out
    assert "In progress" in out
    assert "0) Edit a reservation" in out
    assert "1) Cancel a reservation" in out


def test_cancel_ride_without_user_info(screen, answer, server):
    server.items = [reservation(status="ACTIVE", user=None)]
    answer({_cancel_prompt(7): "y"}, choice=1, picked=7)

    view.manage_reservations(TOKEN)

    assert "The ride of the user is in progress" in screen.export_text()
    assert server.cancelled == [7]
