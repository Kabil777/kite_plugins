# KITE Plugins

Official plugins for `kite-shell` (the Wayland/Qt6 launcher) and compatible KITE hosts.

**Cloning this repository does not install or enable any plugin automatically.** Install only the plugins you want via `kite` or by symlinking into `~/.config/kite/plugin/`, and keep personal settings and credential stores outside this repository.

## Available Plugins

| Plugin | ID | Type / Requires | Guide |
| --- | --- | --- | --- |
| **Calculator** | `calculator` | `Command + Inline` — math, currency, units (`python3`, optional `sympy`) | [README](plugins/calculator/README.md) · [HOWTO](plugins/calculator/HOWTO.md) |
| **Passwords (Gopass)** | `gopass` | `Command` — password store (`python3`, `gopass`, `wl-copy`) | [README](plugins/gopass/README.md) · [HOWTO](plugins/gopass/HOWTO.md) |
| **Wallpapers** | `wallpapers` | `Command` — wallpaper browser (`python3`, `awww`) | [README](plugins/wallpapers/README.md) · [HOWTO](plugins/wallpapers/HOWTO.md) |

## Quick Examples

### Calculator

Type expressions directly in search or start with `=`:

- **Math & percentages:** `25 * 4`, `19m + 47%`, `20% off $80`, `15% tip on $80`, `3.3 to nearest quarter`
- **Currency & crypto:** `100 usd in gbp`, `5 btc in gbp`, `USD1K in EUR`, `8 dollars/hour in gbp`
- **Units & dates:** `10ft in m`, `2 inches in px at 72 ppi`, `5:00 min/km in km/h`, `time in tokyo`, `35 days ago`
- **Colors:** `contrast #fff on #000`, `lighten tomato by 20%`, `#8fb9ff as rgb`

## Installation & CLI Command Reference

### Option 1: Install via `kite` CLI or In-App Marketplace (Recommended)

`catalogue.json` uses schema v2 pointer entries and resolves metadata and versions directly from each plugin's `plugin.json`. Catalog plugins install into `~/.local/share/kite/plugins/<id>/` (with compiled `go`/`rust`/`zig` plugins built into `~/.local/share/kite/bin/<id>`). You can also browse, install, update, and toggle plugins directly inside `kite-shell` by launching **`Plugin marketplace`**.

From a terminal:

```sh
# 1. Refresh the local catalog index
kite source refresh

# 2. Browse or search available plugins
kite catalog list
kite catalog search gopass

# 3. Inspect metadata and dependencies before installing
kite plugin info gopass

# 4. Install from catalog (or directly via GitHub monorepo sparse subpath)
kite plugin install calculator --install-deps
kite plugin install gh:Kabil777/kite_plugins#plugins/calculator
```

### Option 2: Manual Symlink (Local Checkout / Development)

Symlinked plugins in `~/.config/kite/plugin/<id>` take precedence over catalog installs in `~/.local/share/kite/plugins/<id>` and are skipped by `kite plugin update` so local changes are never overwritten.

```sh
# 1. Clone the repository
git clone https://github.com/Kabil777/kite_plugins.git "$HOME/Projects/kite_plugins"

# 2. Link only the plugins you want to enable
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin"
ln -sT "$HOME/Projects/kite_plugins/plugins/calculator" "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/calculator"
```

To disable a plugin without removing it, set `enabled: false` under `plugins.<id>` in `~/.config/kite/config.yaml` or toggle it off in `Plugin marketplace`. To remove a catalog install, run `kite plugin uninstall <id>`; to remove a symlink, run `unlink "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/<id>"`.

### CLI Command Reference

| Command | Description |
| --- | --- |
| `kite source refresh [name]` | Refresh cached catalog indexes |
| `kite catalog list [--source <name>] [--type <command\|inline>]` | List catalog plugins, type (`Command` / `Command + Inline`), and install status |
| `kite catalog search <query> [--source <name>] [--type <command\|inline>]` | Search catalog plugins by keyword and optional type |
| `kite plugin list [--type <command\|inline>] [--enabled \| --disabled]` | List installed/linked plugins, type, shortcuts, inline priority, and status |
| `kite plugin info <id>` | Show metadata, effective config, and dependency status |
| `kite plugin config <id>` | Print a plugin's default `config.yaml` |
| `kite plugin install <id\|git-url\|gh:owner/repo\|path> [--build] [--install-deps \| --no-deps] [-y]` | Install from catalog, Git `#subpath`, or local checkout (compiles source plugins) |
| `kite plugin update [id] [--build] [--install-deps \| --no-deps] [-y]` | Update installed plugins by comparing `plugin.json` versions (skips symlinks) |
| `kite plugin deps <id> [--install] [-y]` | Check or install CLI/Python dependencies |
| `kite plugin uninstall <id>` | Remove an installed plugin |

## Configuration

Override plugin defaults in `~/.config/kite/config.yaml` using `plugins.<id>.enabled` and `plugins.<id>.config`. Inspect any plugin's default keys first with:

```sh
kite plugin config wallpapers
```

Example overrides in `~/.config/kite/config.yaml`:

```yaml
plugins:
  calculator:
    enabled: true
    config:
      base_currency: USD
      enable_live_rates: true
  wallpapers:
    enabled: true
    config:
      directories:
        - ~/Pictures/Wallpapers
```

## Running Checks

From the `kite_plugins` repository root:

```sh
python3 plugins/calculator/test/check_calculator.py
python3 plugins/gopass/test/check_gopass.py
python3 plugins/wallpapers/test/check_wallpapers.py
```

## Contributing

Place each plugin under `plugins/<id>/` with:

- `plugin.json` — manifest (`id`, `name`, `version`, `api_version`, optional `plugin_type` (`"command"` | `"command+inline"`), `inline` triggers, `sdk` / `entrypoint`, etc.; compiled `go`/`rust`/`zig` SDK plugins omit `entrypoint` and build to `~/.local/share/kite/bin/<id>`)
- `__init__.py` — Python plugin handlers (`search(query, host)` / `handle_event(event, host)` via `plugin_api`), or source/executable speaking KITE API v2 NDJSON (e.g. Go, Rust, Zig via `kite sdk`)
- `config.yaml` — default `enabled` and `config` schema
- `README.md` and `HOWTO.md` — setup and usage documentation
- `test/` — self-contained plugin tests (`check_<id>.py`)

See [CONTRIBUTING.md](CONTRIBUTING.md) for packaging guidelines or [report an issue](https://github.com/Kabil777/kite_plugins/issues).
