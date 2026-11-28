# Use Calculator in KITE

Natural-language math, unit conversions, live currency/crypto rates, timezone & date math, and CSS/WCAG color conversions.

## How to use

1. **Instant Root Card:** Type any math expression or conversion directly in KITE's main search bar (e.g. `sqrt(2)`, `100 usd in eur`, `25% off $80`, `time in tokyo`).
2. **Dedicated Calculator Stage:** Prefix your query with `=` (e.g. `=solve(x^2 - 9, x)`), or open **Calculator** from the launcher list.
3. **Copy Result:** Press `Enter` to copy the exact answer to your clipboard.
4. **Go Back:** Press `Esc` to return to the previous stage or close KITE.

## Quick Examples

- **Math & percentages:** `25 * 4`, `sqrt(2)`, `19m + 47%`, `20% off $80`, `15% tip on $80 split 3`
- **Symbolic math (`sympy` optional):** `=solve(x^2 - 4, x)`, `=diff(x^3, x)`, `=integrate(sin(x), x)`
- **Currency & crypto:** `100 usd in gbp`, `5 btc in usd`, `8 dollars/hour in eur`
- **Units & transfer:** `10ft in m`, `23C to F`, `2 inches in px at 72 ppi`, `1.5 rem in px`, `transfer 1 TB at 100 Mbps`
- **Dates & timezones:** `now`, `time in tokyo`, `4:00 PT in UTC`, `35 days ago`, `days until 31 Mar`
- **Colors:** `#8fb9ff as oklch`, `contrast #fff on #000`, `lighten tomato by 20%`

## Configuration

Edit settings in **Plugin marketplace → Calculator → Options → Settings** or under `plugins.calculator.config` in `~/.config/kite/config.yaml`:

- `base_currency` (`USD`): Default currency when omitted.
- `enable_live_rates` (`true`): Fetch and cache live currency/crypto rates in `~/.cache/kite/currency_rates.json`.
- `currency_cache_hours` (`6`): Hours before refreshing cached exchange rates (`0`–`168`).
- `css_base_px` (`16`): Root pixel size (`8`–`64`) for `rem` / `em` ↔ `px` conversions.

## Optional Symbolic Math (`sympy`)

Arithmetic, units, dates, currency, and colors work out of the box with standard `python3`. To enable algebraic equation solving and calculus (`solve`, `diff`, `integrate`, `factor`):

```sh
kite plugin deps calculator --install
```
