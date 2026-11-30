from rich.text import Text
from valid8 import ValidationError

from auth_views import login_view, logout_view, register_view, show_profile
from domain import AuthToken, UserProfile
from http_client import HTTPError
from menu import Menu, MenuHeader
from ui import InputMismatchError, console, print_error, print_menu, read_int
from vehicle_views import manage_vehicle, show_vehicles


class App:
    def __init__(self, is_admin: bool = False):
        self.__running = True
        self.__token: AuthToken | None = None
        self.__user: UserProfile | None = None
        self.__admin_entries = [
            ('View vehicles', show_vehicles),
            ('Manage vehicle', manage_vehicle),
        ] if is_admin else []
        self.__menu = self.__build_menu()

    def __stop(self):
        self.__running = False

    def __current_user_entries(self):
        if self.__token is None:
            return [
                ('Login', self.__login),
                ('Register', self.__register),
                ('Show the list of vehicles available for booking', show_vehicles),
                ('Exit', self.__stop),
            ]
        return [
            ('Show the list of vehicles available for booking', show_vehicles),
            ('Show my profile', self.__show_profile),
            ('Logout', self.__logout),
            ('Exit', self.__stop),
        ]

    def __build_menu(self):
        builder = Menu.builder(MenuHeader('Main menu'))
        for label, action in self.__current_user_entries() + self.__admin_entries:
            builder = builder.with_entry(label, action)
        return builder.build()

    def __login(self) -> None:
        result = login_view()
        if result is not None:
            self.__token, self.__user = result
            self.__menu = self.__build_menu()

    def __register(self) -> None:
        result = register_view()
        if result is not None:
            self.__token, self.__user = result
            self.__menu = self.__build_menu()

    def __show_profile(self) -> None:
        if self.__token is None:
            print_error('You must be logged in to view your profile.')
            return
        show_profile(self.__token)

    def __logout(self) -> None:
        if self.__token is None:
            print_error('You are not logged in.')
            return
        logout_view(self.__token)
        self.__token = None
        self.__user = None
        self.__menu = self.__build_menu()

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
        print_menu(text, 'Car Sharing')

    def __run_once(self):
        self.__print_menu()
        try:
            self.__menu.user_choice(read_int('[bold cyan]Enter your choice:[/] '))
        except InputMismatchError:
            print_error('Invalid input. Please enter a number.')
        except HTTPError as e:
            print_error(str(e))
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
