import io
from datetime import datetime, timedelta, timezone

import pytest
from rich.console import Console

import reservation_views as view
import ui
from domain import Address, AuthToken
from http_client import HTTPError

TOKEN = AuthToken("tok-123")
NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
ADDRESS = {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}
OTHER_ADDRESS = {"street": "Via Po 2", "city": "Torino", "zip_code": "10121"}

CHANGE, CANCEL, BACK = 0, 1, 2
END, RIDE_BACK = 0, 1
MENU_PROMPT = "[bold cyan]Enter your choice:[/] "
VEHICLE_PROMPT = "ID of the new vehicle: "
CANCEL_PROMPT = "Cancel reservation #7 (FIAT Panda (AB123CD))? (y/N) "
END_PROMPT = "End ride #7 (FIAT Panda (AB123CD))? (y/N) "
DROPOFF_PROMPTS = ["Drop-off street: ", "Drop-off city: ", "Drop-off ZIP code: "]
DROPOFF = ["Via Po 2", "Torino", "10121"]

VEHICLES = [
    {"id": 9, "brand": "Volkswagen", "model": "Golf", "plate": "EF 456 GH", "address": OTHER_ADDRESS},
    {"id": 10, "brand": "Renault", "model": "Clio", "plate": "GH789LM", "address": ADDRESS},
]


def when(moment):
    return moment.astimezone().strftime("%d/%m/%Y %H:%M")


