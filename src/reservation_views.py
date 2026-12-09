from datetime import datetime, timezone

from rich import box
from rich.markup import escape
from rich.table import Table
from rich.text import Text

import reservation_api
import vehicle_api
from domain import AuthToken, Reservation, ReservationStatus
from http_client import HTTPError
from menu import Menu, MenuHeader
from ui import console, print_error, print_menu, read_id, read_int, read_str

STATUS_STYLES = {
    ReservationStatus.RESERVED: 'bold yellow',
    ReservationStatus.ACTIVE: 'bold green',
    ReservationStatus.COMPLETED: 'dim',
    ReservationStatus.CANCELLED: 'red',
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


def _error_message(e: HTTPError, conflict: str) -> str:
    messages = {
        401: 'Session expired: please log in again.',
        404: 'Reservation not found.',
        409: conflict,
    }
    return messages.get(e.status_code, str(e))


def _status(reservation: Reservation, now: datetime) -> Text:
    text = Text(str(reservation.status), style=STATUS_STYLES[reservation.status])
    seconds = reservation.seconds_left(now)
    if seconds > 0:
        text.append(f' (expires in {_countdown(seconds)})', style='yellow')
    return text


def _load(token: AuthToken) -> list[Reservation] | None:
    try:
        with console.status('Loading reservations...'):
            items = reservation_api.list_mine(token)
    except HTTPError as e:
        print_error(f'Could not load reservations: {_error_message(e, str(e))}')
        return None

    reservations, skipped = [], []
    for item in items:
        try:
            reservations.append(reservation_api.parse_reservation(item))
        except reservation_api.PARSE_ERRORS as e:
            reservation_id = item.get('id', '?') if isinstance(item, dict) else '?'
            skipped.append(f'#{reservation_id}: {e}')

    if reservations:
        _print_table(reservations)
    elif not skipped:
        console.print('[yellow]You have no reservations yet.[/]')
    for msg in skipped:
        console.print(f'[yellow]Skipped reservation {escape(msg)}[/]')
    return reservations


def _print_table(reservations: list[Reservation]) -> None:
    now = _now()
    table = Table(title='My reservations', box=box.ROUNDED, header_style='bold cyan')
    table.add_column('ID', justify='right', style='dim')
    table.add_column('Vehicle', style='bold')
    table.add_column('Status')
    table.add_column('Pickup')
    table.add_column('Drop-off')
    table.add_column('Booked at')
    table.add_column('Ride')
    table.add_column('Total', justify='right')

    for r in reservations:
        ride = '-' if r.starts_at is None else f'{_when(r.starts_at)} → {_when(r.ends_at)}'
        if r.total is not None:
            amount = str(r.total)
        elif r.status in (ReservationStatus.RESERVED, ReservationStatus.ACTIVE):
            amount = f'{r.tariff}/min'
        else:
            amount = '-'
        table.add_row(
            Text(str(r.id)),
            Text(_vehicle(r)),
            _status(r, now),
            Text(str(r.pickup_address)),
            Text('-' if r.dropoff_address is None else str(r.dropoff_address)),
            Text(_when(r.created_at)),
            Text(ride),
            Text(amount),
        )
    table.caption = f'{table.row_count} reservation(s)'
    console.print(table)


def show_my_reservations(token: AuthToken):
    reservations = _load(token)
    if not reservations:
        return

    current = next((r for r in reservations if r.status is ReservationStatus.RESERVED), None)
    if current is None or current.seconds_left(_now()) == 0:
        return

    menu = (Menu.builder(MenuHeader(f'Reservation #{current.id}: what do you want to do?'))
            .with_entry('Change vehicle', lambda: change_vehicle(token, current))
            .with_entry('Cancel reservation', lambda: cancel_reservation(token, current))
            .with_entry('Back', lambda: None)
            .build())
    console.print()
    print_menu(Text(menu.textual_menu().strip()), 'Manage reservation')
    menu.user_choice(read_int('[bold cyan]Enter your choice:[/] '))


def _available_vehicles(token: AuthToken) -> dict[int, str] | None:
    try:
        with console.status('Loading vehicles...'):
            items = vehicle_api.list_available(token)
    except HTTPError as e:
        print_error(f'Could not load vehicles: {_error_message(e, str(e))}')
        return None

    table = Table(title='Available vehicles', box=box.ROUNDED, header_style='bold cyan')
    for column in ('ID', 'Brand', 'Model', 'Plate', 'Address'):
        table.add_column(column)
    vehicles = {}
    for item in items:
        try:
            v = vehicle_api.parse_vehicle(item)
            vehicle_id = item['id']
        except reservation_api.PARSE_ERRORS:
            continue
        vehicles[vehicle_id] = f'{v.brand} {v.model} ({v.plate})'
        table.add_row(*(Text(str(x)) for x in (vehicle_id, v.brand, v.model, v.plate, v.address)))
    if vehicles:
        console.print(table)
    return vehicles


def change_vehicle(token: AuthToken, reservation: Reservation):
    vehicles = _available_vehicles(token)
    if vehicles is None:
        return
    if not vehicles:
        console.print('[yellow]No other vehicle is available right now.[/]')
        return

    console.print(f'Time left: [bold]{_countdown(reservation.seconds_left(_now()))}[/]. '
                  'The pickup moves to the new vehicle; the expiry does not change.')
    vehicle_id = read_id('ID of the new vehicle: ')
    if vehicle_id not in vehicles:
        print_error('Choose one of the vehicles listed above.')
        return

    expired = 'The reservation has expired and can no longer be changed.'
    busy = 'The vehicle is no longer available: choose another one.'
    try:
        with console.status('Saving...'):
            updated = reservation_api.change_vehicle(token, reservation.id, vehicle_id)
    except HTTPError as e:
        print_error(_error_message(e, expired if reservation.seconds_left(_now()) == 0 else busy))
        return
    console.print(f'[green]Reservation #{updated.id} updated:[/] {escape(_vehicle(updated))}, '
                  f'pickup at {escape(str(updated.pickup_address))}')


def cancel_reservation(token: AuthToken, reservation: Reservation):
    answer = read_str(f'Cancel reservation #{reservation.id} ({escape(_vehicle(reservation))})? (y/N) ')
    if answer.lower() != 'y':
        console.print('[yellow]The reservation was kept.[/]')
        return

    try:
        with console.status('Cancelling...'):
            reservation_api.cancel(token, reservation.id)
    except HTTPError as e:
        print_error(_error_message(e, 'This reservation can no longer be cancelled.'))
        return
    console.print(f'[green]Reservation #{reservation.id} cancelled.[/]')
