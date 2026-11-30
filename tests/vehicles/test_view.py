import pytest
import vehicle_views as view

ANSWERS = {
    "Brand: ": "Tesla",
    "Model: ": "Model Y",
    "Plate: ": "AB125AA",
    "Street: ": "Via Roma 1",
    "City: ": "Milano",
    "ZIP code: ": "20100",
}

@pytest.fixture
def answer(monkeypatch):
    def _answer(overrides=None):
        answers = {**ANSWERS, **(overrides or {})}
        monkeypatch.setattr(view, "read_str", lambda prompt: answers[prompt])
    return _answer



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

