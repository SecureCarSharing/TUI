from datetime import datetime, timezone

from rich.markup import escape

import booking_api
import reservation_api
from domain import AuthToken, Reservation, ReservationStatus
from http_client import HTTPError
from reservation_views import end_ride, list_available_vehicles
from ui import console, print_error, read_str

BOOK_ERRORS = {
    400: 'The selected vehicle does not exist.',
    401: 'Session expired: please log in again.',
    409: 'The vehicle has just been booked, or you already have an open reservation.',
}

START_ERRORS = {
    401: 'Session expired: please log in again.',
    404: 'Reservation not found.',
    409: 'The reservation has expired or has already been started.',
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _when(moment: datetime | None) -> str:
    return '-' if moment is None else moment.astimezone().strftime('%d/%m/%Y %H:%M')


def _countdown(seconds: int) -> str:
    return f'{seconds // 60}:{seconds % 60:02}'


def _vehicle(reservation: Reservation) -> str:
    v = reservation.vehicle
    return f'{v.brand} {v.model} ({v.plate})'


def _open_reservation(token: AuthToken) -> Reservation | None:
    now = _now()
    for item in reservation_api.list_mine(token):
        try:
            reservation = reservation_api.parse_reservation(item)
        except reservation_api.PARSE_ERRORS:
            continue
        if reservation.is_open(now):
            return reservation
    return None


def _print_reservation(reservation: Reservation) -> None:
    console.print(f'Reservation #{reservation.id}: [bold]{escape(_vehicle(reservation))}[/], '
                  f'pickup at {escape(str(reservation.pickup_address))}')
    console.print(f'Tariff: {reservation.tariff}/min. '
                  f'Expires in {_countdown(reservation.seconds_left(_now()))}.')


def _read_vehicle_id(vehicles: dict[int, str]) -> int | None:
    raw = read_str('ID of the vehicle to book (empty = back): ')
    if not raw:
        return None
    try:
        vehicle_id = int(raw)
    except ValueError:
        raise ValueError('The vehicle ID must be a whole number.') from None
    if vehicle_id not in vehicles:
        raise ValueError('Choose one of the vehicles listed above.')
    return vehicle_id


def book_vehicle(token: AuthToken):
    try:
        with console.status('Loading your reservations...'):
            current = _open_reservation(token)
    except HTTPError as e:
        reason = BOOK_ERRORS[401] if e.status_code == 401 else str(e)
        print_error(f'Could not load reservations: {reason}')
        return

    if current is not None and current.status is ReservationStatus.ACTIVE:
        console.print(f'[yellow]Your ride #{current.id} with {escape(_vehicle(current))} is in progress: '
                      'end it before booking another vehicle.[/]')
        end_ride(token, current)
        return
    if current is not None:
        _print_reservation(current)
        start_ride(token, current)
        return

    vehicles = list_available_vehicles(token)
    if vehicles is None:
        return
    if not vehicles:
        console.print('[yellow]No vehicles available right now.[/]')
        return
    vehicle_id = _read_vehicle_id(vehicles)
    if vehicle_id is None:
        return

    try:
        with console.status('Booking...'):
            reservation = booking_api.book(token, vehicle_id)
    except HTTPError as e:
        print_error(BOOK_ERRORS.get(e.status_code, str(e)))
        return
    console.print(f'[green]Reservation #{reservation.id} confirmed.[/]')
    _print_reservation(reservation)
    start_ride(token, reservation)


def start_ride(token: AuthToken, reservation: Reservation):
    answer = read_str(f'Start the ride now? Billing starts at {reservation.tariff}/min. (y/N) ')
    if answer.lower() != 'y':
        console.print('[yellow]Not started: you can start it from the same menu entry before it expires.[/]')
        return

    try:
        with console.status('Starting...'):
            started = booking_api.start(token, reservation.id)
    except HTTPError as e:
        print_error(START_ERRORS.get(e.status_code, str(e)))
        return
    console.print(f'[green]Ride #{started.id} started at {_when(started.starts_at)}[/] '
                  f'with {escape(_vehicle(started))}, {started.tariff}/min.')
