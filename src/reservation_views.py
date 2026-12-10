from datetime import date, datetime, timezone

from rich import box
from rich.markup import escape
from rich.table import Table
from rich.text import Text

import reservation_api
import vehicle_api
from domain import Address, AuthToken, Reservation, ReservationFilters, ReservationStatus, validate_tariff
from http_client import HTTPError
from menu import Menu, MenuHeader
from ui import console, print_error, print_menu, read_id, read_int, read_str

STATUS_STYLES = {
    ReservationStatus.RESERVED: 'bold yellow',
    ReservationStatus.ACTIVE: 'bold green',
    ReservationStatus.COMPLETED: 'dim',
    ReservationStatus.CANCELLED: 'red',
}

DATE_FORMAT = '%d/%m/%Y'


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
        403: 'Admin privileges required.',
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


def _parse_all(items: list) -> tuple[list[Reservation], list[str]]:
    reservations, skipped = [], []
    for item in items:
        try:
            reservations.append(reservation_api.parse_reservation(item))
        except reservation_api.PARSE_ERRORS as e:
            reservation_id = item.get('id', '?') if isinstance(item, dict) else '?'
            skipped.append(f'#{reservation_id}: {e}')
    return reservations, skipped


def _load(load, title: str, empty_message: str, with_user: bool = False) -> list[Reservation] | None:
    try:
        with console.status('Loading reservations...'):
            items = load()
    except HTTPError as e:
        print_error(f'Could not load reservations: {_error_message(e, str(e))}')
        return None

    reservations, skipped = _parse_all(items)
    if reservations:
        _print_table(reservations, title, with_user)
    elif not skipped:
        console.print(f'[yellow]{empty_message}[/]')
    for msg in skipped:
        console.print(f'[yellow]Skipped reservation {escape(msg)}[/]')
    return reservations


def _print_table(reservations: list[Reservation], title: str, with_user: bool = False) -> None:
    now = _now()
    table = Table(title=title, box=box.ROUNDED, header_style='bold cyan')
    table.add_column('ID', justify='right', style='dim')
    if with_user:
        table.add_column('User')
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
        user = [Text('-' if r.user is None else f'{r.user.name} {r.user.surname}\n{r.user.email}')]
        table.add_row(
            Text(str(r.id)),
            *(user if with_user else []),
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
    reservations = _load(lambda: reservation_api.list_mine(token), 'My reservations',
                         'You have no reservations yet.')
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


def list_available_vehicles(token: AuthToken) -> dict[int, str] | None:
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
    vehicles = list_available_vehicles(token)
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


def _whole_number(raw: str, what: str) -> int:
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f'{what} must be a whole number.') from None


def _status_filter(raw: str) -> ReservationStatus | None:
    if not raw:
        return None
    try:
        return ReservationStatus(raw.upper())
    except ValueError:
        raise ValueError('The status must be one of: reserved, active, completed, cancelled.') from None


def _day(raw: str) -> date | None:
    if not raw:
        return None
    try:
        return datetime.strptime(raw, DATE_FORMAT).date()
    except ValueError:
        raise ValueError('Dates must be written as dd/mm/yyyy.') from None


def read_filters() -> ReservationFilters:
    console.print('[dim]Leave a field empty to match any value.[/]')
    return ReservationFilters(
        user=read_str('User (name, surname or email): '),
        vehicle=read_str('Vehicle (plate, brand or model): '),
        status=_status_filter(read_str('Status (reserved, active, completed, cancelled): ')),
        date_from=_day(read_str('Booked from (dd/mm/yyyy): ')),
        date_to=_day(read_str('Booked until (dd/mm/yyyy): ')),
    )


def manage_reservations(token: AuthToken):
    filters = read_filters()
    empty = 'There are no reservations yet.' if filters.is_empty() else 'No reservation matches the filters.'
    reservations = _load(lambda: reservation_api.list_all(token, filters), 'All reservations', empty,
                         with_user=True)
    if not reservations:
        return

    now = _now()
    open_ones = {r.id: r for r in reservations if r.is_open(now)}
    if not open_ones:
        console.print('[dim]None of these reservations can be changed or cancelled any more.[/]')
        return

    menu = (Menu.builder(MenuHeader('What do you want to do?'))
            .with_entry('Edit a reservation', lambda: admin_edit_reservation(token, open_ones))
            .with_entry('Cancel a reservation', lambda: admin_cancel_reservation(token, open_ones))
            .with_entry('Back', lambda: None)
            .build())
    console.print()
    print_menu(Text(menu.textual_menu().strip()), 'Manage reservations')
    menu.user_choice(read_int('[bold cyan]Enter your choice:[/] '))


