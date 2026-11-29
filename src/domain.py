import json
import re
from dataclasses import dataclass, fields

from valid8 import validate


@dataclass(frozen=True)
class Plate:
    number: str

    @staticmethod
    def _regex() -> str:
        raise NotImplementedError("Le sottoclassi devono definire _regex().")

    def __post_init__(self):
        if not isinstance(self.number, str):
            raise TypeError("La targa deve essere una stringa.")
        number = self.number.replace(" ", "").upper()
        if not re.fullmatch(self._regex(), number):
            raise ValueError(f"Targa non valida: {self.number!r}")
        object.__setattr__(self, "number", number)

    def __str__(self):
        return self.number


@dataclass(frozen=True)
class CarPlate(Plate):
    @staticmethod
    def _regex():
        return r"[A-Z]{2}[0-9]{3}[A-Z]{2}"


@dataclass(frozen=True)
class Name:
    name: str

    @staticmethod
    def _regex() -> str:
        raise NotImplementedError("Le sottoclassi devono definire _regex().")

    def __post_init__(self):
        if not isinstance(self.name, str):
            raise TypeError("Il nome deve essere una stringa.")
        name = self.name.strip()
        if not re.fullmatch(self._regex(), name):
            raise ValueError(f"{type(self).__name__} non valido: {self.name!r}")
        object.__setattr__(self, "name", name)

    def __str__(self):
        return self.name


@dataclass(frozen=True)
class Brand(Name):
    @staticmethod
    def _regex():
        return r"[\w .&'-]{1,30}"


@dataclass(frozen=True)
class ModelName(Name):
    @staticmethod
    def _regex():
        return r"[\w .+/-]{1,50}"


@dataclass(frozen=True)
class Address:
    street: str
    city: str
    zip_code: str

    @staticmethod
    def _zip_regex() -> str:
        return r"[0-9]{5}"  # CAP italiano

    def __post_init__(self):
        for f in fields(self):
            value = getattr(self, f.name)
            if not isinstance(value, str):
                raise TypeError(f'"{f.name}" deve essere una stringa.')
            object.__setattr__(self, f.name, value.strip())
        if not self.street or not self.city:
            raise ValueError("Via e città sono obbligatorie per un indirizzo.")
        if not re.fullmatch(self._zip_regex(), self.zip_code):
            raise ValueError(f"CAP non valido: {self.zip_code!r}")

    def __str__(self):
        return f"{self.street}, {self.zip_code} {self.city}"

@dataclass(frozen=True)
class AddressField:
    def __init__(self, *, null=False):
        self.null = null

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, objtype=None):
        if obj is None:
            # Accesso dalla classe: le dataclass lo usano per capire il default.
            if self.null:
                return None
            raise AttributeError(self.name)
        try:
            return obj.__dict__[self.name]
        except KeyError:
            raise AttributeError(self.name) from None

    def __set__(self, obj, value):
        obj.__dict__[self.name] = self.to_python(value)

    def to_python(self, value):
        if value is None:
            if self.null:
                return None
            raise ValueError(f'"{self.name}" è obbligatorio.')
        if isinstance(value, Address):
            return value
        data = json.loads(value) if isinstance(value, str) else value
        if not isinstance(data, dict):
            raise TypeError(f"Atteso Address, dict o JSON; ricevuto {type(value).__name__}.")
        if data.keys() != {"street", "city", "zip_code"}:
            raise ValueError('Servono "street", "city" e "zip_code".')
        return Address(**data)


@dataclass(frozen=True)
class Vehicle:
    brand: Brand
    model: ModelName
    plate: Plate
    address: Address = AddressField()

    def __post_init__(self):
        validate('brand', self.brand, instance_of=Brand)
        validate('model', self.model, instance_of=ModelName)
        validate('plate', self.plate, instance_of=Plate)

    def __str__(self):
        return f'{self.brand} | {self.model} | {self.plate} | {self.address}'