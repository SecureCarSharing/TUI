from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.text import Text

console = Console()


class InputMismatchError(Exception):
    pass


def read_int(prompt=''):
    try:
        return int(console.input(prompt))
    except ValueError:
        raise InputMismatchError()


def read_str(prompt=''):
    return console.input(prompt).strip()


def read_id(prompt=''):
    value = read_int(prompt)
    if value <= 0:
        raise ValueError("L'ID deve essere un intero positivo.")
    return value


def print_error(message: str) -> None:
    console.print(f'[bold red]Error:[/] {escape(message)}')


def print_menu(text: Text, title: str) -> None:
    text.highlight_regex(r'(?m)^\d+\)', 'bold cyan')
    console.print(Panel(text, title=f'[bold]{title}[/]', border_style='cyan',
                        box=box.ROUNDED, expand=False, padding=(1, 2)))