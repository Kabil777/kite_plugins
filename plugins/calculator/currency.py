"""Currency & cryptocurrency conversion engine for KITE (Raycast-style)."""
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
import urllib.request
from typing import Callable, Dict, Optional, Tuple

CACHE_PATH = Path.home() / '.cache' / 'kite' / 'currency_rates.json'
CACHE_TTL_SECONDS = 6 * 3600
ENABLE_LIVE_RATES = True
BASE_CURRENCY = 'usd'


def set_currency_settings(
    cache_hours: int | float = 6,
    enable_live: bool = True,
    base_currency: str = 'USD',
) -> None:
    global CACHE_TTL_SECONDS, ENABLE_LIVE_RATES, BASE_CURRENCY
    CACHE_TTL_SECONDS = max(0, float(cache_hours) * 3600.0)
    ENABLE_LIVE_RATES = bool(enable_live)
    norm = normalize_currency_token(str(base_currency or 'USD'))
    if norm and norm in DEFAULT_USD_RATES:
        BASE_CURRENCY = norm

# Baseline fallback rates expressed as: 1 USD = rate units of currency (updated baseline)
DEFAULT_USD_RATES: Dict[str, float] = {
    'usd': 1.0,
    'eur': 0.92,
    'gbp': 0.79,
    'jpy': 154.0,
    'inr': 84.4,
    'cad': 1.40,
    'aud': 1.54,
    'chf': 0.88,
    'cny': 7.24,
    'rmb': 7.24,
    'hkd': 7.78,
    'sgd': 1.34,
    'nzd': 1.69,
    'krw': 1395.0,
    'sek': 10.9,
    'nok': 11.0,
    'dkk': 6.88,
    'pln': 4.08,
    'czk': 23.8,
    'huf': 385.0,
    'ron': 4.58,
    'bgn': 1.80,
    'try': 34.5,
    'rub': 99.0,
    'brl': 5.78,
    'mxn': 20.3,
    'ars': 1000.0,
    'clp': 975.0,
    'cop': 4400.0,
    'pen': 3.78,
    'zar': 18.1,
    'aed': 3.6725,
    'sar': 3.75,
    'qar': 3.64,
    'kwd': 0.307,
    'ils': 3.72,
    'egp': 49.5,
    'ngn': 1660.0,
    'kes': 129.0,
    'thb': 34.6,
    'vnd': 25400.0,
    'idr': 15850.0,
    'myr': 4.46,
    'php': 58.7,
    'twd': 32.5,
    'pkr': 278.0,
    'bdt': 119.5,
    'lkr': 291.0,
    'isk': 138.0,
    'uah': 41.3,
    # Crypto (1 USD in coin)
    'btc': 1.0 / 91000.0,
    'eth': 1.0 / 3100.0,
    'sol': 1.0 / 235.0,
    'usdt': 1.0,
    'usdc': 1.0,
    'bnb': 1.0 / 620.0,
    'xrp': 1.0 / 1.40,
    'ada': 1.0 / 0.95,
    'doge': 1.0 / 0.39,
    'ltc': 1.0 / 95.0,
    'dot': 1.0 / 8.2,
    'avax': 1.0 / 41.0,
    'matic': 1.0 / 0.52,
    'link': 1.0 / 17.0,
    'ton': 1.0 / 6.0,
}

CURRENCY_ALIASES: Dict[str, str] = {
    '$': 'usd',
    'us$': 'usd',
    'dollar': 'usd',
    'dollars': 'usd',
    '€': 'eur',
    'euro': 'eur',
    'euros': 'eur',
    '£': 'gbp',
    'pound': 'gbp',
    'pounds': 'gbp',
    '¥': 'jpy',
    'yen': 'jpy',
    '₹': 'inr',
    'rs': 'inr',
    'rupee': 'inr',
    'rupees': 'inr',
    '₽': 'rub',
    'ruble': 'rub',
    'rubles': 'rub',
    '₩': 'krw',
    'won': 'krw',
    '₪': 'ils',
    '₫': 'vnd',
    '₿': 'btc',
    'bitcoin': 'btc',
    'bitcoins': 'btc',
    'ethereum': 'eth',
    'ether': 'eth',
    'solana': 'sol',
    'franc': 'chf',
    'francs': 'chf',
    'yuan': 'cny',
    'rmb': 'cny',
}

OUTPUT_SYMBOLS: Dict[str, str] = {
    'usd': '$',
    'eur': '€',
    'gbp': '£',
    'jpy': '¥',
    'inr': '₹',
    'krw': '₩',
    'rub': '₽',
    'ils': '₪',
    'vnd': '₫',
    'btc': '₿',
}

_RATES_LOCK = threading.Lock()
_CACHED_RATES: Optional[Dict[str, float]] = None
_FETCHING = False


def normalize_currency_token(tok: str) -> Optional[str]:
    low = tok.strip().lower()
    if low in CURRENCY_ALIASES:
        return CURRENCY_ALIASES[low]
    if low in DEFAULT_USD_RATES:
        return 'cny' if low == 'rmb' else low
    with _RATES_LOCK:
        cached = _CACHED_RATES
    if cached and low in cached:
        return low
    return None


