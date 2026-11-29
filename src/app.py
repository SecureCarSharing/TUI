from rich.text import Text
from valid8 import ValidationError

from http_client import HTTPError
from menu import Menu, MenuHeader
from ui import InputMismatchError, console, print_error, print_menu, read_int
from vehicle_views import manage_vehicle, show_vehicles


class App:
    def __init__(self, is_admin: bool = False):
        self.__running = True
        self.__user_entries = [
            ('Show the list of vehicles available for booking', show_vehicles),
            ('Exit', self.__stop),
        ]
        self.__admin_entries = [
            ('Visualizza Veicoli', show_vehicles),
            ('Gestisci Veicolo', manage_vehicle),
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
        split = len(lines) - len(self.__admin_entries)  # le voci admin sono le ultime righe

        text = Text('\n'.join(lines[:split]))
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