import pytest

from domain import CarPlate, Brand, ModelName, Address, Plate, Name

ADDRESS = {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}

def test_plate_no_regex():
    with pytest.raises(NotImplementedError):
        Plate("AA111AA")

def test_plate_no_string():
    with pytest.raises(TypeError):
        Plate(125)


def test_car_plate():
    plate = CarPlate("AB125AA")
    assert plate.number == "AB125AA"

def test_invalid_car_plate():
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


def test_name_no_regex():
    with pytest.raises(NotImplementedError):
        Name("test")

def test_name_no_string():
    with pytest.raises(TypeError):
        Name(123)

import json

import pytest

from domain import Address, AddressField

ADDRESS_DATA = {"street": "Via Roma 1", "city": "Milano", "zip_code": "20100"}


class Place:
    address = AddressField()


class OptionalPlace:
    address = AddressField(null=True)



def test_accepts_address():
    place = Place()
    address = Address(**ADDRESS_DATA)

    place.address = address

    assert place.address is address


def test_converts_dict():
    place = Place()

    place.address = ADDRESS_DATA

    assert place.address == Address(**ADDRESS_DATA)


def test_converts_json_string():
    place = Place()

    place.address = json.dumps(ADDRESS_DATA)

    assert place.address == Address(**ADDRESS_DATA)



def test_none_not_allowed_by_default():
    place = Place()

    with pytest.raises(ValueError, match='"address" is required'):
        place.address = None


def test_none_allowed_with_null():
    place = OptionalPlace()

    place.address = None

    assert place.address is None



@pytest.mark.parametrize("value", [42, ["Via Roma 1"], "[1, 2]"])
def test_rejects_wrong_type(value):
    place = Place()

    with pytest.raises(TypeError):
        place.address = value


def test_rejects_missing_key():
    place = Place()
    data = {"street": "Via Roma 1", "city": "Milano"}

    with pytest.raises(ValueError, match="are required"):
        place.address = data


def test_rejects_extra_key():
    place = Place()
    data = {**ADDRESS_DATA, "country": "IT"}

    with pytest.raises(ValueError, match="are required"):
        place.address = data


def test_rejects_invalid_json():
    place = Place()

    with pytest.raises(ValueError):
        place.address = "non è json"


def test_reading_before_setting_raises():
    place = Place()

    with pytest.raises(AttributeError):
        place.address


def test_class_access_without_null_raises():
    with pytest.raises(AttributeError):
        Place.address


def test_class_access_with_null_returns_none():
    assert OptionalPlace.address is None