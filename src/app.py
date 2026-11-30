import os

from dotenv import load_dotenv
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from valid8 import ValidationError

from domain import (
    AuthToken,
    Brand,
    CarPlate,
    Email,
    LoginPassword,
    ModelName,
    Password,
    PersonName,
    PhoneNumber,
    UserProfile,
    Vehicle,
)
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


def read_password(prompt: str = '') -> str:
    return console.input(prompt, password=True)


def print_error(message: str) -> None:
    console.print(f'[bold red]Error:[/] {escape(message)}')


def parse_vehicle(data: dict) -> Vehicle:
    return Vehicle(
        brand=Brand(data["brand"]),
        model=ModelName(data["model"]),
        plate=CarPlate(data["plate"]),
        address=data["address"],
    )


def parse_user_profile(data: dict) -> UserProfile:
    return UserProfile(
        name=PersonName(data["name"]),
        surname=PersonName(data["surname"]),
        email=Email(data["email"]),
        phone=PhoneNumber(data["phone"]) if data.get("phone") else None,
    )


def fetch_profile(token: AuthToken) -> UserProfile | None:
    try:
        with HTTPClient(token=token) as client:
            data = client.get(f"{API_URL}/auth/user/")
        if isinstance(data, dict):
            return parse_user_profile(data)
    except (HTTPError, KeyError, TypeError, ValueError, ValidationError):
        return None
    return None


def show_vehicles(token: AuthToken | None = None):
    try:
        with console.status('Loading vehicles...'):
            with HTTPClient(token=token) as client:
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


def show_profile(token: AuthToken) -> None:
    try:
        with console.status('Loading profile...'):
            with HTTPClient(token=token) as client:
                data = client.get(f"{API_URL}/auth/user/")
        if not isinstance(data, dict):
            print_error('The server returned an invalid response.')
            return
        profile = parse_user_profile(data)
    except HTTPError as e:
        print_error(f'Could not load profile: {e}')
        return
    except (KeyError, TypeError, ValueError, ValidationError) as e:
        print_error(f'Invalid profile data: {e}')
        return

    table = Table(title='My profile', box=box.ROUNDED, header_style='bold cyan', show_header=False)
    table.add_column('Field', style='bold cyan')
    table.add_column('Value')
    table.add_row('Name', f'{profile.name} {profile.surname}')
    table.add_row('Email', str(profile.email))
    table.add_row('Phone', str(profile.phone) if profile.phone else '-')
    console.print(table)


def not_implemented():
    console.print('[dim]Not implemented yet.[/]')


class App:
    def __init__(self, is_admin: bool = False):
        self.__running = True
        self.__is_admin = is_admin
        self.__token: AuthToken | None = None
        self.__user: UserProfile | None = None
        self.__admin_entries = [
            ('Add a vehicle', not_implemented),
        ] if is_admin else []
        self.__menu = self.__build_menu()

    def __stop(self):
        self.__running = False

    def __current_user_entries(self):
        if self.__token is None:
            return [
                ('Login', self.__login),
                ('Register', self.__register),
                ('Show the list of vehicles available for booking', self.__show_vehicles),
                ('Exit', self.__stop),
            ]
        return [
            ('Show the list of vehicles available for booking', self.__show_vehicles),
            ('Show my profile', self.__show_profile),
            ('Logout', self.__logout),
            ('Exit', self.__stop),
        ]

    def __build_menu(self):
        builder = Menu.builder(MenuHeader('Main menu'))
        for label, action in self.__current_user_entries() + self.__admin_entries:
            builder = builder.with_entry(label, action)
        return builder.build()

    def __show_vehicles(self) -> None:
        show_vehicles(token=self.__token)

    def __show_profile(self) -> None:
        if self.__token is None:
            print_error('You must be logged in to view your profile.')
            return
        show_profile(self.__token)

    def __login(self) -> None:
        email = Email(console.input('[bold cyan]Email:[/] '))
        password = LoginPassword(read_password('[bold cyan]Password:[/] '))

        try:
            with console.status('Signing in...'):
                with HTTPClient() as client:
                    resp = client.post(
                        f"{API_URL}/auth/login/",
                        json_body={"email": str(email), "password": password.value},
                    )
        except HTTPError as e:
            if e.status_code in (400, 401, 403):
                print_error('Invalid credentials.')
            else:
                print_error(f'Could not log in: {e}')
            return

        key = resp.get("key") if isinstance(resp, dict) else None
        if not isinstance(key, str):
            print_error('The server returned an invalid response.')
            return

        self.__token = AuthToken(key)
        self.__user = fetch_profile(self.__token)
        self.__menu = self.__build_menu()
        if self.__user is not None:
            console.print(f'[bold green]Welcome, {escape(str(self.__user.name))} {escape(str(self.__user.surname))}![/]')
        else:
            console.print('[bold green]Login successful![/]')

    def __register(self) -> None:
        name = PersonName(console.input('[bold cyan]Name:[/] '))
        surname = PersonName(console.input('[bold cyan]Surname:[/] '))
        email = Email(console.input('[bold cyan]Email:[/] '))
        phone = PhoneNumber(console.input('[bold cyan]Phone:[/] '))
        password1 = Password(read_password('[bold cyan]Password:[/] '))
        password2 = read_password('[bold cyan]Confirm password:[/] ')

        if password1.value != password2:
            print_error('Passwords did not match.')
            return

        try:
            with console.status('Creating account...'):
                with HTTPClient() as client:
                    resp = client.post(
                        f"{API_URL}/auth/registration/",
                        json_body={
                            "name": str(name),
                            "surname": str(surname),
                            "email": str(email),
                            "phone": str(phone),
                            "password1": password1.value,
                            "password2": password2,
                        },
                    )
        except HTTPError as e:
            if e.status_code == 400:
                print_error('Unable to complete registration with the provided data.')
            else:
                print_error(f'Could not register: {e}')
            return

        key = resp.get("key") if isinstance(resp, dict) else None
        if not isinstance(key, str):
            print_error('The server returned an invalid response.')
            return

        self.__token = AuthToken(key)
        self.__user = fetch_profile(self.__token)
        self.__menu = self.__build_menu()
        console.print('[bold green]Registration successful![/]')

    def __logout(self) -> None:
        if self.__token is None:
            print_error('You are not logged in.')
            return

        try:
            with console.status('Signing out...'):
                with HTTPClient(token=self.__token) as client:
                    client.post(f"{API_URL}/auth/logout/")
        except HTTPError:
            pass
        finally:
            self.__token = None
            self.__user = None
            self.__menu = self.__build_menu()
        console.print('[bold green]Logged out successfully.[/]')

    def __print_menu(self):
        console.clear()
        lines = self.__menu.textual_menu().strip().splitlines()
        split = len(lines) - len(self.__admin_entries)

        text = Text()
        if self.__user is not None:
            text.append(
                f'Signed in as {self.__user.name} {self.__user.surname} ({self.__user.email})\n\n',
                style='green',
            )
        elif self.__token is not None:
            text.append('Signed in\n\n', style='green')
        else:
            text.append('Not signed in (Guest)\n\n', style='dim')

        text.append('\n'.join(lines[:split]))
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
