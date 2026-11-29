import json
import re
from dataclasses import dataclass, field, fields
from typing import Optional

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


_EMAIL_REGEX = re.compile(
    r"[a-z0-9]+(?:[._-][a-z0-9]+)*@[a-z0-9]+(?:-[a-z0-9]+)*(?:\.[a-z0-9]+(?:-[a-z0-9]+)*)*\.[a-z]{2,10}"
)
_PERSON_NAME_REGEX = re.compile(
    r"(?:[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+|[A-ZÀ-ÖØ-Þ](?='))(?:[ '][A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+)*"
)
_ITALIAN_PHONE_REGEX = re.compile(r"(?:\+39)?(?:3[1-9][0-9]{8}|0[1-9][0-9]{6,9})")
_PASSWORD_ALLOWED_REGEX = re.compile(r"[A-Za-z0-9@$!%*?&#._-]+")


@dataclass(frozen=True)
class Email:
    address: str

    def __post_init__(self):
        if not isinstance(self.address, str):
            raise TypeError("L'indirizzo email deve essere una stringa.")
        if not 6 <= len(self.address) <= 100:
            raise ValueError("L'indirizzo email deve avere tra 6 e 100 caratteri.")
        if not _EMAIL_REGEX.fullmatch(self.address):
            raise ValueError(
                "Formato email non valido (ammessi solo caratteri minuscoli alfanumerici, '.', '_' e '-')."
            )

    def __str__(self):
        return self.address


@dataclass(frozen=True)
class PersonName:
    value: str

    def __post_init__(self):
        if not isinstance(self.value, str):
            raise TypeError("Il campo deve essere una stringa.")
        trimmed = self.value.strip()
        if not 2 <= len(trimmed) <= 50:
            raise ValueError("La lunghezza deve essere compresa tra 2 e 50 caratteri.")
        if not _PERSON_NAME_REGEX.fullmatch(trimmed):
            raise ValueError(
                "Formato non valido (iniziale maiuscola; ammesse solo lettere, spazio singolo e apostrofo)."
            )
        object.__setattr__(self, "value", trimmed)

    def __str__(self):
        return self.value


@dataclass(frozen=True)
class PhoneNumber:
    number: str

    def __post_init__(self):
        if not isinstance(self.number, str):
            raise TypeError("Il numero di telefono deve essere una stringa.")
        if not 8 <= len(self.number) <= 14:
            raise ValueError(
                "Il numero di telefono italiano deve avere tra 8 e 14 caratteri."
            )
        if not _ITALIAN_PHONE_REGEX.fullmatch(self.number):
            raise ValueError(
                "Formato numero di telefono italiano non valido (es. 3331234567 o 0984123456; prefisso +39 opzionale, senza spazi)."
            )

    def __str__(self):
        return self.number


@dataclass(frozen=True)
class Password:
    value: str = field(repr=False)

    def __post_init__(self):
        if not isinstance(self.value, str):
            raise TypeError("La password deve essere una stringa.")
        if not 12 <= len(self.value) <= 64:
            raise ValueError("La password deve avere tra 12 e 64 caratteri.")
        if not _PASSWORD_ALLOWED_REGEX.fullmatch(self.value):
            raise ValueError(
                "La password contiene caratteri non ammessi (consentiti lettere ASCII, cifre e @$!%*?&#._-)."
            )
        if not (
            any(c.isupper() for c in self.value)
            and any(c.islower() for c in self.value)
            and any(c.isdigit() for c in self.value)
            and any(c in "@$!%*?&#._-" for c in self.value)
        ):
            raise ValueError(
                "La password deve contenere almeno una maiuscola, una minuscola, una cifra e un simbolo (@$!%*?&#._-)."
            )

    def __str__(self):
        return "*****"


@dataclass(frozen=True)
class LoginPassword:
    value: str = field(repr=False)

    def __post_init__(self):
        if not isinstance(self.value, str):
            raise TypeError("La password deve essere una stringa.")
        if not 1 <= len(self.value) <= 64:
            raise ValueError("La password deve avere tra 1 e 64 caratteri.")

    def __str__(self):
        return "*****"


@dataclass(frozen=True)
class AuthToken:
    key: str = field(repr=False)

    def __post_init__(self):
        validate(
            'key',
            self.key,
            instance_of=str,
            custom=lambda v: 1 <= len(v.strip()) <= 128 and v == v.strip(),
            help_msg='Token di autenticazione non valido.',
        )

    def authorization_header(self) -> dict[str, str]:
        return {"Authorization": f"Token {self.key}"}

    def __str__(self):
        return "*****"


@dataclass(frozen=True)
class UserProfile:
    pk: int
    name: PersonName
    surname: PersonName
    email: Email
    phone: Optional[PhoneNumber] = None

    def __post_init__(self):
        validate('pk', self.pk, instance_of=int, min_value=1)
        validate('name', self.name, instance_of=PersonName)
        validate('surname', self.surname, instance_of=PersonName)
        validate('email', self.email, instance_of=Email)
        if self.phone is not None:
            validate('phone', self.phone, instance_of=PhoneNumber)

    def __str__(self):
        return f'{self.name} {self.surname} ({self.email})'