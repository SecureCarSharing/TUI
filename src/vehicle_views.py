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
    brand = Brand(read_str('Brand: '))
    model = ModelName(read_str('Model: '))
    plate = CarPlate(read_str('Plate: '))
    address = Address(read_str('Street: '), read_str('City: '), read_str('ZIP code: '))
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
    with console.status('Saving...'):
        new_id = vehicle_api.create(vehicle)
    shown_id = new_id if new_id is not None else '?'
    console.print(f'[green]Vehicle #{escape(str(shown_id))} added:[/] {escape(str(vehicle))}')


def edit_vehicle():
    vehicle_id = read_id('ID of the vehicle to edit: ')
    with console.status('Loading vehicle...'):
        current = vehicle_api.get(vehicle_id)
    console.print(f'[dim]Current:[/] {escape(str(current))}')
    vehicle = read_vehicle()
    with console.status('Saving...'):
        vehicle_api.update(vehicle_id, vehicle)
    console.print(f'[green]Vehicle #{vehicle_id} updated:[/] {escape(str(vehicle))}')


def delete_vehicle():
    vehicle_id = read_id('ID of the vehicle to delete: ')
    with console.status('Loading vehicle...'):
        vehicle = vehicle_api.get(vehicle_id)
    answer = read_str(f'Delete vehicle #{vehicle_id} ({escape(str(vehicle))})? (y/N) ')
    if answer.lower() != 'y':
        console.print('[yellow]Deletion cancelled.[/]')
        return
    with console.status('Deleting...'):
        vehicle_api.delete(vehicle_id)
    console.print(f'[green]Vehicle #{vehicle_id} deleted.[/]')


def manage_vehicle():
    menu = (Menu.builder(MenuHeader('What do you want to do?'))
            .with_entry('Add', add_vehicle)
            .with_entry('Edit', edit_vehicle)
            .with_entry('Delete', delete_vehicle)
            .with_entry('Back', lambda: None)
            .build())
    console.print()
    print_menu(Text(menu.textual_menu().strip()), 'Manage vehicle')
    menu.user_choice(read_int('[bold cyan]Enter your choice:[/] '))