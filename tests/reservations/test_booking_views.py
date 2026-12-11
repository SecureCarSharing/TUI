import io
from datetime import datetime, timedelta, timezone

import pytest
from rich.console import Console

import booking_views as view
import reservation_views
import ui
import vehicle_api
from domain import Address, AuthToken
from http_client import HTTPError

TOKEN = AuthToken("tok-123")
NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
ADDRESS = {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}
OTHER_ADDRESS = {"street": "Via Po 2", "city": "Torino", "zip_code": "10121"}

ID_PROMPT = "ID of the vehicle to book (empty = back): "
START_PROMPT = "Start the ride now? Billing starts at €0.25/min. (y/N) "
END_PROMPT = "End ride #6 (FIAT Panda (AB123CD))? (y/N) "
DROPOFF_PROMPTS = ["Drop-off street: ", "Drop-off city: ", "Drop-off ZIP code: "]

VEHICLES = [
    {"id": 9, "brand": "Volkswagen", "model": "Golf", "plate": "EF 456 GH", "address": OTHER_ADDRESS},
    {"id": 10, "brand": "Renault", "model": "Clio", "plate": "GH789LM", "address": ADDRESS},
]


def when(moment):
    return moment.astimezone().strftime("%d/%m/%Y %H:%M")


def reservation(id=7, status="RESERVED", vehicle=None, **changes):
    data = {
        "id": id,
        "vehicle": vehicle or {"id": 3, "brand": "FIAT", "model": "Panda", "plate": "AB 123 CD",
                               "address": ADDRESS},
        "status": status,
        "pickup_address": ADDRESS,
        "dropoff_address": None,
        "starts_at": NOW.isoformat() if status == "ACTIVE" else None,
        "ends_at": None,
        "expires_at": (NOW + timedelta(seconds=120)).isoformat() if status == "RESERVED" else None,
        "cents_per_minute": 25,
        "total_cents": None,
        "created_at": NOW.isoformat(),
    }
    if status == "COMPLETED":
        data.update(starts_at=(NOW - timedelta(hours=1)).isoformat(), ends_at=NOW.isoformat(),
                    dropoff_address=OTHER_ADDRESS, total_cents=250)
    return {**data, **changes}


@pytest.fixture
def screen(monkeypatch):
    monkeypatch.setattr(view, "_now", lambda: NOW)
    console = Console(file=io.StringIO(), record=True, width=250)
    for module in (view, reservation_views, ui):
        monkeypatch.setattr(module, "console", console)
    return console


@pytest.fixture
def answer(monkeypatch):
    def install(*answers):
        asked, replies = [], list(answers)

        def read_str(prompt):
            asked.append(prompt)
            return replies.pop(0)

        for module in (view, reservation_views):
            monkeypatch.setattr(module, "read_str", read_str)
        return asked
    return install


@pytest.fixture
def server(monkeypatch):
    class Server:
        def __init__(self):
            self.items, self.vehicles = [], VEHICLES
            self.book_error = self.start_error = self.end_error = None
            self.listed, self.booked, self.started, self.ended = [], [], [], []

        def list_mine(self, token):
            self.listed.append(token)
            if isinstance(self.items, Exception):
                raise self.items
            return self.items

        def list_available(self, token):
            if isinstance(self.vehicles, Exception):
                raise self.vehicles
            return self.vehicles

        def book(self, token, vehicle_id):
            self.booked.append((token, vehicle_id))
            if self.book_error:
                raise self.book_error
            vehicle = next(v for v in self.vehicles if v["id"] == vehicle_id)
            return view.reservation_api.parse_reservation(
                reservation(vehicle=vehicle, pickup_address=vehicle["address"]))

        def start(self, token, reservation_id):
            self.started.append((token, reservation_id))
            if self.start_error:
                raise self.start_error
            return view.reservation_api.parse_reservation(reservation(id=reservation_id, status="ACTIVE"))

        def end(self, token, reservation_id, dropoff_address):
            self.ended.append((token, reservation_id, dropoff_address))
            if self.end_error:
                raise self.end_error
            return view.reservation_api.parse_reservation(
                reservation(id=reservation_id, status="COMPLETED"))

    s = Server()
    monkeypatch.setattr(view.reservation_api, "list_mine", s.list_mine)
    monkeypatch.setattr(vehicle_api, "list_available", s.list_available)
    monkeypatch.setattr(view.booking_api, "book", s.book)
    monkeypatch.setattr(view.booking_api, "start", s.start)
    monkeypatch.setattr(view.reservation_api, "end", s.end)
    return s