def reservation(id=7, status="RESERVED", **changes):
    data = {
        "id": id,
        "vehicle": {"id": 3, "brand": "FIAT", "model": "Panda", "plate": "AB 123 CD", "address": ADDRESS},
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
        data.update(starts_at=(NOW - timedelta(hours=1)).isoformat(),
                    ends_at=(NOW - timedelta(minutes=50)).isoformat(),
                    dropoff_address=OTHER_ADDRESS, total_cents=250)
    if status == "CANCELLED":
        data["ends_at"] = (NOW - timedelta(seconds=10)).isoformat()
    return {**data, **changes}


@pytest.fixture
def clock(monkeypatch):
    now = [NOW]
    monkeypatch.setattr(view, "_now", lambda: now[0])
    return now


@pytest.fixture
def screen(monkeypatch, clock):
    console = Console(file=io.StringIO(), record=True, width=250)
    monkeypatch.setattr(view, "console", console)
    monkeypatch.setattr(ui, "console", console)
    return console


@pytest.fixture
def answer(monkeypatch):
    def install(choice=None, picked=None, confirm=None):
        asked = []

        def read_int(prompt):
            asked.append(prompt)
            return choice

        def read_id(prompt):
            asked.append(prompt)
            return picked

        replies = list(confirm) if isinstance(confirm, list) else None

        def read_str(prompt):
            asked.append(prompt)
            return confirm if replies is None else replies.pop(0)

        monkeypatch.setattr(view, "read_int", read_int)
        monkeypatch.setattr(view, "read_id", read_id)
        monkeypatch.setattr(view, "read_str", read_str)
        return asked
    return install


@pytest.fixture
def server(monkeypatch):
    class Server:
        def __init__(self):
            self.items, self.vehicles, self.error = [], VEHICLES, None
            self.listed, self.changed, self.cancelled, self.ended = [], [], [], []

        def list_mine(self, token):
            self.listed.append(token)
            if isinstance(self.items, Exception):
                raise self.items
            return self.items

        def list_available(self, token):
            if isinstance(self.vehicles, Exception):
                raise self.vehicles
            return self.vehicles

        def change_vehicle(self, token, reservation_id, vehicle_id):
            self.changed.append((token, reservation_id, vehicle_id))
            if self.error:
                raise self.error
            item = next(i for i in self.items if i["id"] == reservation_id)
            vehicle = next(v for v in self.vehicles if v["id"] == vehicle_id)
            return view.reservation_api.parse_reservation(
                {**item, "vehicle": vehicle, "pickup_address": vehicle["address"]})

        def cancel(self, token, reservation_id):
            self.cancelled.append((token, reservation_id))
            if self.error:
                raise self.error
            item = next(i for i in self.items if i["id"] == reservation_id)
            return view.reservation_api.parse_reservation(
                {**item, "status": "CANCELLED", "expires_at": None, "ends_at": NOW.isoformat()})

        def end(self, token, reservation_id, dropoff_address):
            self.ended.append((token, reservation_id, dropoff_address))
            if self.error:
                raise self.error
            item = next(i for i in self.items if i["id"] == reservation_id)
            return view.reservation_api.parse_reservation(
                {**item, "status": "COMPLETED", "ends_at": NOW.isoformat(), "total_cents": 250,
                 "dropoff_address": OTHER_ADDRESS})

    fake = Server()
    monkeypatch.setattr(view.reservation_api, "list_mine", fake.list_mine)
    monkeypatch.setattr(view.reservation_api, "change_vehicle", fake.change_vehicle)
    monkeypatch.setattr(view.reservation_api, "cancel", fake.cancel)
    monkeypatch.setattr(view.reservation_api, "end", fake.end)
    monkeypatch.setattr(view.vehicle_api, "list_available", fake.list_available)
    return fake


def test_list_passes_token(screen, answer, server):
    answer()

    view.show_my_reservations(TOKEN)
    assert server.listed == [TOKEN]


def test_list_empty(screen, answer, server):
    asked = answer()

    view.show_my_reservations(TOKEN)

    assert "You have no reservations yet." in screen.export_text()
    assert asked == []


def test_list_reserved(screen, answer, server):
    server.items = [reservation()]
    answer(choice=BACK)

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "My reservations" in out
    assert "FIAT Panda (AB123CD)" in out
    assert "Reserved (expires in 1:30)" in out
    assert "Via Roma 1, 20100 Milano" in out
    assert "€0.25/min" in out
    assert when(NOW - timedelta(seconds=30)) in out
    assert "1 reservation(s)" in out
    assert "User" not in out


def test_list_ride_in_progress(screen, answer, server):
    server.items = [reservation(status="ACTIVE")]
    asked = answer(choice=RIDE_BACK)

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "In progress" in out
    assert "expires in" not in out
    assert f"{when(NOW - timedelta(minutes=10))} → -" in out
    assert "€0.25/min" in out
    assert asked == [MENU_PROMPT]


def test_list_completed(screen, answer, server):
    server.items = [reservation(status="COMPLETED")]
    asked = answer()

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "Completed" in out
    assert "€2.50" in out
    assert "/min" not in out
    assert "Via Po 2, 10121 Torino" in out
    assert f"{when(NOW - timedelta(hours=1))} → {when(NOW - timedelta(minutes=50))}" in out
    assert asked == []


def test_list_cancelled(screen, answer, server):
    server.items = [reservation(status="CANCELLED")]
    asked = answer()

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "Cancelled" in out
    assert "€" not in out
    assert asked == []


def test_list_many(screen, answer, server):
    server.items = [reservation(id=9), reservation(id=8, status="COMPLETED"), reservation(id=7, status="CANCELLED")]
    answer(choice=BACK)

    view.show_my_reservations(TOKEN)
    assert "3 reservation(s)" in screen.export_text()


def test_expired_reservation_has_no_menu(screen, answer, server, clock):
    server.items = [reservation()]
    clock[0] = NOW + timedelta(seconds=90)
    asked = answer()

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "Reserved" in out
    assert "expires in" not in out
    assert asked == []


def test_countdown_rounds_up(screen, answer, server, clock):
    server.items = [reservation()]
    clock[0] = NOW + timedelta(seconds=89, milliseconds=500)
    answer(choice=BACK)

    view.show_my_reservations(TOKEN)
    assert "expires in 0:01" in screen.export_text()


def test_menu_for_current_reservation(screen, answer, server):
    server.items = [reservation(id=9), reservation(id=8, status="COMPLETED")]
    asked = answer(choice=BACK)

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "Reservation #9: what do you want to do?" in out
    assert "0) Change vehicle" in out
    assert "1) Cancel reservation" in out
    assert "2) Back" in out
    assert asked == [MENU_PROMPT]
    assert server.changed == server.cancelled == []


@pytest.mark.parametrize("status, message", [
    (401, "Session expired: please log in again."),
    (None, "Richiesta non riuscita"),
])
def test_list_error(screen, answer, server, status, message):
    server.items = HTTPError("Richiesta non riuscita", status_code=status)
    asked = answer()

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert f"Could not load reservations: {message}" in out
    assert "You have no reservations yet." not in out
    assert asked == []


def test_list_skips_invalid_items(screen, answer, server):
    server.items = [reservation(id=8, status="COMPLETED"), {**reservation(id=5), "status": "LOST"}, "garbage"]
    answer()

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "1 reservation(s)" in out
    assert "Skipped reservation #5:" in out
    assert "Skipped reservation #?:" in out


def test_list_only_invalid_items(screen, answer, server):
    server.items = [{**reservation(), "vehicle": None}]
    asked = answer()

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "Skipped reservation #7:" in out
    assert "You have no reservations yet." not in out
    assert "My reservations" not in out
    assert asked == []


def test_change_vehicle(screen, answer, server):
    server.items = [reservation()]
    asked = answer(choice=CHANGE, picked=9)

    view.show_my_reservations(TOKEN)

    assert server.changed == [(TOKEN, 7, 9)]
    assert asked == [MENU_PROMPT, VEHICLE_PROMPT]
    out = screen.export_text()
    assert "Available vehicles" in out
    assert "Volkswagen" in out and "Renault" in out
    assert "Time left: 1:30" in out
    assert "the expiry does not change" in out
    assert "Reservation #7 updated: Volkswagen Golf (EF456GH), pickup at Via Po 2, 10121 Torino" in out


def test_change_vehicle_not_listed(screen, answer, server):
    server.items = [reservation()]
    answer(choice=CHANGE, picked=3)

    view.show_my_reservations(TOKEN)

    assert server.changed == []
    assert "Choose one of the vehicles listed above." in screen.export_text()


def test_change_vehicle_none_available(screen, answer, server):
    server.items = [reservation()]
    server.vehicles = []
    asked = answer(choice=CHANGE)

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "No other vehicle is available right now." in out
    assert "Available vehicles" not in out
    assert VEHICLE_PROMPT not in asked
    assert server.changed == []


def test_change_vehicle_skips_invalid_vehicles(screen, answer, server):
    server.items = [reservation()]
    server.vehicles = [{**VEHICLES[0], "plate": "XX"}, {k: v for k, v in VEHICLES[1].items() if k != "id"}]
    asked = answer(choice=CHANGE)

    view.show_my_reservations(TOKEN)

    assert "No other vehicle is available right now." in screen.export_text()
    assert VEHICLE_PROMPT not in asked


def test_change_vehicle_list_error(screen, answer, server):
    server.items = [reservation()]
    server.vehicles = HTTPError("Richiesta non riuscita", status_code=401)
    asked = answer(choice=CHANGE)

    view.show_my_reservations(TOKEN)

    assert "Could not load vehicles: Session expired: please log in again." in screen.export_text()
    assert VEHICLE_PROMPT not in asked
    assert server.changed == []


def test_change_to_busy_vehicle(screen, answer, server):
    server.items = [reservation()]
    server.error = HTTPError("Richiesta non riuscita", status_code=409)
    answer(choice=CHANGE, picked=9)

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "The vehicle is no longer available: choose another one." in out
    assert "updated" not in out


def test_change_vehicle_after_expiry(screen, answer, server, clock, monkeypatch):
    server.items = [reservation()]
    server.error = HTTPError("Richiesta non riuscita", status_code=409)
    answer(choice=CHANGE)

    def slow_user(prompt):
        clock[0] = NOW + timedelta(minutes=2)
        return 9

    monkeypatch.setattr(view, "read_id", slow_user)

    view.show_my_reservations(TOKEN)

    assert server.changed == [(TOKEN, 7, 9)]
    assert "The reservation has expired and can no longer be changed." in screen.export_text()


@pytest.mark.parametrize("status, message", [
    (404, "Reservation not found."),
    (401, "Session expired: please log in again."),
    (500, "Errore del server"),
])
def test_change_vehicle_other_errors(screen, answer, server, status, message):
    server.items = [reservation()]
    server.error = HTTPError("Errore del server", status_code=status)
    answer(choice=CHANGE, picked=9)

    view.show_my_reservations(TOKEN)
    assert f"Error: {message}" in screen.export_text()


@pytest.mark.parametrize("confirm", ["y", "Y"])
def test_cancel(screen, answer, server, confirm):
    server.items = [reservation()]
    asked = answer(choice=CANCEL, confirm=confirm)

    view.show_my_reservations(TOKEN)

    assert server.cancelled == [(TOKEN, 7)]
    assert asked == [MENU_PROMPT, CANCEL_PROMPT]
    assert "Reservation #7 cancelled." in screen.export_text()


@pytest.mark.parametrize("confirm", ["", "n", "no", "yes", "s"])
def test_cancel_declined(screen, answer, server, confirm):
    server.items = [reservation()]
    answer(choice=CANCEL, confirm=confirm)

    view.show_my_reservations(TOKEN)

    assert server.cancelled == []
    assert "The reservation was kept." in screen.export_text()


@pytest.mark.parametrize("status, message", [
    (409, "This reservation can no longer be cancelled."),
    (404, "Reservation not found."),
    (401, "Session expired: please log in again."),
])
def test_cancel_error(screen, answer, server, status, message):
    server.items = [reservation()]
    server.error = HTTPError("Richiesta non riuscita", status_code=status)
    answer(choice=CANCEL, confirm="y")

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert f"Error: {message}" in out
    assert "Reservation #7 cancelled." not in out


def test_back(screen, answer, server):
    server.items = [reservation()]
    answer(choice=BACK)

    view.show_my_reservations(TOKEN)
    assert server.changed == server.cancelled == []


@pytest.mark.parametrize("choice", [3, -1])
def test_invalid_choice(screen, answer, server, choice):
    server.items = [reservation()]
    answer(choice=choice)

    with pytest.raises(ValueError):
        view.show_my_reservations(TOKEN)
    assert server.changed == server.cancelled == []


def test_menu_for_ride_in_progress(screen, answer, server):
    server.items = [reservation(status="ACTIVE"), reservation(id=8, status="COMPLETED")]
    asked = answer(choice=RIDE_BACK)

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert "Ride #7: what do you want to do?" in out
    assert "0) End ride" in out
    assert "1) Back" in out
    assert "Change vehicle" not in out and "Cancel reservation" not in out
    assert asked == [MENU_PROMPT]
    assert server.ended == []


@pytest.mark.parametrize("confirm", ["y", "Y"])
def test_end_ride(screen, answer, server, confirm):
    server.items = [reservation(status="ACTIVE")]
    asked = answer(choice=END, confirm=[confirm, *DROPOFF])

    view.show_my_reservations(TOKEN)

    assert server.ended == [(TOKEN, 7, Address("Via Po 2", "Torino", "10121"))]
    assert asked == [MENU_PROMPT, END_PROMPT, *DROPOFF_PROMPTS]
    out = screen.export_text()
    assert "Where are you leaving the vehicle?" in out
    assert (f"Ride #7 ended at {when(NOW)}. Total: €2.50. "
            "FIAT Panda (AB123CD) left at Via Po 2, 10121 Torino.") in out


@pytest.mark.parametrize("confirm", ["", "n", "yes"])
def test_end_ride_declined(screen, answer, server, confirm):
    server.items = [reservation(status="ACTIVE")]
    asked = answer(choice=END, confirm=[confirm])

    view.show_my_reservations(TOKEN)

    assert server.ended == []
    assert asked == [MENU_PROMPT, END_PROMPT]
    assert "The ride continues." in screen.export_text()


@pytest.mark.parametrize("dropoff, message", [
    (["", "Torino", "10121"], "Street and city are required"),
    (["Via Po 2", "  ", "10121"], "Street and city are required"),
    (["Via Po 2", "Torino", "1012"], "Invalid ZIP code"),
])
def test_end_ride_invalid_dropoff(screen, answer, server, dropoff, message):
    server.items = [reservation(status="ACTIVE")]
    answer(choice=END, confirm=["y", *dropoff])

    with pytest.raises(ValueError, match=message):
        view.show_my_reservations(TOKEN)
    assert server.ended == []


@pytest.mark.parametrize("status, message", [
    (400, "The server rejected the drop-off address."),
    (409, "This ride is already over or was cancelled."),
    (404, "Reservation not found."),
    (401, "Session expired: please log in again."),
    (None, "Richiesta non riuscita"),
])
def test_end_ride_error(screen, answer, server, status, message):
    server.items = [reservation(status="ACTIVE")]
    server.error = HTTPError("Richiesta non riuscita", status_code=status)
    answer(choice=END, confirm=["y", *DROPOFF])

    view.show_my_reservations(TOKEN)

    out = screen.export_text()
    assert f"Error: {message}" in out
    assert "ended at" not in out
    assert len(server.ended) == 1


@pytest.mark.parametrize("choice", [2, -1])
def test_invalid_ride_choice(screen, answer, server, choice):
    server.items = [reservation(status="ACTIVE")]
    answer(choice=choice)

    with pytest.raises(ValueError):
        view.show_my_reservations(TOKEN)
    assert server.ended == []
