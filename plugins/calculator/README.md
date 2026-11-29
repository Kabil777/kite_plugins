# Calculator Plugin for KITE

A Raycast-compatible natural-language and symbolic calculator plugin (`id: calculator`) for `kite-shell` and compatible API-v2 KITE hosts. Supports arithmetic, symbolic algebra, percentages, compound interest, live currency/crypto conversion, units, dates, time zones, and CSS/WCAG color math.

## Usage in `kite-shell`

- **Root search:** Type an expression directly (e.g. `25 * 4`, `100 usd in gbp`, `time in tokyo`, `#8fb9ff as oklch`) and press `Enter` to copy the result to your clipboard.
- **Calculator submode:** Start a query with `=` (e.g. `=x^2 - 9 = 0`) or select **Calculator** from the plugin list. Press `Ctrl+?` for the in-app [HOWTO](HOWTO.md) or `Esc` to return to the previous view.

## Features & Examples

- **Arithmetic & math:** `25 * 4`, `square root of 625`, `4 power 6`, `cot(45)` (trig defaults to degrees unless radians/`pi` are used), `round(23.456, 1)`, `3.3 to nearest quarter`
- **Symbolic math (with `sympy`):** `x + 2 = 5`, `solve(x^2 - 4, x)`, `diff(x^3, x)`, `integrate(sin(x), x)`, `factor(x^2 - 1)`
- **Percentages & finance:** `32% of 5`, `19m + 47%`, `20% off $80`, `15% tip on $80 split 3`, `20% vat in 120`, `$1000 at 5% for 10 years compounded monthly`
- **Currency & crypto:** `100 usd in gbp`, `5 btc in gbp`, `USD1K in EUR`, `8 dollars/hour in gbp`, `100 usd + 50 eur in gbp`
- **Units, pace & transfer:** `10ft in m`, `23C to F`, `3 teaspoon in ml`, `2 inches in px at 72 ppi`, `1.5 rem in px`, `5:00 min/km in km/h`, `transfer 1 TB at 100 Mbps`, `c4 to hz`, `30 dBm in watts`
- **Science & constants:** `speed of light in km/s`, `gravity in ft/s2`, `molar mass of C6H12O6`
- **Time & dates:** `now`, `today`, `time in tokyo`, `4:00 PT in UTC`, `time in tokyo + 4 hours`, `time diff Paris`, `35 days ago`, `monday in 3 weeks`, `days until 31 Mar`, `week 44 2026`, `145 mins to timespan`
- **Colors:** `#12F999 as oklch`, `contrast #fff on #000`, `lighten tomato by 20%`, `tomato at 50%`, `mix 30% red and blue`, `hue of #12F999`
- **Bases & fractions:** `255 in hex`, `42 to binary`, `255 in base 16`, `1.75 as improper`, `1.75 as mixed`

## Requirements

- `kite-shell` (or another API-v2 KITE host) with Python plugin support
- `python3` (uses Python's standard library out of the box)
- Optional: `sympy` for symbolic equations (`=`), `solve`, `diff`, `integrate`, `limit`, `simplify`, `factor`, and `expand`
- Optional internet access for refreshing live currency/crypto rates (cached for 6 hours in `~/.cache/kite/currency_rates.json`, with built-in offline fallback rates)

## Install

### Option A: Using `kite` CLI (Catalog)

```sh
kite source refresh
kite plugin install calculator
```

This installs the package to `~/.local/share/kite/plugins/calculator/`.

### Option B: Manual Symlink (Local Checkout)

If you cloned `kite_plugins` locally (e.g. to `~/Projects/kite_plugins`), link the plugin directory:

```sh
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin"
ln -sT "$HOME/Projects/kite_plugins/plugins/calculator" "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/calculator"
```

Links in `~/.config/kite/plugin/` take precedence over catalog installs in `~/.local/share/kite/plugins/`.

## Configuration

Inspect the plugin's bundled [`config.yaml`](config.yaml) defaults with:

```sh
kite plugin config calculator
```

To enable or customize settings in `~/.config/kite/config.yaml` (press `Ctrl+,` in `kite-shell` to open it):

```yaml
plugins:
  calculator:
    enabled: true
    # inline: false            # Set false to invoke Calculator only via '=' or command search
    # inline_priority: 100     # Adjust precedence relative to other Command + Inline plugins
    config:
      currency_cache_hours: 6
      enable_live_rates: true
      css_base_px: 16
```

You can also pin or prioritize inline providers globally under `search.inline` in `config.yaml` (`search.inline.provider: calculator` or `search.inline.priority: [calculator, ...]`).

### Supported Options (`plugin.json` / `config.yaml`)

| Key | Default | Description |
| --- | --- | --- |
| `currency_cache_hours` | `6` | How long fetched exchange rates stay cached (`0`–`168` hours) before background refresh |
| `enable_live_rates` | `true` | When `false`, uses only cached or built-in offline rates |
| `css_base_px` | `16` | Default root font size (`8`–`64` px) for `rem`/`em` ↔ `px` conversions |
| `base_currency` | `USD` | Default base currency (`USD`, `EUR`, `GBP`, `INR`, `JPY`, `CAD`, `AUD`, `CHF`) passed to the engine |

## Disable or Remove

- **Disable without uninstalling:** Set `plugins.calculator.enabled: false` in `~/.config/kite/config.yaml`.
- **Uninstall catalog install:** `kite plugin uninstall calculator`
- **Remove symlink install:** `rm "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/calculator"`

## Test

From the `kite_plugins` repository root:

```sh
python3 plugins/calculator/test/check_calculator.py
```
