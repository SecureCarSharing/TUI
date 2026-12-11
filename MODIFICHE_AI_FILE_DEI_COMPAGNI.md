# Modifiche ai file dei compagni

Qui Francesco M. registra **ogni** modifica fatta a file scritti da altri, solo quando era l'unica soluzione: cosa è cambiato, perché e come si collega al vostro codice. Se qualcosa non vi torna, ditelo nel gruppo.

## `src/app.py` (Samuele, FSorax) – 10/12
Prenotazione e avvio della corsa (punti 2 e 3) stanno in file nostri: `src/booking_api.py`, `src/booking_views.py`, test in `tests/reservations/test_booking_*.py`. In `app.py` cambiano solo 2 righe:

| Riga | Cosa | Perché |
|---|---|---|
| `from booking_views import book_vehicle` | import | collega il nostro flusso al menu |
| voce 0 `'Show the list of vehicles available for booking'` | la lambda chiama `book_vehicle` invece di `show_vehicles` | etichetta invariata. Il flusso mostra la tabella dei veicoli disponibili (`list_available_vehicles` di Ilenia, solo importata) e chiede l'ID da prenotare (vuoto = indietro). Se hai già una prenotazione aperta propone di avviare la corsa |

**Perché non una voce nuova**: i test di `test_app_auth.py`, `test_app_roles.py` e `test_reservation_views.py` fissano gli indici dei menu (Logout "3", Exit "4", admin "5"/"7", sottomenu 0–2). Una voce in più li avrebbe rotti, e i vostri test non li tocchiamo.

**@FSorax**: `show_vehicles` resta com'era (stessi test, coverage invariata), ma dal menu ora si arriva al nostro flusso, che mostra comunque la lista dei disponibili. Se preferite un'altra soluzione, parliamone.

**@Samuele**: l'import `show_vehicles` resta in `app.py` di proposito. Toglierlo toccherebbe la riga accanto a quella che aggiungi in `feat/roles-and-end-reservation` (`from user_admin_views import manage_users`), con un conflitto. Il merge del tuo branch è stato verificato con `git merge-tree`: nessun conflitto.

Nessun test dei compagni è stato modificato.
