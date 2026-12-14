"""gopass CLI adapter; secrets travel only over stdin/stdout, never argv."""
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time


class BackendError(RuntimeError):
    pass


class StoreNotInitializedError(BackendError):
    pass


def _path(name, label):
    if (not isinstance(name, str) or not name or len(name) > 512 or name.startswith('/')
            or '\\' in name or '\0' in name or '\n' in name
            or any(part in ('', '.', '..') or part.startswith('-') for part in name.split('/'))):
        raise ValueError(f'Invalid gopass {label}')
    return name


def _validate_store_path(raw_path):
    if not isinstance(raw_path, str):
        raise ValueError('Invalid store path')
    cleaned = raw_path.strip()
    if not cleaned or len(cleaned) > 1024 or '\0' in cleaned or '\n' in cleaned or '\r' in cleaned:
        raise ValueError('Invalid store path')
    expanded = os.path.expanduser(cleaned)
    if not os.path.isabs(expanded) or expanded.startswith('-'):
        raise ValueError('Store path must be an absolute path or start with ~')
    return os.path.normpath(expanded)


def _validate_remote_url(url):
    if not isinstance(url, str):
        raise ValueError('Invalid Git remote URL')
    cleaned = url.strip()
    if (not cleaned or len(cleaned) > 1024 or cleaned.startswith('-')
            or any(ch.isspace() or ord(ch) < 32 for ch in cleaned)
            or cleaned.startswith('ext::')):
        raise ValueError('Invalid Git remote URL (no spaces, control characters, or leading dashes)')
    if not (
        '://' in cleaned
        or re.match(r'^[^/@:\s]+@[^:\s]+:.+', cleaned)
        or cleaned.startswith('/')
        or cleaned.startswith('~')
    ):
        raise ValueError('Git remote URL must be an SSH/HTTPS/file URL or path')
    return os.path.expanduser(cleaned) if cleaned.startswith('~') else cleaned


def _clean_error_detail(stderr_text, stdout_text):
    for chunk in (stderr_text or '', stdout_text or ''):
        for raw_line in chunk.splitlines():
            line = raw_line.strip()
            if not line or line.startswith('⚠ Running '):
                continue
            line = re.sub(r'^❌\s*', '', line).strip()
            if line:
                return line[:220]
    return ''


def _run_cmd(argv, input_data=None, timeout=5, cancelled=lambda: False, cwd=None, check=True):
    binary = argv[0]
    if not shutil.which(binary):
        raise BackendError(f'{os.path.basename(binary)} executable not found.')
    if cancelled():
        raise BackendError('Operation cancelled.')
    try:
        with subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            errors='replace',
            cwd=cwd,
            start_new_session=True,
        ) as process:
            deadline = time.monotonic() + timeout
            while True:
                stopped = cancelled()
                if stopped or time.monotonic() >= deadline:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.communicate()
                    raise BackendError(
                        'Operation cancelled.'
                        if stopped
                        else f'{os.path.basename(binary)} timed out after {timeout} seconds. Check pinentry or SSH authentication.'
                    )
                try:
                    output, err = process.communicate(input_data, timeout=min(.2, deadline - time.monotonic()))
                    break
                except subprocess.TimeoutExpired:
                    input_data = None
            if check and process.returncode:
                detail = _clean_error_detail(err, output)
                combined = f'{err}\n{output}'.casefold()
                if os.path.basename(binary) == 'gopass':
                    if process.returncode == 6 or 'not initialized' in combined:
                        raise StoreNotInitializedError(detail or 'gopass password store is not initialized.')
                    if process.returncode == 11:
                        raise BackendError('gopass decryption failed (exit 11); check GPG/age key access or pinentry.')
                raise BackendError(detail or f'{os.path.basename(binary)} failed (exit {process.returncode}).')
            return output, err, process.returncode
    except OSError as error:
        raise BackendError(f'{os.path.basename(binary)} could not be executed.') from error


def _run(*args, input_data=None, timeout=5, cancelled=lambda: False):
    binary = os.environ.get('GOPASS_BIN', 'gopass')
    if not shutil.which(binary):
        raise BackendError('gopass executable not found. Install gopass or set GOPASS_BIN.')
    output, _, _ = _run_cmd([binary, *args], input_data=input_data, timeout=timeout, cancelled=cancelled)
    return output


def _store_path(entry, store):
    entry = _path(entry, 'entry')
    store = _path(store, 'store') if store else ''
    return f'{store}/{entry}' if store else entry


def default_store_path(store=''):
    data_home = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    name = _path(store, 'store') if store else 'root'
    return os.path.join(data_home, 'gopass', 'stores', name)


