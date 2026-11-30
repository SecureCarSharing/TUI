import pytest

from domain import CarPlate, Brand, ModelName, Address

ADDRESS = {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}

def test_plate():
    plate = CarPlate("AB125AA")
    assert plate.number == "AB125AA"

def test_invalid_plate():
    with pytest.raises(ValueError):
        CarPlate("AB11FF")


def test_brand():
    brand = Brand("Tesla")
    assert brand.name == "Tesla"


@pytest.mark.parametrize("value", ["Tes’la", "Alfa Romeo)", "$Mercedes-Benz"])
def test_invalid_brand(value):
    with pytest.raises(ValueError):
        Brand(value)


def test_model_name():
    model_name = ModelName("Model Y")
    assert model_name.name == "Model Y"


@pytest.mark.parametrize("value", ["Focus’", "$P$olo)", "GT?86"])
def test_invalid_model_name(value):
    with pytest.raises(ValueError):
        ModelName(value)


def test_address():
    address = Address(**ADDRESS)
    assert address.city == ADDRESS["city"]
    assert address.zip_code == ADDRESS["zip_code"]
    assert address.street == ADDRESS["street"]


@pytest.mark.parametrize("zip_code", ["2010", "201000", "20A00", ""])
def test_invalid_zip_code(zip_code):
    with pytest.raises(ValueError):
        Address(**{**ADDRESS, "zip_code": zip_code})


@pytest.mark.parametrize("field", ["street", "city"])
def test_missing_street_or_city(field):
    with pytest.raises(ValueError):
        Address(**{**ADDRESS, field: "   "})


def test_address_non_string():
    with pytest.raises(TypeError):
        Address(**{**ADDRESS, "zip_code": 20100})


def test_address_strips_whitespace():
    address = Address(street="  Via Roma 1 ", city=" Milano ", zip_code=" 20100 ")
    assert address == Address(**ADDRESS)


