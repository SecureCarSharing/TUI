import pytest
import vehicle_views as view
from rich.console import Console
import io
import ui
from domain import AuthToken
from http_client import HTTPError
from vehicle_api import parse_vehicle

TOKEN = AuthToken("tok-123")

VEHICLE_DATA = {
    "brand": "Tesla",
    "model": "Model Y",
    "plate": "AB125AA",
    "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
}


ANSWERS = {
    "Brand: ": "Tesla",
    "Model: ": "Model Y",
    "Plate: ": "AB125AA",
    "Street: ": "Via Roma 1",
    "City: ": "Milano",
    "ZIP code: ": "20100",
}

@pytest.fixture
def screen(monkeypatch):
    console = Console(file=io.StringIO(), record=True, width=200)
    monkeypatch.setattr(view, "console", console)
    monkeypatch.setattr(ui, "console", console)
    return console

@pytest.fixture
def answer(monkeypatch):
    def _answer(overrides=None):
        answers = {**ANSWERS, **(overrides or {})}
        monkeypatch.setattr(view, "read_str", lambda prompt: answers[prompt])
    return _answer

def _fake_list(monkeypatch, name):
    def install(result):
        calls = []

        def fake(token):
            calls.append(token)
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(view.vehicle_api, name, fake)
        return calls
    return install


@pytest.fixture
def fake_list_available(monkeypatch):
    return _fake_list(monkeypatch, "list_available")


@pytest.fixture
def fake_list_all(monkeypatch):
    return _fake_list(monkeypatch, "list_all")

@pytest.fixture
def fake_create(monkeypatch):
    def install(result):
        calls = []

        def create(token, vehicle):
            calls.append(vehicle)
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(view.vehicle_api, "create", create)
        return calls
    return install

@pytest.fixture
def fake_get(monkeypatch):
    def install(result):
        calls = []

        def get(token, vehicle_id):
            calls.append(vehicle_id)
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(view.vehicle_api, "get", get)
        return calls
    return install

@pytest.fixture
def fake_update(monkeypatch):
    def install(result):
        calls = []

        def update(token, vehicle_id, vehicle):
            calls.append((vehicle_id, vehicle))
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(view.vehicle_api, "update", update)
        return calls
    return install

@pytest.fixture
def fake_delete(monkeypatch):
    def install(result):
        calls = []

        def delete(token, vehicle_id):
            calls.append(vehicle_id)
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(view.vehicle_api, "delete", delete)
        return calls
    return install

def test_read_vehicle(answer):
    answer()
    vehicle = view.read_vehicle()

    assert vehicle.brand.name == "Tesla"
    assert vehicle.model.name == "Model Y"
    assert vehicle.plate.number == "AB125AA"
    assert vehicle.address.street == "Via Roma 1"
    assert vehicle.address.city == "Milano"
    assert vehicle.address.zip_code == "20100"

@pytest.mark.parametrize("prompt, value", [
    ("Brand: ", "$Tesla"),
    ("Plate: ", "XX"),
    ("ZIP code: ", "123"),
    ("City: ", "   "),
])
def test_read_vehicle_invalid(answer, prompt, value):
    answer({prompt: value})
    with pytest.raises(ValueError):
        view.read_vehicle()

def test_show_vehicles(screen, fake_list_available):
    fake_list_available([
        {**VEHICLE_DATA, "id": 1},
        {**VEHICLE_DATA, "id": 2, "plate": "CD456EF"},
        {**VEHICLE_DATA, "id": 4, "plate": "CD457EF"},
        {**VEHICLE_DATA, "id": 5, "plate": "CD458EF"},
    ])

    view.show_vehicles(TOKEN)

    output = screen.export_text()
    assert "CD456EF" in output
    assert "CD457EF" in output
    assert "CD458EF" in output
    assert "4 vehicle(s)" in output

def test_show_vehicle_http_error(screen, fake_list_available):
    fake_list_available(HTTPError("Could not load vehicles"))

    view.show_vehicles(TOKEN)

    output = screen.export_text()

    assert "Could not load vehicles" in output
    assert "Available vehicles" not in output

