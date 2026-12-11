from rich import box
from rich.markup import escape
from rich.table import Table
from rich.text import Text
from valid8 import ValidationError

from booking_views import book_vehicle
from config import API_URL
from domain import (
    AuthToken,
    Email,
    LoginPassword,
    Password,
    PersonName,
    PhoneNumber,
    Role,
    UserProfile,
)
from http_client import HTTPClient, HTTPError
from menu import Menu, MenuHeader
from reservation_views import end_reservation, manage_reservations, show_my_reservations
from ui import InputMismatchError, console, print_error, print_menu, read_int
from user_admin_views import manage_users
from vehicle_views import http_error_message, manage_vehicle, show_all_vehicles, show_vehicles

FLEET_ROLES = frozenset({Role.ADMIN, Role.FM})
HR_ROLES = frozenset({Role.ADMIN, Role.HR})
RESERVATION_ROLES = frozenset({Role.ADMIN})

ADMIN_SECTION = (
    ('View all vehicles', show_all_vehicles, FLEET_ROLES),
    ('Manage vehicle', manage_vehicle, FLEET_ROLES),
    ('Manage reservations', manage_reservations, RESERVATION_ROLES),
    ('Manage users', manage_users, HR_ROLES),
)


def read_password(prompt: str = '') -> str:
    return console.input(prompt, password=True)


def parse_user_profile(data: dict) -> UserProfile:
    return UserProfile(
        name=PersonName(data["name"]),
        surname=PersonName(data["surname"]),
        email=Email(data["email"]),
        phone=PhoneNumber(data["phone"]) if data.get("phone") else None,
        roles=Role.parse_all(data.get("roles")),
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
    if profile.roles:
        table.add_row('Roles', ', '.join(sorted(role.value for role in profile.roles)))
    console.print(table)


class App:
    def __init__(self):
        self.__running = True
        self.__token: AuthToken | None = None
        self.__user: UserProfile | None = None
        self.__menu = self.__build_menu()

    def __stop(self):
        self.__running = False

    def __current_user_entries(self):
        if self.__token is None:
            return [
                ('Login', self.__login),
                ('Register', self.__register),
                ('Exit', self.__stop),
            ]
        return [
            ('Show the list of vehicles available for booking', lambda: book_vehicle(self.__token)),
            ('Show my reservations', lambda: show_my_reservations(self.__token)),
            ('Show my profile', self.__show_profile),
            ('End active reservation', lambda: end_reservation(self.__token)),
            ('Logout', self.__logout),
            ('Exit', self.__stop),
        ]

    def __admin_entries(self):
        if self.__token is None or self.__user is None:
            return []
        return [
            (label, lambda action=action: action(self.__token))
            for label, action, allowed in ADMIN_SECTION
            if allowed & self.__user.roles
        ]

    def __build_menu(self):
        builder = Menu.builder(MenuHeader('Main menu'))
        for label, action in self.__current_user_entries() + self.__admin_entries():
            builder = builder.with_entry(label, action)
        return builder.build()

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
        split = len(lines) - len(self.__admin_entries())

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
        print_menu(text, 'Car Sharing')

    def __run_once(self):
        self.__print_menu()
        try:
            self.__menu.user_choice(read_int('[bold cyan]Enter your choice:[/] '))
        except InputMismatchError:
            print_error('Invalid input. Please enter a number.')
        except HTTPError as e:
            print_error(http_error_message(e))
        except (ValidationError, ValueError) as e:
            print_error(f'Invalid data: {e}')
        if self.__running:
            console.input('\n[dim]Press Enter to return to the menu...[/]')

    def run(self):
        while self.__running:
            self.__run_once()
        console.print('[bold cyan]Bye![/]')


def main():
    App().run()


if __name__ == '__main__':
    main()
