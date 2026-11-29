from rich import box
from rich.markup import escape
from rich.table import Table
from rich.text import Text
from valid8 import ValidationError

import vehicle_api
from domain import Address, Brand, CarPlate, ModelName, Vehicle
from http_client import HTTPError
from menu import Menu, MenuHeader
from ui import console, print_error, print_menu, read_id, read_int, read_str


def read_vehicle() -> Vehicle:
    brand = Brand(read_str('Marca: '))
    model = ModelName(read_str('Modello: '))
    plate = CarPlate(read_str('Targa: '))
    address = Address(read_str('Via: '), read_str('Città: '), read_str('CAP: '))
    return Vehicle(brand=brand, model=model, plate=plate, address=address)


def show_vehicles():
    try:
        with console.status('Loading vehicles...'):
            items = vehicle_api.list_all()
    except HTTPError as e:
        print_error(f'Could not load vehicles: {e}')
        return

    if not items:
        console.print('[yellow]No vehicles available.[/]')
        return

    table = Table(title='Available vehicles', box=box.ROUNDED, header_style='bold cyan')
    table.add_column('ID', justify='right', style='dim')
    table.add_column('Brand', style='bold')
    table.add_column('Model')
    table.add_column('Plate', style='green')
    table.add_column('Address')

    skipped = []
    for item in items:
        vehicle_id = str(item.get("id", "?"))
        try:
            v = vehicle_api.parse_vehicle(item)
        except (KeyError, TypeError, ValueError, ValidationError) as e:
            skipped.append(f'#{vehicle_id}: {e}')
            continue
        table.add_row(*(Text(str(x)) for x in (vehicle_id, v.brand, v.model, v.plate, v.address)))

    table.caption = f'{table.row_count} vehicle(s)'
    console.print(table)
    for msg in skipped:
        console.print(f'[yellow]Skipped vehicle {escape(msg)}[/]')


def add_vehicle():
    vehicle = read_vehicle()
    with console.status('Salvataggio...'):
        new_id = vehicle_api.create(vehicle)
    shown_id = new_id if new_id is not None else '?'
    console.print(f'[green]Veicolo #{escape(str(shown_id))} aggiunto:[/] {escape(str(vehicle))}')


def edit_vehicle():
    vehicle_id = read_id('ID del veicolo da modificare: ')
    with console.status('Caricamento veicolo...'):
        current = vehicle_api.get(vehicle_id)
    console.print(f'[dim]Attuale:[/] {escape(str(current))}')
    vehicle = read_vehicle()
    with console.status('Salvataggio...'):
        vehicle_api.update(vehicle_id, vehicle)
    console.print(f'[green]Veicolo #{vehicle_id} aggiornato:[/] {escape(str(vehicle))}')


def delete_vehicle():
    vehicle_id = read_id('ID del veicolo da cancellare: ')
    with console.status('Caricamento veicolo...'):
        vehicle = vehicle_api.get(vehicle_id)
    answer = read_str(f'Confermi la cancellazione di #{vehicle_id} ({escape(str(vehicle))})? (s/N) ')
    if answer.lower() != 's':
        console.print('[yellow]Cancellazione annullata.[/]')
        return
    with console.status('Cancellazione...'):
        vehicle_api.delete(vehicle_id)
    console.print(f'[green]Veicolo #{vehicle_id} cancellato.[/]')


def manage_vehicle():
    menu = (Menu.builder(MenuHeader('Cosa vuoi fare?'))
            .with_entry('Aggiunta', add_vehicle)
            .with_entry('Modifica', edit_vehicle)
            .with_entry('Cancellazione', delete_vehicle)
            .with_entry('Indietro', lambda: None)
            .build())
    console.print()
    print_menu(Text(menu.textual_menu().strip()), 'Gestisci Veicolo')
    menu.user_choice(read_int('[bold cyan]Scelta:[/] '))