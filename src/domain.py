import json
import math
import re
from dataclasses import dataclass, field, fields
from datetime import date, datetime
from enum import Enum
from typing import Optional

from valid8 import validate

@dataclass(frozen=True)
class Plate:
    number: str

    @staticmethod
    def _regex() -> str:
        raise NotImplementedError("Subclasses must define _regex().")

    def __post_init__(self):
        if not isinstance(self.number, str):
            raise TypeError("The plate must be a string.")
        number = self.number.replace(" ", "").upper()
        if not re.fullmatch(self._regex(), number):
            raise ValueError(f"Invalid plate: {self.number!r}")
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
        raise NotImplementedError("Subclasses must define _regex().")

    def __post_init__(self):
        if not isinstance(self.name, str):
            raise TypeError("The name must be a string.")
        name = self.name.strip()
        if not re.fullmatch(self._regex(), name):
            raise ValueError(f"Invalid {type(self).__name__}: {self.name!r}")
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
        return r"[0-9]{5}"  # Italian ZIP code (CAP)

    def __post_init__(self):
        for f in fields(self):
            value = getattr(self, f.name)
            if not isinstance(value, str):
                raise TypeError(f'"{f.name}" must be a string.')
            object.__setattr__(self, f.name, value.strip())
        if not self.street or not self.city:
            raise ValueError("Street and city are required for an address.")
        if not re.fullmatch(self._zip_regex(), self.zip_code):
            raise ValueError(f"Invalid ZIP code: {self.zip_code!r}")

    def __str__(self):
        return f"{self.street}, {self.zip_code} {self.city}"


class AddressField:
    def __init__(self, *, null=False):
        self.null = null

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, objtype=None):
        if obj is None:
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
            raise ValueError(f'"{self.name}" is required.')
        if isinstance(value, Address):
            return value
        data = json.loads(value) if isinstance(value, str) else value
        if not isinstance(data, dict):
            raise TypeError(f"Expected Address, dict or JSON; got {type(value).__name__}.")
        if data.keys() != {"street", "city", "zip_code"}:
            raise ValueError('"street", "city" and "zip_code" are required.')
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


@dataclass(frozen=True)
class Money:
    cents: int

    def __post_init__(self):
        validate('cents', self.cents, instance_of=int, min_value=0, max_value=1_000_000,
                 custom=lambda v: not isinstance(v, bool), help_msg='Invalid amount')

    def __str__(self):
        return f'€{self.cents // 100}.{self.cents % 100:02}'


class ReservationStatus(Enum):
    RESERVED = 'RESERVED'
    ACTIVE = 'ACTIVE'
    COMPLETED = 'COMPLETED'
    CANCELLED = 'CANCELLED'

    def __str__(self):
        return {'RESERVED': 'Reserved', 'ACTIVE': 'In progress',
                'COMPLETED': 'Completed', 'CANCELLED': 'Cancelled'}[self.value]


