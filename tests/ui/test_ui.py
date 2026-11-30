import pytest
import ui
from rich.console import Console
import io
from rich.text import Text


@pytest.fixture
def typed(monkeypatch):
    def install(text):
        prompts = []

        def fake_input(prompt=""):
            prompts.append(prompt)
            return text

        monkeypatch.setattr(ui.console, "input", fake_input)
        return prompts
    return install

@pytest.fixture
def screen(monkeypatch):
    console = Console(file=io.StringIO(), record=True, width=200)
    monkeypatch.setattr(ui, "console", console)
    return console


@pytest.mark.parametrize("text,expected", [["-2",-2], ["7",7], ["2",2], ["-999",-999], ["859",859]])
def test_read_int(typed, text, expected):
    typed(text)
    assert ui.read_int() == expected

@pytest.mark.parametrize("text", ["a","tre",""])
def test_read_int(typed, text):
    typed(text)
    with pytest.raises(ui.InputMismatchError):
        ui.read_int()

@pytest.mark.parametrize("text,expected", [[" Nome Cognome ","Nome Cognome"]])
def test_read_str(typed, text, expected):
    typed(text)
    assert ui.read_str() == expected


@pytest.mark.parametrize("text,expected", [["5",5], ["9",9], ["15",15], ["35",35], ["44",44]])
def test_read_id(typed, text, expected):
    typed(text)
    assert ui.read_id() == expected


@pytest.mark.parametrize("text", ["-5","-1","-0","-1"])
def test_read_id_negative(typed,text):
    typed(text)
    with pytest.raises(ValueError):
        ui.read_id()


@pytest.mark.parametrize("message", [
    "Connessione fallita",
    "[red]rosso[/red]",
    "chiusura [/] orfana",
])
def test_print_error_shows_message_literally(screen, message):
    ui.print_error(message)

    assert screen.export_text().strip() == f"Error: {message}"


def test_print_menu_shows_title_and_items(screen):
    ui.print_menu(Text("1) Lista veicoli\n2) Esci"), "Menu principale")

    output = screen.export_text()
    assert "Menu principale" in output
    assert "1) Lista veicoli" in output
    assert "2) Esci" in output
