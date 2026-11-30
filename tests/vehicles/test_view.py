import pytest
import vehicle_views as view
from rich.console import Console
import io
import ui
from http_client import HTTPError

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

@pytest.fixture
def fake_list_all(monkeypatch):
    def install(result):
        def list_all():
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(view.vehicle_api, "list_all", list_all)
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


def test_show_vehicles(screen, fake_list_all):
    fake_list_all([
        {**VEHICLE_DATA, "id": 1},
        {**VEHICLE_DATA, "id": 2, "plate": "CD456EF"},
        {**VEHICLE_DATA, "id": 4, "plate": "CD457EF"},
        {**VEHICLE_DATA, "id": 5, "plate": "CD458EF"},
    ])

    view.show_vehicles()

    output = screen.export_text()
    assert "CD456EF" in output
    assert "CD457EF" in output
    assert "CD458EF" in output
    assert "4 vehicle(s)" in output


def test_show_vehicle_http_error(screen, fake_list_all):
    fake_list_all(HTTPError("Could not load vehicles"))

    view.show_vehicles()

    output = screen.export_text()

    assert "Could not load vehicles" in output
    assert "Available vehicles" not in output


def test_show_vehicles_empty(screen, fake_list_all):
    fake_list_all([])
    view.show_vehicles()
    output = screen.export_text()

    assert "No vehicles available." in output


def test_show_vehicles_skipped(screen, fake_list_all):
    # Ho invalidato il veicolo 3 togliendo model name
    fake_list_all([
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

    view.show_vehicles()
    output = screen.export_text()

    assert "Skipped vehicle #3" in output
    assert "3 vehicle(s)" in output

