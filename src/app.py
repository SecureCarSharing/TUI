import os

from dotenv import load_dotenv
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from valid8 import ValidationError

from domain import Brand, CarPlate, ModelName, Vehicle
from http_client import HTTPClient, HTTPError
from menu import Menu, MenuHeader

load_dotenv()

API_URL = os.environ["API_URL"].rstrip("/")
console = Console()


class InputMismatchError(Exception):
    pass


def read_int(prompt=''):
    try:
        return int(console.input(prompt))
    except ValueError:
        raise InputMismatchError()


def print_error(message: str) -> None:
    console.print(f'[bold red]Error:[/] {escape(message)}')


def parse_vehicle(data: dict) -> Vehicle:
    return Vehicle(
        brand=Brand(data["brand"]),
        model=ModelName(data["model"]),
        plate=CarPlate(data["plate"]),
        address=data["address"],
    )


def show_vehicles():
    try:
        with console.status('Loading vehicles...'):
            with HTTPClient() as client:
                items = client.get(f"{API_URL}/vehicles/")
    except HTTPError as e:
        print_error(f'Could not load vehicles: {e}')
        return

    if not isinstance(items, list):
        print_error('The server returned an invalid response.')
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
            v = parse_vehicle(item)
        except (KeyError, TypeError, ValueError, ValidationError) as e:
            skipped.append(f'#{vehicle_id}: {e}')
            continue
        table.add_row(*(Text(str(x)) for x in (vehicle_id, v.brand, v.model, v.plate, v.address)))

    table.caption = f'{table.row_count} vehicle(s)'
    console.print(table)
    for msg in skipped:
        console.print(f'[yellow]Skipped vehicle {escape(msg)}[/]')


def not_implemented():
    console.print('[dim]Not implemented yet.[/]')


class App:
    def __init__(self, is_admin: bool = False):
        self.__running = True
        self.__user_entries = [
            ('Show the list of vehicles available for booking', show_vehicles),
            ('Exit', self.__stop),
        ]
        self.__admin_entries = [
            ('Add a vehicle', not_implemented),
        ] if is_admin else []
        self.__menu = self.__build_menu()

    def __stop(self):
        self.__running = False

    def __build_menu(self):
        builder = Menu.builder(MenuHeader('Main menu'))
        for label, action in self.__user_entries + self.__admin_entries:
            builder = builder.with_entry(label, action)
        return builder.build()

    def __print_menu(self):
        console.clear()
        lines = self.__menu.textual_menu().strip().splitlines()
        split = len(lines) - len(self.__admin_entries)

        text = Text('\n'.join(lines[:split]))
        if split < len(lines):
            text.append('\n\n── Admin ──\n', style='bold magenta')
            text.append('\n'.join(lines[split:]))
        text.highlight_regex(r'(?m)^\d+\)', 'bold cyan')

        console.print(Panel(text, title='[bold]Car Sharing[/]', border_style='cyan',
                            box=box.ROUNDED, expand=False, padding=(1, 2)))

    def __run_once(self):
        self.__print_menu()
        try:
            self.__menu.user_choice(read_int('[bold cyan]Enter your choice:[/] '))
        except InputMismatchError:
            print_error('Invalid input. Please enter a number.')
        except (ValidationError, ValueError) as e:
            print_error(f'Invalid data: {e}')
        if self.__running:
            console.input('\n[dim]Press Enter to return to the menu...[/]')

    def run(self):
        while self.__running:
            self.__run_once()
        console.print('[bold cyan]Bye![/]')


def main():
    App(is_admin=True).run()


if __name__ == '__main__':
    main()