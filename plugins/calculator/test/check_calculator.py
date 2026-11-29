"""Standalone checks for the Raycast-compatible KITE Calculator plugin."""
from pathlib import Path
import sys

from types import SimpleNamespace
import tempfile

PLUGIN_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PLUGIN_DIR.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from plugin_api import load_plugin, validate_view
from plugins.calculator import currency as calc_currency


def main():
    _, plugin = load_plugin(PLUGIN_DIR, module_prefix='kite_plugin_test_')

    for q, expected in [
        ('25 * 4', ('100',)),
        ('32% of 5', ('8/5', '1.6')),
        ('19m + 47%', ('27930000',)),
        ('3.3 to nearest quarter', ('3.25',)),
        ('2 inches in px at 72 ppi', ('144 px',)),
        ('5:00 min/km in km/h', ('12.00 km/h',)),
        ('molar mass of C6H12O6', ('180.156 g/mol',)),
        ('speed of light in km/s', ('299,792.458 km/s',)),
        ('contrast #fff on #000', ('21.0:1 AAA',)),
        ('monday in 3 weeks', None),
        ('100 usd in gbp', None),
        ('now in UTC', None),
        ('1+', ('1',)),
        ('2 + 3 *', ('5',)),
        ('sqrt(', ('…',)),
    ]:
        view = plugin.search(q, None)
        validate_view(view)
        assert len(view.results) == 1, f'Failed query: {q}'
        if expected is not None:
            assert view.results[0].title in expected, f'{q} -> {view.results[0].title!r} not in {expected!r}'

    # Base currency converts bare foreign currency amounts automatically
    eur_host = SimpleNamespace(config={'plugins': {'calculator': {'config': {
        'base_currency': 'EUR', 'enable_live_rates': False,
    }}}})
    eur_view = plugin.search('100 usd', eur_host)
    validate_view(eur_view)
    assert len(eur_view.results) == 1 and eur_view.results[0].title.startswith('€')

    # Atomic cache save leaves valid JSON without temp leftovers
    old_cache_path = calc_currency.CACHE_PATH
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            calc_currency.CACHE_PATH = Path(tmpdir) / 'currency_rates.json'
            calc_currency._save_disk_cache({'usd': 1.0, 'eur': 0.92})
            assert calc_currency.CACHE_PATH.is_file()
            leftovers = [p for p in Path(tmpdir).iterdir() if p.name.startswith('.currency_rates_')]
            assert leftovers == []
    finally:
        calc_currency.CACHE_PATH = old_cache_path

    empty_view = plugin.search('', None)
    assert empty_view.results == () and empty_view.catalog.placeholder == 'Type a calculation…'

    inline_view = plugin.inline('10$', SimpleNamespace(config={'plugins': {'calculator': {'config': {
        'base_currency': 'INR', 'enable_live_rates': False,
    }}}}))
    validate_view(inline_view)
    assert len(inline_view.results) == 1
    assert inline_view.results[0].expression

    nospace_view = plugin.inline('10$to inr', SimpleNamespace(config={'plugins': {'calculator': {'config': {
        'base_currency': 'USD', 'enable_live_rates': False,
    }}}}))
    validate_view(nospace_view)
    assert len(nospace_view.results) == 1 and nospace_view.results[0].title.startswith('₹')

    partial_conv = plugin.inline('10$to in', SimpleNamespace(config={'plugins': {'calculator': {'config': {
        'base_currency': 'USD', 'enable_live_rates': False,
    }}}}))
    validate_view(partial_conv)
    assert len(partial_conv.results) == 1 and partial_conv.results[0].title == '$10'
    print('All calculator plugin tests passed!')


if __name__ == '__main__':
    main()