def _load_disk_cache() -> Tuple[Optional[Dict[str, float]], float]:
    try:
        if CACHE_PATH.exists():
            data = json.loads(CACHE_PATH.read_text(encoding='utf-8'))
            rates = data.get('rates')
            ts = float(data.get('timestamp', 0))
            if isinstance(rates, dict) and 'usd' in rates:
                return {str(k).lower(): float(v) for k, v in rates.items() if isinstance(v, (int, float)) and v > 0}, ts
    except Exception:
        pass
    return None, 0.0


def _save_disk_cache(rates: Dict[str, float]) -> None:
    tmp_path = None
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({'timestamp': time.time(), 'rates': rates})
        with tempfile.NamedTemporaryFile(
            mode='w',
            encoding='utf-8',
            dir=CACHE_PATH.parent,
            prefix='.currency_rates_',
            suffix='.tmp',
            delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
            fh.write(payload)
        os.replace(tmp_path, CACHE_PATH)
    except Exception:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except Exception:
                pass


def _fetch_live_rates_sync() -> Optional[Dict[str, float]]:
    urls = (
        ('fawaz', 'https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json'),
        ('erapi', 'https://open.er-api.com/v6/latest/USD'),
    )
    merged = dict(DEFAULT_USD_RATES)
    got_any = False
    for kind, url in urls:
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'KITE-Launcher/1.0'})
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            if kind == 'fawaz' and isinstance(data.get('usd'), dict):
                for k, v in data['usd'].items():
                    if isinstance(v, (int, float)) and v > 0:
                        merged[k.lower()] = float(v)
                got_any = True
                break
            elif kind == 'erapi' and isinstance(data.get('rates'), dict):
                for k, v in data['rates'].items():
                    if isinstance(v, (int, float)) and v > 0:
                        merged[k.lower()] = float(v)
                got_any = True
                break
        except Exception:
            continue
    if got_any:
        _save_disk_cache(merged)
        return merged
    return None


def _refresh_background() -> None:
    global _CACHED_RATES, _FETCHING
    with _RATES_LOCK:
        if _FETCHING:
            return
        _FETCHING = True

    def _worker():
        global _CACHED_RATES, _FETCHING
        try:
            fresh = _fetch_live_rates_sync()
            if fresh:
                with _RATES_LOCK:
                    _CACHED_RATES = fresh
        finally:
            with _RATES_LOCK:
                _FETCHING = False

    threading.Thread(target=_worker, daemon=True).start()


def get_rates() -> Dict[str, float]:
    global _CACHED_RATES
    with _RATES_LOCK:
        if _CACHED_RATES is not None:
            return _CACHED_RATES
    disk_rates, ts = _load_disk_cache()
    if disk_rates:
        with _RATES_LOCK:
            _CACHED_RATES = disk_rates
            cached = _CACHED_RATES
        if ENABLE_LIVE_RATES and time.time() - ts > CACHE_TTL_SECONDS:
            _refresh_background()
        return cached
    if not ENABLE_LIVE_RATES:
        with _RATES_LOCK:
            _CACHED_RATES = dict(DEFAULT_USD_RATES)
            return _CACHED_RATES
    # No cache yet — try quick live fetch, otherwise fallback & background refresh
    live = _fetch_live_rates_sync()
    if live:
        with _RATES_LOCK:
            _CACHED_RATES = live
        return live
    with _RATES_LOCK:
        _CACHED_RATES = dict(DEFAULT_USD_RATES)
        cached = _CACHED_RATES
    _refresh_background()
    return cached


def _parse_num_with_shorthand(num_str: str, eval_numeric_fn: Callable[[str], Optional[float]]) -> Optional[float]:
    s = num_str.strip().replace(',', '')
    m = re.fullmatch(r'([+-]?\d+(?:\.\d+)?)\s*([kmbtKMBT])', s)
    if m:
        mult = {'k': 1e3, 'm': 1e6, 'b': 1e9, 't': 1e12}[m.group(2).lower()]
        return float(m.group(1)) * mult
    return eval_numeric_fn(s)


def _format_currency_result(val: float, code: str, rate_suffix: str = '') -> str:
    sym = OUTPUT_SYMBOLS.get(code)
    abs_v = abs(val)
    if code in ('btc', 'eth', 'sol', 'ltc', 'bnb', 'avax', 'ton'):
        num_str = f"{val:,.6f}".rstrip('0').rstrip('.')
    elif abs_v > 0 and abs_v < 0.05:
        num_str = f"{val:,.4f}".rstrip('0').rstrip('.')
    else:
        num_str = f"{val:,.2f}"
    if sym:
        out = f"{sym}{num_str}"
    else:
        out = f"{num_str} {code.upper()}"
    if rate_suffix:
        out += rate_suffix
    return out