def _is_positive_id(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_aware(value) -> bool:
    return isinstance(value, datetime) and value.utcoffset() is not None


@dataclass(frozen=True)
class ReservationUser:
    id: int
    email: str
    name: str
    surname: str

    def __post_init__(self):
        validate('id', self.id, custom=_is_positive_id, help_msg='Invalid user ID')
        for name in ('email', 'name', 'surname'):
            validate(name, getattr(self, name), instance_of=str, max_len=150)

    def __str__(self):
        full_name = f'{self.name} {self.surname}'.strip()
        return f'{full_name} <{self.email}>' if full_name else self.email


@dataclass(frozen=True)
class Reservation:
    id: int
    vehicle_id: int
    vehicle: Vehicle
    status: ReservationStatus
    tariff: Money
    created_at: datetime
    pickup_address: Address = AddressField()
    dropoff_address: Optional[Address] = AddressField(null=True)
    expires_at: Optional[datetime] = None
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    total: Optional[Money] = None
    user: Optional[ReservationUser] = None

    def __post_init__(self):
        validate('id', self.id, custom=_is_positive_id, help_msg='Invalid reservation ID')
        validate('vehicle_id', self.vehicle_id, custom=_is_positive_id, help_msg='Invalid vehicle ID')
        validate('vehicle', self.vehicle, instance_of=Vehicle)
        validate('status', self.status, custom=lambda v: isinstance(v, ReservationStatus),
                 help_msg='Invalid status')
        validate('tariff', self.tariff, instance_of=Money)
        validate('created_at', self.created_at, custom=_is_aware, help_msg='Invalid date')
        for name in ('expires_at', 'starts_at', 'ends_at'):
            if getattr(self, name) is not None:
                validate(name, getattr(self, name), custom=_is_aware, help_msg='Invalid date')
        if self.total is not None:
            validate('total', self.total, instance_of=Money)
        if self.user is not None:
            validate('user', self.user, instance_of=ReservationUser)

    def seconds_left(self, now: datetime) -> int:
        if self.status is not ReservationStatus.RESERVED or self.expires_at is None:
            return 0
        return max(0, math.ceil((self.expires_at - now).total_seconds()))

    def is_open(self, now: datetime) -> bool:
        return self.status is ReservationStatus.ACTIVE or self.seconds_left(now) > 0


TARIFF_RANGE = (1, 99)


def validate_tariff(cents: int) -> int:
    validate('tariff', cents, instance_of=int, min_value=TARIFF_RANGE[0], max_value=TARIFF_RANGE[1],
             custom=lambda v: not isinstance(v, bool),
             help_msg=f'The tariff must be between {TARIFF_RANGE[0]} and {TARIFF_RANGE[1]} cents per minute')
    return cents


@dataclass(frozen=True)
class ReservationFilters:
    user: str = ''
    vehicle: str = ''
    status: Optional[ReservationStatus] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None

    def __post_init__(self):
        for name in ('user', 'vehicle'):
            validate(name, getattr(self, name), instance_of=str, max_len=100)
        if self.status is not None:
            validate('status', self.status, custom=lambda v: isinstance(v, ReservationStatus),
                     help_msg='Invalid status')
        for name in ('date_from', 'date_to'):
            value = getattr(self, name)
            if value is not None:
                validate(name, value, custom=lambda v: type(v) is date, help_msg='Invalid date')
        if self.date_from is not None and self.date_to is not None:
            validate('date_to', self.date_to, min_value=self.date_from,
                     help_msg='The end date must not be before the start date')

    def to_params(self) -> dict[str, str]:
        params = {
            'user': self.user.strip(),
            'vehicle': self.vehicle.strip(),
            'status': self.status.value if self.status else '',
            'date_from': self.date_from.isoformat() if self.date_from else '',
            'date_to': self.date_to.isoformat() if self.date_to else '',
        }
        return {key: value for key, value in params.items() if value}

    def is_empty(self) -> bool:
        return not self.to_params()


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


class Role(Enum):
    ADMIN = 'ADMIN'
    HR = 'HR'
    FM = 'FM'

    @staticmethod
    def parse_all(raw) -> frozenset['Role']:
        if not isinstance(raw, list):
            return frozenset()
        known = {role.value: role for role in Role}
        return frozenset(known[item] for item in raw if isinstance(item, str) and item in known)


@dataclass(frozen=True)
class UserProfile:
    name: PersonName
    surname: PersonName
    email: Email
    phone: Optional[PhoneNumber] = None
    roles: frozenset[Role] = frozenset()

    def __post_init__(self):
        validate('name', self.name, instance_of=PersonName)
        validate('surname', self.surname, instance_of=PersonName)
        validate('email', self.email, instance_of=Email)
        if self.phone is not None:
            validate('phone', self.phone, instance_of=PhoneNumber)
        validate('roles', self.roles, instance_of=frozenset,
                 custom=lambda roles: all(isinstance(role, Role) for role in roles))

    def __str__(self):
        return f'{self.name} {self.surname} ({self.email})'