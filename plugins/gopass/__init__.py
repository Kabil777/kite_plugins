"""Vault-first password browser. Vault labels never change underlying entry paths."""
from dataclasses import replace
from hashlib import sha256
import re
from plugin_api import Action, Catalog, Event, MenuAction, Node, Result, Toast, View, plugin_config
from .backend import (
    BackendError,
    StoreNotInitializedError,
    create_entry,
    current_store_path,
    default_store_path,
    entries,
    is_git_repo,
    is_store_initialized,
    list_gpg_keys,
    password,
    remote_url,
    setup_store,
    sync,
)

_GIT_ENABLE = 'Enable Git sync'
_GIT_LOCAL_ONLY = 'Local only (no Git)'


def _store(host):
    return plugin_config(host, 'gopass').get('store') or host.config.get('gopass', {}).get('store', '')


def _id(kind, value):
    return kind + ':' + sha256(value.encode()).hexdigest()


# ponytail: small offline name rules; unknown names keep native vault/password defaults.
_ICON_RULES = (
    ({'github'}, 'web-browser', '\uf09b'),
    ({'gitlab'}, 'web-browser', '\uf296'),
    ({'bitbucket'}, 'web-browser', '\uf171'),
    ({'google'}, 'web-browser', '\uf1a0'),
    ({'amazon', 'aws'}, 'network-server', '\uf270'),
    ({'microsoft', 'windows', 'azure'}, 'computer', '\uf17a'),
    ({'apple', 'icloud'}, 'computer', '\uf179'),
    ({'linux'}, 'computer', '\uf17c'),
    ({'slack'}, 'internet-chat', '\uf198'),
    ({'telegram'}, 'internet-chat', '\uf1d8'),
    ({'reddit'}, 'web-browser', '\uf1a1'),
    ({'spotify'}, 'multimedia-player', '\uf1bc'),
    ({'steam'}, 'applications-games', '\uf1b6'),
    ({'dropbox'}, 'folder-remote', '\uf16b'),
    ({'email', 'mail', 'gmail', 'outlook', 'protonmail'}, 'mail-unread', '\uf0e0'),
    ({'ssh', 'terminal'}, 'utilities-terminal', '\uf120'),
    ({'server', 'servers', 'hosting'}, 'network-server', '\uf233'),
    ({'wifi', 'wireless'}, 'network-wireless', '\uf1eb'),
    ({'bank', 'banking', 'finance'}, 'x-office-spreadsheet', '\uf19c'),
    ({'work', 'office'}, 'folder-documents', '\uf0b1'),
    ({'personal', 'family'}, 'avatar-default', '\uf007'),
    ({'admin', 'administrator'}, 'security-high', '\uf132'),
    ({'backup', 'recovery'}, 'document-revert', '\uf1cd'),
)


def _name_icon(name, vault=False):
    # Prefer a matching entry name, then inherit its vault/service context. Never fetch favicons.
    for part in reversed(name.casefold().split('/')):
        words = set(re.findall(r'[a-z0-9]+', part))
        for aliases, icon, glyph in _ICON_RULES:
            if words & aliases:
                return icon, glyph
    if '.' in name:
        return 'web-browser', '\uf0ac'
    return ('folder', '\uf187') if vault else ('dialog-password', '\uf084')


def _catalog(domain='', message=''):
    return Catalog(placeholder='Search vaults or passwords…',
                   footer=(message or (f'{domain} · Select a password · Esc back' if domain else 'Select a vault · Esc back'))[:256],
                   heading=(domain or 'Vaults')[:256], empty='No matching passwords', preserve_order=True)


def _menu_actions(host):
    store = _store(host)
    sync_title = 'Sync passwords' if store else 'Sync passwords (all stores)'
    return (
        MenuAction('create', 'Create Password', Action('activate', 'create', push=True),
                   glyph='+', shortcut='Alt+I'),
        MenuAction('sync', sync_title, Action('activate', 'sync'),
                   glyph='\uf021', shortcut='Ctrl+S'),
        MenuAction('setup', 'Setup Store / Git Sync', Action('activate', 'setup', push=True),
                   glyph='\uf013', shortcut='Alt+S'),
    )


def _extract_gpg_key_id(value):
    val = (value or '').strip()
    m = re.search(r'\[([A-Za-z0-9]+)\]\s*$', val)
    return m.group(1) if m else val