def test_show_vehicles_empty(screen, fake_list_available):
    fake_list_available([])
    view.show_vehicles(TOKEN)
    output = screen.export_text()

    assert "No vehicles available." in output

def test_show_vehicles_skipped(screen, fake_list_available):
    # Ho invalidato il veicolo 3 togliendo model name
    fake_list_available([
        {
            "id": 1,
            "brand": "Tesla",
            "model": "Model Y",
            "plate": "AB125AA",
            "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
        },
        {
            "id": 2,
            "brand": "Tesla",
            "model": "Model Y",
            "plate": "AB125AD",
            "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
        },
        {
            "id": 3,
            "brand": "Tesla",
            "plate": "AB125AC",
            "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
        },
        {
            "id": 4,
            "brand": "Tesla",
            "model": "Model Y",
            "plate": "AB125AB",
            "address": {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"},
        }
    ])

    view.show_vehicles(TOKEN)
    output = screen.export_text()

    assert "Skipped vehicle #3" in output
    assert "3 vehicle(s)" in output

def test_add_vehicle_shows_new_id(answer, screen, fake_create):
    answer()
    calls = fake_create(2)

    view.add_vehicle(TOKEN)

    assert len(calls) == 1
    assert "Vehicle #2 added" in screen.export_text()

def test_edit_vehicle(monkeypatch, screen, fake_get, fake_update):
    current = parse_vehicle(VEHICLE_DATA)
    updated = parse_vehicle({**VEHICLE_DATA, "plate": "ZZ999ZZ"})

    monkeypatch.setattr(view, "read_id", lambda prompt="": 7)
    monkeypatch.setattr(view, "read_vehicle", lambda: updated)
    get_calls = fake_get(current)
    update_calls = fake_update(None)

    view.edit_vehicle(TOKEN)

    assert get_calls == [7]
    assert update_calls == [(7, updated)]

    output = screen.export_text()
    assert "AB125AA" in output
    assert "Vehicle #7 updated" in output
    assert "ZZ999ZZ" in output


def test_delete_vehicle(monkeypatch,
                        screen,
                        fake_delete,
                        fake_get):
    monkeypatch.setattr(view, "read_id", lambda prompt="": 1)
    monkeypatch.setattr(view, "read_str", lambda prompt="": "y")

    fake_get(1)
    fake_delete(1)
    view.delete_vehicle(TOKEN)

    output = screen.export_text()
    assert "Vehicle #1 deleted" in output


def test_delete_vehicle_abort(monkeypatch,
                        screen,
                        fake_delete,
                        fake_get):
    monkeypatch.setattr(view, "read_id", lambda prompt="": 1)
    monkeypatch.setattr(view, "read_str", lambda prompt="": "n")

    fake_get(1)
    fake_delete(1)
    view.delete_vehicle(TOKEN)

    output = screen.export_text()
    assert "Deletion cancelled." in output



def test_manage_vehicle(monkeypatch, screen):
    monkeypatch.setattr(view, "read_int", lambda prompt="": 3)
    view.manage_vehicle(TOKEN)
    output = screen.export_text()

    assert "What do you want to do?" in output
    assert "Manage vehicle" in output


def test_show_vehicles_passes_token(screen, fake_list_available):
    calls = fake_list_available([])
    view.show_vehicles(TOKEN)
    assert calls == [TOKEN]


def test_show_all_vehicles_uses_admin_list(screen, fake_list_all):
    calls = fake_list_all([{**VEHICLE_DATA, "id": 1}])

    view.show_all_vehicles(TOKEN)

    output = screen.export_text()
    assert calls == [TOKEN]
    assert "All vehicles" in output
    assert "AB125AA" in output


def test_show_all_vehicles_empty(screen, fake_list_all):
    fake_list_all([])
    view.show_all_vehicles(TOKEN)
    assert "No vehicles in the fleet." in screen.export_text()


@pytest.mark.parametrize("status, message", [
    (401, "Session expired: please log in again."),
    (403, "Admin privileges required."),
])
def test_show_all_vehicles_auth_errors(screen, fake_list_all, status, message):
    fake_list_all(HTTPError("Richiesta non riuscita", status_code=status))
    view.show_all_vehicles(TOKEN)
    assert message in screen.export_text()
