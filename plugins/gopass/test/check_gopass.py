"""Standalone gopass plugin contract and mocked adapter checks (never accesses real credentials)."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

PLUGIN_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PLUGIN_DIR.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from plugin_api import Event, HostServices, Toast, load_plugin, validate_view


def main():
    manifest, plugin = load_plugin(PLUGIN_DIR, module_prefix='kite_plugin_test_')
    assert manifest['id'] == 'gopass'

    backend = sys.modules[plugin.__name__ + '.backend']
    with patch.object(backend, '_run', return_value='fixture-only\n') as run:
        assert backend.password('example.com/p1', 'work') == 'fixture-only'
        assert run.call_args.args == ('show', '--password', 'work/example.com/p1')
        assert run.call_args.kwargs['timeout'] == 120

    with patch.object(backend, 'entries', return_value=[]), patch.object(backend, '_run') as run:
        backend.create_entry('example.com/p2', 'fixture-only')
        assert run.call_args.kwargs['input_data'] == 'fixture-only'
        assert run.call_args.kwargs['timeout'] == 120

    # has_remote must ignore gopass's "⚠ Running 'git remote'..." stdout banner.
    with patch.object(backend, 'current_store_path', return_value=''), \
         patch.object(backend, '_run', return_value="⚠ Running 'git remote' in /tmp/store...\n"):
        assert not backend.has_remote()

    with patch.object(backend, 'current_store_path', return_value=''), \
         patch.object(backend, '_run', return_value="⚠ Running 'git remote' in /tmp/store...\norigin\n"):
        assert backend.has_remote()

    # Sync error reporting when no remote is configured.
    with patch.object(backend, 'is_store_initialized', return_value=True), \
         patch.object(backend, 'is_git_repo', return_value=True), \
         patch.object(backend, 'remote_names', return_value=[]):
        try:
            backend.sync()
            raise AssertionError('Expected BackendError when no remote is configured')
        except backend.BackendError as err:
            assert 'remote' in str(err).lower()

    host = HostServices({}, lambda: False)
    with patch.object(plugin, 'entries', return_value=['work/github', 'personal/mail']):
        view = plugin.search('', host)
        validate_view(view)
        assert any('work' in r.title.lower() for r in view.results)
        assert any(a.id == 'setup' for a in view.actions)

    # Missing store triggers Setup Store / Git Sync form with store_path + optional git sync.
    with patch.object(plugin, 'entries', side_effect=backend.StoreNotInitializedError('not initialized')), \
         patch.object(plugin, 'list_gpg_keys', return_value=[('AABBCCDD11223344', 'Test <t@example.com>')]), \
         patch.object(plugin, 'current_store_path', return_value=''):
        setup_view = plugin.search('', host)
        validate_view(setup_view)
        assert len(setup_view.nodes) == 1
        form = setup_view.nodes[0]
        assert form.id == 'setup-form'
        child_ids = {c.id for c in form.children}
        assert {'store_path', 'gpg_key', 'git_sync', 'remote_url'} <= child_ids

    # Submitting setup_store with custom path + remote runs init, git setup, and push.
    with tempfile.TemporaryDirectory() as tmp:
        custom_store = str(Path(tmp) / 'custom-store')
        cmds = []

        def fake_run(*args, **kwargs):
            cmds.append(('gopass', args))
            return ''

        def fake_run_cmd(argv, **kwargs):
            cmds.append(('cmd', tuple(argv)))
            if argv[:2] == ['git', '-C'] and argv[3:5] == ['config', 'user.name']:
                return ('', '', 1)
            if argv[:2] == ['git', '-C'] and argv[3:5] == ['config', 'user.email']:
                return ('', '', 1)
            if argv[:2] == ['git', '-C'] and argv[3:5] == ['status', '--porcelain']:
                return ('A .gpg-id\n', '', 0)
            if argv[:2] == ['git', '-C'] and argv[3:5] == ['rev-parse', '--verify']:
                return ('', '', 1)
            return ('', '', 0)

        with patch.object(backend, 'is_store_initialized', return_value=False), \
             patch.object(backend, 'current_store_path', side_effect=['', '', custom_store, custom_store]), \
             patch.object(backend, 'list_gpg_keys', return_value=[('AABBCCDD11223344', 'Test <t@example.com>')]), \
             patch.object(backend, 'remote_names', return_value=[]), \
             patch.object(backend, '_run', side_effect=fake_run), \
             patch.object(backend, '_run_cmd', side_effect=fake_run_cmd):
            backend.setup_store(
                store='',
                store_path=custom_store,
                gpg_key='AABBCCDD11223344',
                init_git=True,
                remote_url_val='https://example.com/user/pass.git',
            )

        assert any(kind == 'gopass' and 'init' in args and custom_store in args for kind, args in cmds)
        assert any(kind == 'cmd' and argv[:4] == ('git', '-C', custom_store, 'init') for kind, argv in cmds)
        assert any(kind == 'cmd' and argv[:6] == ('git', '-C', custom_store, 'remote', 'add', 'origin') for kind, argv in cmds)
        assert any(kind == 'cmd' and argv[:6] == ('git', '-C', custom_store, 'push', '-u', 'origin') for kind, argv in cmds)

    # Submitting setup-form with invalid remote re-renders form with error instead of crashing.
    with patch.object(plugin, 'is_store_initialized', return_value=False), \
         patch.object(plugin, 'list_gpg_keys', return_value=[('AABBCCDD11223344', 'Test <t@example.com>')]), \
         patch.object(plugin, 'current_store_path', return_value=''):
        err_view = plugin.handle_event(Event('setup-form', 'submit', {
            'inputs': {
                'store_path': '/tmp/test-store',
                'gpg_key': 'Test <t@example.com> [AABBCCDD11223344]',
                'git_sync': 'Enable Git sync',
                'remote_url': 'bad remote with spaces',
            },
        }), host)
        validate_view(err_view)
        assert err_view.nodes and err_view.nodes[0].props['error']

    # Sync error in handle_event points user to Alt+S setup.
    with patch.object(plugin, 'sync', side_effect=backend.BackendError('No Git remote configured for this store.')):
        toast = plugin.handle_event(Event('sync', 'activate', {}), host)
        assert isinstance(toast, Toast)
        assert toast.tone == 'error'
        assert 'Alt+S' in toast.message

    # Setup form keeps gpg_key available even when an existing store is initialized,
    # so switching store_path to a new location can still initialize it.
    with patch.object(plugin, 'is_store_initialized', return_value=True), \
         patch.object(plugin, 'current_store_path', return_value='/tmp/existing-store'), \
         patch.object(plugin, 'remote_url', return_value=''), \
         patch.object(plugin, 'is_git_repo', return_value=True), \
         patch.object(plugin, 'list_gpg_keys', return_value=[('AABBCCDD11223344', 'Test <t@example.com>')]):
        ready_setup = plugin.handle_event(Event('setup', 'activate', {}), host)
        validate_view(ready_setup)
        ready_ids = {c.id for c in ready_setup.nodes[0].children}
        assert {'store_path', 'gpg_key', 'git_sync', 'remote_url'} <= ready_ids

    # list_gpg_keys skips revoked/expired keys and falls back to fpr when sec[4] is empty.
    colon_sample = (
        'sec:r:4096:1:DEAD0000DEAD0000:1700000000::::::scESC:\n'
        'uid:r::::1700000000::0000::Revoked <rev@example.com>:\n'
        'sec:u:255:22::1700000001::::::scESC:\n'
        'fpr:::::::::0123456789ABCDEF0123456789ABCDEF01234567:\n'
        'uid:u::::1700000001::0000::Active <act@example.com>:\n'
        'ssb:u:255:18:SUBKEY0000000001:1700000001::::::e:\n'
        'fpr:::::::::FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF:\n'
    )
    with patch.object(backend.shutil, 'which', return_value='/usr/bin/gpg'), \
         patch.object(backend, '_run_cmd', return_value=(colon_sample, '', 0)):
        parsed_keys = backend.list_gpg_keys()
        assert parsed_keys == [('0123456789ABCDEF0123456789ABCDEF01234567', 'Active <act@example.com>')]

    # setup_store accepts space-grouped fingerprints and Name <email> UIDs, rejecting invalid flags.
    with tempfile.TemporaryDirectory() as tmp:
        new_store = str(Path(tmp) / 'spaced-fp-store')
        init_calls = []
        with patch.object(backend, 'is_store_initialized', return_value=True), \
             patch.object(backend, 'current_store_path', return_value='/tmp/old-store'), \
             patch.object(backend, 'list_gpg_keys', return_value=[('AABBCCDD11223344', 'Test <t@example.com>')]), \
             patch.object(backend, '_run', side_effect=lambda *args, **kwargs: init_calls.append(args) or ''):
            backend.setup_store(
                store='',
                store_path=new_store,
                gpg_key='AABB CCDD 1122 3344',
                init_git=False,
            )
            assert init_calls and init_calls[-1][-1] == 'AABBCCDD11223344'

            uid_store = str(Path(tmp) / 'uid-store')
            backend.setup_store(
                store='',
                store_path=uid_store,
                gpg_key='Test User <test@example.com>',
                init_git=False,
            )
            assert init_calls[-1][-1] == 'Test User <test@example.com>'

            try:
                backend.setup_store(store='', store_path=uid_store, gpg_key='--bad-flag', init_git=False)
                raise AssertionError('Expected ValueError for leading dash gpg_key')
            except ValueError:
                pass

    print('All gopass plugin checks passed; no real credentials accessed')


if __name__ == '__main__':
    main()