def current_store_path(store='', cancelled=lambda: False):
    store = _path(store, 'store') if store else ''
    binary = os.environ.get('GOPASS_BIN', 'gopass')
    if not shutil.which(binary):
        return ''
    if store:
        out, _, rc = _run_cmd([binary, 'mounts'], cancelled=cancelled, check=False)
        if rc != 0:
            return ''
        for line in out.splitlines():
            m = re.match(r'^([^\s(]+)\s+\((.+)\)\s*$', line.strip())
            if m and m.group(1) == store:
                return os.path.expanduser(m.group(2).strip())
        return ''
    out, _, rc = _run_cmd([binary, 'config', 'mounts.path'], cancelled=cancelled, check=False)
    if rc != 0:
        return ''
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith('⚠'):
            continue
        if line.startswith('mounts.path = '):
            line = line.split('=', 1)[1].strip()
        return os.path.expanduser(line)
    return ''


def is_store_initialized(store='', cancelled=lambda: False):
    try:
        entries(store, cancelled)
        return True
    except StoreNotInitializedError:
        return False


def entries(store='', cancelled=lambda: False):
    store = _path(store, 'store') if store else ''
    args = ['ls', '--flat']
    if store:
        args.extend(['--strip-prefix', store])
    return [line.strip() for line in _run(*args, cancelled=cancelled).splitlines() if line.strip()]


def password(entry, store='', cancelled=lambda: False):
    secret = _run('show', '--password', _store_path(entry, store),
                  timeout=120, cancelled=cancelled).rstrip('\n')
    if not secret or len(secret) > 4096:
        raise BackendError('gopass returned an empty or oversized password.')
    return secret


def create_entry(entry, secret, store='', cancelled=lambda: False):
    path = _store_path(entry, store)
    if not isinstance(secret, str) or not secret or len(secret) > 4096 or '\0' in secret:
        raise ValueError('Password must contain 1–4096 characters and no NUL bytes')
    if entry in entries(store, cancelled):
        raise BackendError('That gopass entry already exists.')
    _run('insert', path, input_data=secret, timeout=120, cancelled=cancelled)


def _strip_gopass_git_banners(text):
    return [
        line.strip()
        for line in (text or '').splitlines()
        if line.strip() and not line.strip().startswith("⚠ Running 'git ")
    ]


def is_git_repo(store='', cancelled=lambda: False):
    sdir = current_store_path(store, cancelled)
    if sdir:
        return os.path.isdir(os.path.join(sdir, '.git'))
    args = ['git']
    if store:
        args.extend(['--store', _path(store, 'store')])
    binary = os.environ.get('GOPASS_BIN', 'gopass')
    if not shutil.which(binary):
        return False
    out, _, rc = _run_cmd([binary, *args, 'rev-parse', '--is-inside-work-tree'], cancelled=cancelled, check=False)
    return rc == 0 and any(line == 'true' for line in _strip_gopass_git_banners(out))


def remote_names(store='', cancelled=lambda: False):
    sdir = current_store_path(store, cancelled)
    if sdir and os.path.isdir(os.path.join(sdir, '.git')):
        out, _, rc = _run_cmd(['git', '-C', sdir, 'remote'], cancelled=cancelled, check=False)
        return [line.strip() for line in out.splitlines() if line.strip()] if rc == 0 else []
    args = ['git']
    if store:
        args.extend(['--store', _path(store, 'store')])
    out = _run(*args, 'remote', cancelled=cancelled)
    return _strip_gopass_git_banners(out)


def has_remote(store='', cancelled=lambda: False):
    return bool(remote_names(store, cancelled))


def remote_url(store='', remote='origin', cancelled=lambda: False):
    sdir = current_store_path(store, cancelled)
    if sdir and os.path.isdir(os.path.join(sdir, '.git')):
        out, _, rc = _run_cmd(['git', '-C', sdir, 'remote', 'get-url', remote], cancelled=cancelled, check=False)
        return out.strip() if rc == 0 else ''
    args = ['git']
    if store:
        args.extend(['--store', _path(store, 'store')])
    binary = os.environ.get('GOPASS_BIN', 'gopass')
    if not shutil.which(binary):
        return ''
    out, _, rc = _run_cmd([binary, *args, 'remote', 'get-url', remote], cancelled=cancelled, check=False)
    lines = _strip_gopass_git_banners(out)
    return lines[0] if rc == 0 and lines else ''