def _pick(open_ones: dict[int, Reservation]) -> Reservation | None:
    reservation = open_ones.get(read_id('Reservation ID: '))
    if reservation is None or not reservation.is_open(_now()):
        print_error('Choose, from the table above, a reservation still reserved or in progress.')
        return None
    return reservation


def _read_new_vehicle(token: AuthToken, reservation: Reservation) -> int | None:
    if reservation.status is ReservationStatus.ACTIVE:
        console.print('[dim]The ride is in progress: the vehicle cannot change, only the tariff.[/]')
        return None
    vehicles = list_available_vehicles(token)
    if not vehicles:
        if vehicles is not None:
            console.print('[yellow]No other vehicle is available right now.[/]')
        return None
    raw = read_str('ID of the new vehicle (empty = keep the current one): ')
    if not raw:
        return None
    vehicle_id = _whole_number(raw, 'The vehicle ID')
    if vehicle_id not in vehicles:
        raise ValueError('Choose one of the vehicles listed above.')
    return vehicle_id


def _read_new_tariff(reservation: Reservation) -> int | None:
    current = reservation.tariff.cents
    raw = read_str(f'New tariff in cents per minute (now {current}, empty = keep it): ')
    if not raw:
        return None
    cents = validate_tariff(_whole_number(raw, 'The tariff'))
    return None if cents == current else cents


def admin_edit_reservation(token: AuthToken, open_ones: dict[int, Reservation]):
    reservation = _pick(open_ones)
    if reservation is None:
        return

    changes = {}
    vehicle_id = _read_new_vehicle(token, reservation)
    if vehicle_id is not None:
        changes['vehicle'] = vehicle_id
    cents = _read_new_tariff(reservation)
    if cents is not None:
        changes['cents_per_minute'] = cents
    if not changes:
        console.print('[yellow]Nothing to change.[/]')
        return

    conflict = ('The vehicle is no longer available or the reservation can no longer be changed.'
                if 'vehicle' in changes else 'The reservation can no longer be changed.')
    try:
        with console.status('Saving...'):
            updated = reservation_api.admin_update(token, reservation.id, changes)
    except HTTPError as e:
        print_error(_error_message(e, conflict))
        return
    console.print(f'[green]Reservation #{updated.id} updated:[/] {escape(_vehicle(updated))}, '
                  f'{updated.tariff}/min, pickup at {escape(str(updated.pickup_address))}')


def admin_cancel_reservation(token: AuthToken, open_ones: dict[int, Reservation]):
    reservation = _pick(open_ones)
    if reservation is None:
        return

    if reservation.status is ReservationStatus.ACTIVE:
        who = 'the user' if reservation.user is None else str(reservation.user)
        console.print(f'[yellow]The ride of {escape(who)} is in progress: '
                      'it will be stopped and nothing will be charged.[/]')
    answer = read_str(f'Cancel reservation #{reservation.id} ({escape(_vehicle(reservation))})? (y/N) ')
    if answer.lower() != 'y':
        console.print('[yellow]The reservation was kept.[/]')
        return

    try:
        with console.status('Cancelling...'):
            reservation_api.admin_cancel(token, reservation.id)
    except HTTPError as e:
        print_error(_error_message(e, 'This reservation is already over, cancelled or expired.'))
        return
    console.print(f'[green]Reservation #{reservation.id} cancelled.[/]')


def _format_cents(cents: object) -> str:
    if isinstance(cents, int):
        return f"{cents // 100}.{cents % 100:02d} EUR"
    return "-"


def end_reservation(token: AuthToken) -> None:
    try:
        with console.status('Loading active reservation...'):
            items = reservation_api.list_mine(token)
    except HTTPError as e:
        print_error(f'Could not load reservations: {e}')
        return

    active = next((item for item in items if isinstance(item, dict) and item.get('status') == 'ACTIVE'), None)
    if active is None:
        console.print('[yellow]No active reservation found.[/]')
        return

    res_id = active.get('id')
    if not isinstance(res_id, int):
        print_error('The server returned an invalid reservation.')
        return

    console.print(f"[bold cyan]Active reservation #{res_id}[/] (Vehicle #{escape(str(active.get('vehicle', '?')))})")
    dropoff = Address(read_str('Dropoff street: '), read_str('Dropoff city: '), read_str('Dropoff ZIP code: '))

    try:
        with console.status('Ending reservation...'):
            completed = reservation_api.end(res_id, dropoff, token)
    except HTTPError as e:
        if e.status_code == 409:
            print_error('Reservation cannot be ended.')
        elif e.status_code == 400:
            print_error('Invalid dropoff address.')
        else:
            print_error(f'Could not end reservation: {e}')
        return

    total = _format_cents(completed.get('total_cents'))
    console.print(
        f"[bold green]Reservation #{res_id} completed![/] "
        f"Total: {escape(total)} | New vehicle location: {escape(str(dropoff))}"
    )