def test_book_and_start_later(screen, answer, server):
    asked = answer("9", "n")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert "Available vehicles" in out
    assert "Reservation #7 confirmed." in out
    assert "Reservation #7: Volkswagen Golf (EF456GH), pickup at Via Po 2, 10121 Torino" in out
    assert "Tariff: €0.25/min. Expires in 2:00." in out
    assert "Not started" in out
    assert asked == [ID_PROMPT, START_PROMPT]
    assert server.listed == [TOKEN]
    assert server.booked == [(TOKEN, 9)]
    assert server.started == []


@pytest.mark.parametrize("confirm", ["y", "Y"])
def test_book_and_start_now(screen, answer, server, confirm):
    answer("10", confirm)

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert f"Ride #7 started at {when(NOW)} with FIAT Panda (AB123CD), €0.25/min." in out
    assert server.booked == [(TOKEN, 10)]
    assert server.started == [(TOKEN, 7)]


def test_empty_id_goes_back(screen, answer, server):
    asked = answer("")

    view.book_vehicle(TOKEN)

    assert asked == [ID_PROMPT]
    assert server.booked == []


@pytest.mark.parametrize("raw, message", [
    ("abc", "The vehicle ID must be a whole number."),
    ("1.5", "The vehicle ID must be a whole number."),
    ("3", "Choose one of the vehicles listed above."),
    ("0", "Choose one of the vehicles listed above."),
    ("-9", "Choose one of the vehicles listed above."),
])
def test_wrong_id(screen, answer, server, raw, message):
    answer(raw)

    with pytest.raises(ValueError) as e:
        view.book_vehicle(TOKEN)

    assert str(e.value) == message
    assert server.booked == []


@pytest.mark.parametrize("status, message", [
    (400, "The selected vehicle does not exist."),
    (409, "The vehicle has just been booked, or you already have an open reservation."),
    (401, "Session expired: please log in again."),
    (None, "Richiesta non riuscita"),
])
def test_book_error(screen, answer, server, status, message):
    server.book_error = HTTPError("Richiesta non riuscita", status_code=status)
    asked = answer("9")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert f"Error: {message}" in out
    assert "confirmed" not in out
    assert asked == [ID_PROMPT]
    assert server.started == []


def test_reserved_offers_start_without_listing(screen, answer, server):
    server.items = [reservation(id=5), reservation(id=4, status="COMPLETED")]
    server.vehicles = HTTPError("must not be called")
    asked = answer("y")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert "Reservation #5: FIAT Panda (AB123CD), pickup at Via Roma 1, 20100 Milano" in out
    assert "Available vehicles" not in out
    assert asked == [START_PROMPT]
    assert server.booked == []
    assert server.started == [(TOKEN, 5)]


def test_active_ride_blocks_booking(screen, answer, server):
    server.items = [reservation(id=6, status="ACTIVE")]
    server.vehicles = HTTPError("must not be called")
    asked = answer("n")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert "Your ride #6 with FIAT Panda (AB123CD) is in progress: end it before booking another vehicle." in out
    assert "The ride continues." in out
    assert "Available vehicles" not in out
    assert asked == [END_PROMPT]
    assert server.booked == server.started == server.ended == []