def list_gpg_keys(cancelled=lambda: False):
    if not shutil.which('gpg'):
        return []
    out, _, rc = _run_cmd(['gpg', '--list-secret-keys', '--with-colons'], cancelled=cancelled, check=False)
    if rc != 0:
        return []
    keys = []
    cur_id = ''
    skip_key = False
    in_sec = False
    for raw in out.splitlines():
        parts = raw.split(':')
        rec = parts[0]
        if rec == 'sec':
            if cur_id and not skip_key:
                keys.append((cur_id, cur_id))
            validity = parts[1] if len(parts) > 1 else ''
            skip_key = validity in ('r', 'e', 'd')
            in_sec = not skip_key
            cur_id = (parts[4].strip() if len(parts) > 4 else '') if in_sec else ''
        elif rec == 'ssb':
            in_sec = False
        elif rec == 'fpr' and in_sec and not skip_key and not cur_id and len(parts) > 9:
            cur_id = parts[9].strip()
        elif rec == 'uid' and cur_id and not skip_key and len(parts) > 9:
            validity = parts[1] if len(parts) > 1 else ''
            if validity in ('r', 'e', 'd'):
                continue
            uid = parts[9].strip()
            if uid:
                keys.append((cur_id, uid))
                cur_id = ''
    if cur_id and not skip_key:
        keys.append((cur_id, cur_id))
    return keys


def _normalize_gpg_key_input(raw_key):
    val = (raw_key or '').strip()
    if not val or any(ord(ch) < 32 or ord(ch) == 127 for ch in val) or val.startswith('-'):
        raise ValueError('Select or provide a valid GPG key ID to initialize the password store.')
    compact = re.sub(r'\s+', '', val)
    hex_body = compact[2:] if compact.lower().startswith('0x') else compact
    if 8 <= len(hex_body) <= 64 and all(ch in '0123456789abcdefABCDEF' for ch in hex_body):
        return compact
    return val


def _parse_uid_identity(uid):
    m = re.match(r'^(.*?)\s*<([^>\s]+)>\s*$', uid or '')
    if m:
        name = m.group(1).strip() or 'KITE Gopass'
        email = m.group(2).strip()
        return name, email
    return (uid.strip() or 'KITE Gopass'), 'gopass@localhost'


def _ensure_git_repo(store_dir, fallback_uid='', cancelled=lambda: False):
    if not os.path.isdir(os.path.join(store_dir, '.git')):
        _run_cmd(['git', '-C', store_dir, 'init'], timeout=15, cancelled=cancelled)
    name_out, _, name_rc = _run_cmd(['git', '-C', store_dir, 'config', 'user.name'], cancelled=cancelled, check=False)
    email_out, _, email_rc = _run_cmd(['git', '-C', store_dir, 'config', 'user.email'], cancelled=cancelled, check=False)
    if name_rc != 0 or not name_out.strip() or email_rc != 0 or not email_out.strip():
        name, email = _parse_uid_identity(fallback_uid)
        if name_rc != 0 or not name_out.strip():
            _run_cmd(['git', '-C', store_dir, 'config', 'user.name', name], cancelled=cancelled)
        if email_rc != 0 or not email_out.strip():
            _run_cmd(['git', '-C', store_dir, 'config', 'user.email', email], cancelled=cancelled)
    status_out, _, _ = _run_cmd(['git', '-C', store_dir, 'status', '--porcelain'], cancelled=cancelled)
    _, _, head_rc = _run_cmd(['git', '-C', store_dir, 'rev-parse', '--verify', 'HEAD'], cancelled=cancelled, check=False)
    if status_out.strip() or head_rc != 0:
        _run_cmd(['git', '-C', store_dir, 'add', '-A'], timeout=30, cancelled=cancelled)
        status2, _, _ = _run_cmd(['git', '-C', store_dir, 'status', '--porcelain'], cancelled=cancelled)
        if status2.strip():
            _run_cmd(['git', '-C', store_dir, 'commit', '-m', 'Initialize gopass store'], timeout=30, cancelled=cancelled)


def _push_if_no_upstream(store_dir, remote='origin', cancelled=lambda: False):
    _, _, head_rc = _run_cmd(['git', '-C', store_dir, 'rev-parse', '--verify', 'HEAD'], cancelled=cancelled, check=False)
    if head_rc != 0:
        return False
    _, _, up_rc = _run_cmd(
        ['git', '-C', store_dir, 'rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}'],
        cancelled=cancelled,
        check=False,
    )
    if up_rc != 0:
        _run_cmd(['git', '-C', store_dir, 'push', '-u', remote, 'HEAD'], timeout=120, cancelled=cancelled)
        return True
    return False


