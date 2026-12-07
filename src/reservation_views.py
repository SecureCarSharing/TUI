from rich.markup import escape

import reservation_api
from domain import Address, AuthToken
from http_client import HTTPError
from ui import console, print_error, read_str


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