def _setup_form(host, store_path='', gpg_key='', git_mode='', remote_val=None, message='', store_ready=None):
    store = _store(host)
    ready = is_store_initialized(store, host.cancelled) if store_ready is None else store_ready
    cur_path = store_path or current_store_path(store, host.cancelled) or default_store_path(store)
    cur_remote = (remote_url(store, 'origin', host.cancelled) if ready else '') if remote_val is None else remote_val
    cur_git = git_mode or (_GIT_ENABLE if (not ready or is_git_repo(store, host.cancelled) or cur_remote) else _GIT_LOCAL_ONLY)

    children = [
        Node('label', 'path-label', {'text': 'Password store path'}),
        Node('text_input', 'store_path', {'text': cur_path, 'placeholder': default_store_path(store)}),
    ]

    err_msg = message
    keys = list_gpg_keys(host.cancelled)
    gpg_label = 'GPG key (used when creating a new store)' if ready else 'GPG key'
    children.append(Node('label', 'gpg-label', {'text': gpg_label}))
    if keys:
        options = tuple(f'{uid} [{kid}]' for kid, uid in keys)
        selected = next((opt for opt in options if opt.endswith(f'[{gpg_key}]')), options[0]) if gpg_key else options[0]
        children.append(Node('select', 'gpg_key', {'options': options, 'value': selected}))
    else:
        children.append(Node('text_input', 'gpg_key', {'text': gpg_key, 'placeholder': 'GPG key ID or email'}))
        if not ready and not err_msg:
            err_msg = 'No GPG secret key detected. Create one with `gpg --full-generate-key` or attach an existing store path.'

    children.extend([
        Node('label', 'git-label', {'text': 'Git sync'}),
        Node('select', 'git_sync', {'options': (_GIT_ENABLE, _GIT_LOCAL_ONLY), 'value': cur_git}),
        Node('label', 'remote-label', {'text': 'Git remote URL (optional — pushes if provided)'}),
        Node('text_input', 'remote_url', {'text': cur_remote, 'placeholder': 'git@github.com:user/passwords.git'}),
    ])

    desc = (
        'Configure your gopass store path, initialize a Git repo, and optionally push to a remote.'
        if ready else
        'No gopass store was found. Initialize a new store or point to an existing one, with optional Git sync.'
    )
    form = Node('form', 'setup-form', {
        'title': 'Setup Gopass Store & Git Sync',
        'description': desc,
        'error': err_msg,
        'submit_text': 'Apply Setup',
    }, children=tuple(children), events={'submit': {}})
    return View(
        title='Passwords',
        nodes=(form,),
        actions=(MenuAction('cancel', 'Back', Action('back', ''), shortcut='Ctrl+G'),),
    )


def _results(query, host, message='', error=''):
    store = _store(host)
    try:
        paths = entries(store, host.cancelled)
    except StoreNotInitializedError:
        return _setup_form(host, store_ready=False)
    except (BackendError, ValueError) as err:
        return View(title='Passwords', error=str(err), actions=_menu_actions(host))

    groups, roots = {}, []
    for path in paths:
        domain, slash, _ = path.partition('/')
        if slash:
            groups.setdefault(domain, []).append(path)
        else:
            roots.append(path)
    folder, slash, term = query.partition('/')
    domain = next((name for name in groups if slash and name.casefold() == folder.casefold()), '')
    rows = []
    if domain:
        matches = [path for path in groups[domain] if term.casefold() in path.split('/', 1)[1].casefold()]
    else:
        needle = query.casefold()
        for name in sorted(groups, key=str.casefold):
            if needle in name.casefold() or any(needle in path.casefold() for path in groups[name]):
                icon, glyph = _name_icon(name, vault=True)
                rows.append(Result(_id('domain', name), name, f'{len(groups[name])} passwords', icon,
                                   Action('query', name + '/', push=True), glyph=glyph, tag='Vault',
                                   keywords=name + ' ' + query))
        matches = [path for path in roots if needle in path.casefold()]
    for path in matches[:100]:
        icon, glyph = _name_icon(path)
        rows.append(Result(_id('entry', path), path.split('/', 1)[1] if domain else path,
                           'Enter to unlock', icon, Action('activate', path, push=True),
                           glyph=glyph, keywords=path, tag=domain[:256]))
    if not paths and not query.strip():
        rows.append(Result('create', 'Create Password', 'Add your first encrypted entry', 'list-add',
                           Action('activate', 'create', push=True), glyph='+', tag='Action'))
        rows.append(Result('setup', 'Setup Store / Git Sync', 'Configure store path, Git repo, or remote',
                           'preferences-system', Action('activate', 'setup', push=True), glyph='\uf013', tag='Setup'))
    return View(title='Passwords', results=tuple(rows[:200]), catalog=_catalog(domain, message),
                error=error, actions=_menu_actions(host))


