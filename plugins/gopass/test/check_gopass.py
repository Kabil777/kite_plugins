"""Standalone gopass plugin contract and mocked adapter checks (never accesses real credentials)."""
from pathlib import Path
import sys
from unittest.mock import patch

PLUGIN_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PLUGIN_DIR.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from plugin_api import HostServices, load_plugin, validate_view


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

    host = HostServices({}, lambda: False)
    with patch.object(plugin, 'entries', return_value=['work/github', 'personal/mail']):
        view = plugin.search('', host)
        validate_view(view)
        assert any('work' in r.title.lower() for r in view.results)

    print('All gopass plugin checks passed; no real credentials accessed')


if __name__ == '__main__':
    main()
