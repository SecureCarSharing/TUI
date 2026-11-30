from rich import box
from rich.markup import escape
from rich.table import Table

import auth_api
from domain import (
    AuthToken,
    Email,
    LoginPassword,
    Password,
    PersonName,
    PhoneNumber,
    UserProfile,
)
from http_client import HTTPError
from ui import console, print_error, read_str


def read_password(prompt: str = '') -> str:
    return console.input(prompt, password=True)


def _try_get_profile(token: AuthToken) -> UserProfile | None:
    try:
        return auth_api.get_profile(token)
    except HTTPError:
        return None


def login_view() -> tuple[AuthToken, UserProfile | None] | None:
    email = Email(read_str('[bold cyan]Email:[/] '))
    password = LoginPassword(read_password('[bold cyan]Password:[/] '))

    try:
        with console.status('Signing in...'):
            token = auth_api.login(email, password)
    except HTTPError as e:
        if e.status_code in (400, 401, 403):
            print_error('Invalid credentials.')
        else:
            print_error(f'Could not log in: {e}')
        return None

    user = _try_get_profile(token)
    if user is not None:
        console.print(f'[bold green]Welcome, {escape(str(user.name))} {escape(str(user.surname))}![/]')
    else:
        console.print('[bold green]Login successful![/]')
    return token, user


def register_view() -> tuple[AuthToken, UserProfile | None] | None:
    name = PersonName(read_str('[bold cyan]Name:[/] '))
    surname = PersonName(read_str('[bold cyan]Surname:[/] '))
    email = Email(read_str('[bold cyan]Email:[/] '))
    phone = PhoneNumber(read_str('[bold cyan]Phone:[/] '))
    password1 = Password(read_password('[bold cyan]Password:[/] '))
    password2 = read_password('[bold cyan]Confirm password:[/] ')

    if password1.value != password2:
        print_error('Passwords did not match.')
        return None

    try:
        with console.status('Creating account...'):
            token = auth_api.register(name, surname, email, phone, password1, password2)
    except HTTPError as e:
        if e.status_code == 400:
            print_error('Unable to complete registration with the provided data.')
        else:
            print_error(f'Could not register: {e}')
        return None

    user = _try_get_profile(token)
    console.print('[bold green]Registration successful![/]')
    return token, user


def show_profile(token: AuthToken) -> None:
    try:
        with console.status('Loading profile...'):
            profile = auth_api.get_profile(token)
    except HTTPError as e:
        print_error(f'Could not load profile: {e}')
        return

    table = Table(title='My profile', box=box.ROUNDED, header_style='bold cyan', show_header=False)
    table.add_column('Field', style='bold cyan')
    table.add_column('Value')
    table.add_row('Name', f'{profile.name} {profile.surname}')
    table.add_row('Email', str(profile.email))
    table.add_row('Phone', str(profile.phone) if profile.phone else '-')
    console.print(table)


def logout_view(token: AuthToken) -> None:
    try:
        with console.status('Signing out...'):
            auth_api.logout(token)
    except HTTPError:
        pass
    console.print('[bold green]Logged out successfully.[/]')