class CurrencyEngine:
    """Natural-language fiat & cryptocurrency conversion and arithmetic."""

    CONV_RE = re.compile(
        r'^(?P<lhs>(?:.+?[$€£¥₹₽₩₪₫₿]|.+?\s))\s*(?:in|to|as)\s+(?P<tgt>[a-zA-Z$€£¥₹₽₩₪₫₿]{1,12})$',
        re.I,
    )

    RATE_ITEM_RE = re.compile(
        r'^(?P<prefix>[$€£¥₹₽₩₪₫₿]|[a-zA-Z]{3,10})?\s*'
        r'(?P<num>\d[\d,]*(?:\.\d+)?(?:[kmbtKMBT](?=\s|$|/))?)\s*'
        r'(?P<suffix>[a-zA-Z$€£¥₹₽₩₪₫₿]{1,12})?'
        r'(?P<per>\s*/\s*(?:h|hr|hour|d|day|w|wk|week|mo|month|y|yr|year))?$',
        re.I,
    )

    def _parse_money_term(
        self,
        term: str,
        eval_numeric_fn: Callable[[str], Optional[float]],
    ) -> Optional[Tuple[float, str, str]]:
        t = term.strip()
        # Handle "USD1K", "EUR 50", "$100", "100 usd", "8 dollars/hour"
        m = self.RATE_ITEM_RE.match(t)
        if not m:
            # Try general numeric prefix with trailing currency like "(100 + 50) usd"
            m_tail = re.match(r'^(.+?)\s+([a-zA-Z$€£¥₹₽₩₪₫₿]{1,12})$', t)
            if m_tail:
                code = normalize_currency_token(m_tail.group(2))
                if code:
                    val = _parse_num_with_shorthand(m_tail.group(1), eval_numeric_fn)
                    if val is not None:
                        return val, code, ''
            return None

        pref = m.group('prefix') or ''
        num_raw = m.group('num')
        suff = m.group('suffix') or ''
        per = (m.group('per') or '').strip()

        code = normalize_currency_token(pref) if pref else None
        if not code and suff:
            code = normalize_currency_token(suff)
        if not code:
            return None

        val = _parse_num_with_shorthand(num_raw, eval_numeric_fn)
        if val is None:
            return None
        return val, code, per

    def can_handle(self, clean_query: str) -> bool:
        q = clean_query.strip()
        m = self.CONV_RE.match(q)
        if m and normalize_currency_token(m.group('tgt')) is not None:
            return True
        rm = self.RATE_ITEM_RE.match(q)
        if rm:
            pref = rm.group('prefix') or ''
            suff = rm.group('suffix') or ''
            code = (normalize_currency_token(pref) if pref else None) or (
                normalize_currency_token(suff) if suff else None
            )
            return code is not None and code != BASE_CURRENCY
        return False

    def handle(
        self,
        clean_query: str,
        eval_numeric_fn: Callable[[str], Optional[float]],
    ) -> Optional[Tuple[str, str]]:
        q = clean_query.strip()
        m = self.CONV_RE.match(q)
        rates = get_rates()
        if not m:
            parsed = self._parse_money_term(q, eval_numeric_fn)
            if not parsed:
                return None
            val, src_code, per = parsed
            tgt_code = BASE_CURRENCY
            if src_code == tgt_code or src_code not in rates or tgt_code not in rates:
                return None
            usd_val = val / rates[src_code]
            converted = usd_val * rates[tgt_code]
            exact = _format_currency_result(converted, tgt_code, per)
            unit_rate = rates[tgt_code] / rates[src_code]
            rate_str = f"1 {src_code.upper()} = {unit_rate:.4g} {tgt_code.upper()}"
            return exact, f"{_format_currency_result(val, src_code, per)} · {rate_str}"

        tgt_code = normalize_currency_token(m.group('tgt'))
        if not tgt_code:
            return None

        lhs = m.group('lhs').strip()
        if tgt_code not in rates:
            return None

        # Split compound additive currency terms like "100 usd + 50 eur" or "$100 - 20 gbp"
        parts = re.split(r'\s*([+-])\s*', lhs)
        if len(parts) > 1:
            total_usd = 0.0
            sign = 1.0
            parsed_any = False
            per_suffix = ''
            for part in parts:
                if part == '+':
                    sign = 1.0
                    continue
                if part == '-':
                    sign = -1.0
                    continue
                parsed = self._parse_money_term(part, eval_numeric_fn)
                if not parsed:
                    parsed_any = False
                    break
                val, src_code, per = parsed
                if src_code not in rates:
                    parsed_any = False
                    break
                total_usd += sign * (val / rates[src_code])
                if per and not per_suffix:
                    per_suffix = per
                parsed_any = True

            if parsed_any:
                converted = total_usd * rates[tgt_code]
                exact = _format_currency_result(converted, tgt_code, per_suffix)
                return exact, f"{lhs} in {tgt_code.upper()}"

        parsed = self._parse_money_term(lhs, eval_numeric_fn)
        if not parsed:
            return None
        val, src_code, per = parsed
        if src_code not in rates:
            return None

        usd_val = val / rates[src_code]
        converted = usd_val * rates[tgt_code]
        exact = _format_currency_result(converted, tgt_code, per)
        unit_rate = rates[tgt_code] / rates[src_code]
        rate_str = f"1 {src_code.upper()} = {unit_rate:.4g} {tgt_code.upper()}"
        return exact, f"{_format_currency_result(val, src_code, per)} · {rate_str}"
