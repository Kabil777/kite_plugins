"""API-v2 Calculator plugin for KITE (Raycast-compatible math, units, currency, dates & colors)."""
from plugin_api import Action, Catalog, Result, View, plugin_config
from .currency import set_currency_settings
from .engine import IncompleteMathInput, calculate, calculate_partial
from .units import set_css_base_px


def search(query, host):
    if host is not None:
        cfg = plugin_config(host, 'calculator') or {}
        if isinstance(cfg, dict):
            if cfg.get('css_base_px'):
                try:
                    set_css_base_px(float(cfg['css_base_px']))
                except (TypeError, ValueError):
                    pass
            set_currency_settings(
                cfg.get('currency_cache_hours', 6),
                cfg.get('enable_live_rates', True),
                cfg.get('base_currency', 'USD'),
            )
    clean = (query or '').strip()
    catalog = Catalog(
        placeholder='Type a calculation…',
        footer='Math, units, currency, timezones, dates & colors',
        heading='Calculator',
        empty='Type a calculation to begin',
    )
    if not clean:
        return View(title='Calculator', results=(), catalog=catalog)

    expr_label = clean.removeprefix('=').strip() or clean
    try:
        exact, approx = calculate(clean)
    except IncompleteMathInput:
        partial = calculate_partial(clean)
        if not partial:
            return View(title='Calculator', results=(), catalog=catalog)
        exact, approx = partial
    except Exception as error:
        if clean.startswith('='):
            return View(title='Calculator', error=str(error)[:300], catalog=catalog)
        return View(title='Calculator', results=(), catalog=catalog)

    subtitle = (approx + ' · ' if approx else '') + expr_label
    row = Result(
        id='math',
        title=exact,
        subtitle=subtitle,
        icon='accessories-calculator',
        action=Action('noop', '') if exact == '…' else Action('copy', exact),
        keywords=expr_label,
        tag='Calculator',
        expression=expr_label,
    )
    return View(title='Calculator', results=(row,), catalog=catalog)


def inline(query: str, host=None) -> View:
    """Serve root inline calculation queries using the shared calculator engine."""
    return search(query, host)