def setup_store(store='', store_path='', gpg_key='', init_git=True, remote_url_val='', cancelled=lambda: False):
    store = _path(store, 'store') if store else ''
    target_dir = _validate_store_path(store_path) if store_path.strip() else (current_store_path(store, cancelled) or default_store_path(store))
    clean_remote = _validate_remote_url(remote_url_val) if remote_url_val.strip() else ''
    want_git = bool(init_git or clean_remote)

    raw_key = (gpg_key or '').strip()
    keys = list_gpg_keys(cancelled)
    uid_for_key = next(
        (uid for kid, uid in keys if kid.casefold() == raw_key.casefold() or uid.casefold() == raw_key.casefold()),
        '',
    )

    already_init = is_store_initialized(store, cancelled)
    existing_dir = current_store_path(store, cancelled)
    has_existing_gpg_id = os.path.isfile(os.path.join(target_dir, '.gpg-id'))

    if not already_init or os.path.normpath(existing_dir or '') != os.path.normpath(target_dir):
        if has_existing_gpg_id:
            if store:
                if existing_dir:
                    _run('mounts', 'remove', store, timeout=15, cancelled=cancelled)
                _run('mounts', 'add', store, target_dir, timeout=15, cancelled=cancelled)
            else:
                _run('config', 'mounts.path', target_dir, timeout=15, cancelled=cancelled)
        else:
            clean_key = _normalize_gpg_key_input(raw_key)
            if not uid_for_key:
                uid_for_key = next(
                    (uid for kid, uid in keys if kid.casefold() == clean_key.casefold() or uid.casefold() == clean_key.casefold()),
                    '',
                )
            os.makedirs(target_dir, mode=0o700, exist_ok=True)
            args = ['--yes', 'init', '--crypto', 'gpgcli', '--storage', 'gitfs' if want_git else 'fs', '--path', target_dir]
            if store:
                args.extend(['--store', store])
            args.append(clean_key)
            _run(*args, timeout=120, cancelled=cancelled)

    actual_dir = current_store_path(store, cancelled) or target_dir
    if want_git:
        _ensure_git_repo(actual_dir, uid_for_key or (keys[0][1] if keys else ''), cancelled)
        if clean_remote:
            remotes = remote_names(store, cancelled)
            if 'origin' in remotes:
                _run_cmd(['git', '-C', actual_dir, 'remote', 'set-url', 'origin', clean_remote], timeout=15, cancelled=cancelled)
            else:
                _run_cmd(['git', '-C', actual_dir, 'remote', 'add', 'origin', clean_remote], timeout=15, cancelled=cancelled)
            _run_cmd(['git', '-C', actual_dir, 'push', '-u', 'origin', 'HEAD'], timeout=120, cancelled=cancelled)


def sync(store='', cancelled=lambda: False):
    store = _path(store, 'store') if store else ''
    if not is_store_initialized(store, cancelled):
        raise StoreNotInitializedError('gopass password store is not initialized.')
    if not is_git_repo(store, cancelled):
        raise BackendError('Store has no Git repository configured.')
    remotes = remote_names(store, cancelled)
    if not remotes:
        raise BackendError('No Git remote configured for this store.')
    sdir = current_store_path(store, cancelled)
    pushed_initial = _push_if_no_upstream(sdir, remotes[0], cancelled) if sdir else False
    args = ['sync']
    if store:
        args.extend(['--store', store])
    output = _run(*args, timeout=120, cancelled=cancelled)
    if 'Skipped (no remote)' in output and not pushed_initial:
        raise BackendError('gopass skipped sync because no remote is configured.')


if __name__ == '__main__':
    # Runnable adapter check; mocks all CLI calls and never accesses a real store.
    from unittest.mock import patch
    with patch(__name__ + '._run', return_value='fixture-only\n') as run:
        assert password('example.com/p1', 'work') == 'fixture-only'
        assert run.call_args.args == ('show', '--password', 'work/example.com/p1')
        assert run.call_args.kwargs['timeout'] == 120
    with patch(__name__ + '.entries', return_value=[]), patch(__name__ + '._run') as run:
        create_entry('example.com/p2', 'fixture-only')
        assert run.call_args.kwargs['input_data'] == 'fixture-only'
        assert run.call_args.kwargs['timeout'] == 120
    with patch(__name__ + '.current_store_path', return_value=''), \
         patch(__name__ + '._run', return_value="⚠ Running 'git remote' in /tmp/store...\n"):
        assert not has_remote()
    print('Gopass adapter check OK; no real credentials accessed')