def test_active_ride_can_be_ended(screen, answer, server):
    server.items = [reservation(id=6, status="ACTIVE")]
    server.vehicles = HTTPError("must not be called")
    asked = answer("y", "Via Po 2", "Torino", "10121")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert (f"Ride #6 ended at {when(NOW)}. Total: €2.50. "
            "FIAT Panda (AB123CD) left at Via Po 2, 10121 Torino.") in out
    assert asked == [END_PROMPT, *DROPOFF_PROMPTS]
    assert server.ended == [(TOKEN, 6, Address("Via Po 2", "Torino", "10121"))]
    assert server.booked == server.started == []


def test_end_ride_error_from_booking(screen, answer, server):
    server.items = [reservation(id=6, status="ACTIVE")]
    server.end_error = HTTPError("Richiesta non riuscita", status_code=409)
    answer("y", "Via Po 2", "Torino", "10121")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert "Error: This ride is already over or was cancelled." in out
    assert "ended at" not in out
    assert server.booked == []


@pytest.mark.parametrize("items", [
    [reservation(expires_at=NOW.isoformat())],
    [reservation(status="COMPLETED")],
    [{"id": 1}, "garbage", reservation(status="PAID")],
])
def test_closed_or_invalid_reservations_are_ignored(screen, answer, server, items):
    server.items = items
    asked = answer("")

    view.book_vehicle(TOKEN)

    assert "Available vehicles" in screen.export_text()
    assert asked == [ID_PROMPT]


@pytest.mark.parametrize("status, message", [
    (401, "Session expired: please log in again."),
    (400, "Richiesta non riuscita"),
    (None, "Richiesta non riuscita"),
])
def test_reservations_load_error(screen, answer, server, status, message):
    server.items = HTTPError("Richiesta non riuscita", status_code=status)
    asked = answer()

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert f"Error: Could not load reservations: {message}" in out
    assert "Available vehicles" not in out
    assert asked == []


def test_vehicles_load_error(screen, answer, server):
    server.vehicles = HTTPError("Richiesta non riuscita", status_code=401)
    asked = answer()

    view.book_vehicle(TOKEN)

    assert "Error: Could not load vehicles: Session expired: please log in again." in screen.export_text()
    assert asked == []


def test_no_vehicles(screen, answer, server):
    server.vehicles = []
    asked = answer()

    view.book_vehicle(TOKEN)

    assert "No vehicles available right now." in screen.export_text()
    assert asked == []


@pytest.mark.parametrize("status, message", [
    (409, "The reservation has expired or has already been started."),
    (404, "Reservation not found."),
    (401, "Session expired: please log in again."),
    (None, "Richiesta non riuscita"),
])
def test_start_error(screen, answer, server, status, message):
    server.items = [reservation(id=5)]
    server.start_error = HTTPError("Richiesta non riuscita", status_code=status)
    answer("y")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert f"Error: {message}" in out
    assert "started at" not in out
    assert server.started == [(TOKEN, 5)]


def test_start_rejected_right_after_booking(screen, answer, server):
    server.start_error = HTTPError("Richiesta non riuscita", status_code=409)
    answer("9", "y")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert "Reservation #7 confirmed." in out
    assert "Error: The reservation has expired or has already been started." in out
    assert "started at" not in out
    assert server.booked == [(TOKEN, 9)]
    assert server.started == [(TOKEN, 7)]


def test_unexpected_booking_response_points_to_my_reservations(screen, answer, server, monkeypatch):
    monkeypatch.setattr(view.booking_api, "book", lambda token, vehicle_id: view.booking_api._parsed({}))
    asked = answer("9")

    view.book_vehicle(TOKEN)

    out = screen.export_text()
    assert "Error: Unexpected server response: check 'Show my reservations'." in out
    assert "confirmed" not in out
    assert asked == [ID_PROMPT]
    assert server.started == []


def test_now_is_utc():
    assert view._now().utcoffset() == timedelta(0)
