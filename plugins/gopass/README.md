# Passwords (Gopass) Plugin for KITE

Browse an existing [gopass](https://www.gopass.pw/) store, unlock entries on demand, and copy passwords or entry paths (`id: gopass`, display name **Passwords**) for `kite-shell` and compatible API-v2 KITE hosts.

**Optional plugin.** Cloning this repository does not install or activate it. This plugin uses your gopass store—it never stores credentials in this repository, and only initializes a store or Git remote when you explicitly submit the in-launcher **Setup Store / Git Sync** form (`Alt+S`).

## Requirements

- `kite-shell` (or another API-v2 KITE host) with `python3` plugin support
- `gopass` installed and a working store configured (`gopass ls` succeeds in a terminal; `GOPASS_BIN` can override the binary path)
- Your GPG/age unlock and pinentry setup
- A clipboard utility such as `wl-copy` (`wl-clipboard`) on Wayland (or `xclip` on X11)

## Install

### Option A: Using `kite` CLI (Catalog)

```sh
kite source refresh
kite plugin install gopass
```

This installs the package to `~/.local/share/kite/plugins/gopass/`.

### Option B: Manual Symlink (Local Checkout)

If you cloned `kite_plugins` locally (e.g. to `~/Projects/kite_plugins`), link the plugin directory:

```sh
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin"
ln -sT "$HOME/Projects/kite_plugins/plugins/gopass" "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/gopass"
```

Links in `~/.config/kite/plugin/` take precedence over catalog installs in `~/.local/share/kite/plugins/`.

## Configuration

Inspect the plugin's bundled [`config.yaml`](config.yaml) defaults with:

```sh
kite plugin config gopass
```

Leave `store` empty (`""`) to search all mounted gopass stores, or set a mounted store alias (such as `work`) in `~/.config/kite/config.yaml` (press `Ctrl+,` in `kite-shell` to open it):

```yaml
plugins:
  gopass:
    enabled: true
    config:
      store: work
```

Legacy top-level `gopass.store` YAML remains supported as a fallback.

## Usage in `kite-shell`

1. Open `kite-shell`, search for **Passwords**, and press `Enter`.
2. Select a **Vault** (the first folder segment in entry paths, e.g. `example.com` for `example.com/alice`, or select root-level entries directly). Opening a vault fills `<vault>/` in the search box so you can type to filter accounts.
3. Select an entry and press `Enter` to unlock it (`gopass show --password`, 120s timeout) and complete any GPG/age pinentry prompt.
4. Choose **Copy password** (value remains hidden) or **Copy path** (copies only the entry path).
5. Use **`Alt+I`** to open the **Create Password** form, **`Alt+S`** to open **Setup Store / Git Sync** (also shown automatically when no store is initialized yet—configure store path, GPG key, optional Git repo, and remote push), **`Ctrl+S`** to sync your Git remote, **`Ctrl+K`** for the Action Palette, **`Ctrl+?`** to view [HOWTO.md](HOWTO.md), or **`Esc`** to return one screen at a time.

## Safety

- Plugins run with your user privileges; inspect the source before enabling.
- Browsing lists entry names only (`gopass ls --flat`); nothing is unlocked or copied until you explicitly press `Enter` on an entry and choose **Copy password**.
- Secrets are passed strictly over stdin/stdout (never command-line arguments), are not rendered in previews, and existing entries are never overwritten on creation.

## Disable or Remove

- **Disable without uninstalling:** Set `plugins.gopass.enabled: false` in `~/.config/kite/config.yaml`.
- **Uninstall catalog install:** `kite plugin uninstall gopass`
- **Remove symlink install:** `rm "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/gopass"`

## Test

Run the standalone mocked adapter self-check from the `kite_plugins` repository root (no real store or credentials accessed):

```sh
python3 plugins/gopass/test/check_gopass.py
```

If you also have a sibling `kite` (PySide6) checkout with its `uv` environment prepared, you can run the fixture-only copy and sync integration checks from there:

```sh
uv run --locked --no-sync python -m tests.check_gopass_sync
uv run --locked --no-sync python -m tests.check_gopass_copy
```
