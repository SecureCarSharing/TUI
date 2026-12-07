from rich import box
from rich.markup import escape
from rich.table import Table
from rich.text import Text

import user_admin_api
from domain import AuthToken, Role
from http_client import HTTPError
from ui import console, print_error, read_id, read_str


def show_users(token: AuthToken) -> None:
    try:
        with console.status('Loading users...'):
            users = user_admin_api.list_all(token)
    except HTTPError as e:
        print_error(f'Could not load users: {e}')
        return

    if not users:
        console.print('[yellow]No users found.[/]')
        return

    table = Table(title='Users', box=box.ROUNDED, header_style='bold cyan')
    table.add_column('ID', justify='right', style='dim')
    table.add_column('Name', style='bold')
    table.add_column('Email')
    table.add_column('Active')
    table.add_column('Roles', style='green')

    for item in users:
        if not isinstance(item, dict):
            continue
        roles = item.get('roles')
        roles_str = ', '.join(str(r) for r in roles) if isinstance(roles, list) and roles else '-'
        full_name = f"{item.get('name', '')} {item.get('surname', '')}".strip() or '-'
        table.add_row(
            Text(str(item.get('id', '?'))),
            Text(full_name),
            Text(str(item.get('email', '-'))),
            Text('Yes' if item.get('is_active') else 'No'),
            Text(roles_str),
        )
    console.print(table)


def manage_users(token: AuthToken) -> None:
    show_users(token)
    answer = read_str('Update roles for a user? (y/N) ')
    if answer.lower() != 'y':
        return

    user_id = read_id('User ID: ')
    raw_roles = read_str('Roles comma-separated (ADMIN, FM, HR or empty): ')
    known = {role.value for role in Role}
    parsed = [r.strip().upper() for r in raw_roles.split(',') if r.strip()]
    if any(r not in known for r in parsed):
        print_error('Invalid role specified. Allowed: ADMIN, FM, HR.')
        return

    try:
        with console.status('Updating user...'):
            updated = user_admin_api.update(user_id, {'roles': sorted(set(parsed))}, token)
    except HTTPError as e:
        if e.status_code == 403:
            print_error('Permission denied for this user or role.')
        else:
            print_error(f'Could not update user: {e}')
        return

    console.print(f"[bold green]User #{user_id} updated:[/] {escape(str(updated.get('roles', [])))}")