def search(query, host):
    return _results(query, host)


def _create_form(entry='', message=''):
    form = Node('form', 'create-form', {
        'title': 'Create password',
        'description': 'Save an encrypted entry. Existing entries are never overwritten.',
        'error': message,
        'submit_text': 'Save password',
    }, children=(
        Node('label', 'entry-label', {'text': 'Vault / entry path'}),
        Node('text_input', 'entry', {'text': entry, 'placeholder': 'example.com/account'}),
        Node('label', 'password-label', {'text': 'Password'}),
        Node('text_input', 'password', {'placeholder': 'Password', 'password': True}),
    ), events={'submit': {}})
    return View(title='Passwords', nodes=(form,),
                actions=(MenuAction('cancel', 'Cancel creation', Action('back', ''), shortcut='Ctrl+G'),))


def handle_event(event: Event, host):
    store = _store(host)
    query = event.payload.get('query', '')
    if event.node_id == 'setup' and event.name == 'activate':
        return _setup_form(host)
    if event.node_id == 'setup-form' and event.name == 'submit':
        values = event.payload.get('inputs', {})
        store_path = values.get('store_path', '')
        gpg_key = _extract_gpg_key_id(values.get('gpg_key', ''))
        git_mode = values.get('git_sync', _GIT_ENABLE)
        remote_val = values.get('remote_url', '')
        try:
            setup_store(
                store=store,
                store_path=store_path,
                gpg_key=gpg_key,
                init_git=(git_mode == _GIT_ENABLE),
                remote_url_val=remote_val,
                cancelled=host.cancelled,
            )
        except (BackendError, ValueError) as error:
            return _setup_form(
                host,
                store_path=store_path,
                gpg_key=gpg_key,
                git_mode=git_mode,
                remote_val=remote_val,
                message=str(error),
                store_ready=is_store_initialized(store, host.cancelled),
            )
        summary = 'Store ready and pushed to remote' if remote_val.strip() else 'Password store configured'
        return replace(_results('', host, summary), toast=Toast('Gopass setup complete', summary, tone='success'))
    if event.node_id == 'create' and event.name == 'activate':
        domain = query.split('/', 1)[0] + '/' if '/' in query else ''
        return _create_form(domain)
    if (event.node_id == 'create-form' and event.name == 'submit') or (event.node_id == 'save' and event.name == 'activate'):
        values = event.payload.get('inputs', {})
        entry, secret = values.get('entry', ''), values.get('password', '')
        try:
            create_entry(entry, secret, store, host.cancelled)
        except (BackendError, ValueError) as error:
            return _create_form(entry, str(error))
        return _results(query, host, 'Password entry created')
    if event.node_id == 'sync' and event.name == 'activate':
        try:
            sync(store, host.cancelled)
        except (BackendError, ValueError) as error:
            return Toast('Could not sync passwords', f'{error} Press Alt+S for Setup Store / Git Sync.', 'error')
        return replace(_results(query, host, 'Sync complete'), toast=Toast('Passwords synced', tone='success'))
    if event.name == 'activate' and event.node_id.startswith('entry:'):
        entry = event.payload.get('value', event.node_id)
        try:
            secret = password(entry, store, host.cancelled)
        except (BackendError, ValueError) as error:
            return _results(query, host, error=str(error))
        domain = entry.split('/', 1)[0] if '/' in entry else ''
        return View(title='Passwords', catalog=_catalog(entry, 'Choose a copy action · Esc back'),
                    actions=_menu_actions(host), results=(
            Result('copy-password', 'Copy password', 'Password stays hidden', 'edit-copy',
                   Action('copy', secret), glyph='\uf0c5', keywords=query, tag=domain[:256]),
            Result('copy-path', 'Copy path', 'Entry path without store alias', 'edit-copy', Action('copy', entry),
                   glyph='\uf0c5', keywords=query, tag=domain[:256]),
        ))
    return View(error='Unknown password action')
