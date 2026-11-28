# Use Passwords (Gopass) in KITE

Browse your existing [gopass](https://www.gopass.pw/) store, unlock entries on demand, copy passwords safely, create encrypted entries, and sync remotes from `kite-shell`.

---

## Setup

1. Make sure `gopass` works in your terminal (`gopass ls` lists your entries) and install a Wayland clipboard tool (`wl-clipboard`).
2. Install the plugin via CLI or **Plugin marketplace** inside `kite-shell`:

```sh
kite source refresh
kite plugin install gopass --install-deps
```

Or link a local `kite_plugins` checkout during development:

```sh
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin"
ln -sT "$HOME/Projects/kite_plugins/plugins/gopass" "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/gopass"
```

---

## Browse & Copy a Password

1. Open `kite-shell`, search **Passwords**, and press `Enter`.
2. Select a **Vault** (first path folder, such as `example.com`) to filter accounts under `<vault>/`, or search directly across all vaults.
3. Press `Enter` on an entry and complete any GPG/age pinentry prompt (120s timeout; native `pinentry-kite` supported when `pinentry.enabled: true`).
4. Choose **Copy password** (copied via `wl-copy` without displaying the secret) or **Copy path**.
5. Press `Esc` to step back (`Copy choices → Accounts → Vaults → Root`).

---

## Create & Sync Entries

- **Create Password (`Alt+I` or `Ctrl+K` → Create Password):** Opens an in-app form for path + masked passphrase. Existing paths are never overwritten.
- **Sync Passwords (`Ctrl+S` or `Ctrl+K` → Sync passwords):** Runs `gopass sync` against your store's configured Git remote (with SSH/GPG prompts if needed).

If your store has no remote configured yet, set one in a regular terminal:

```sh
gopass git remote -v
gopass git remote add origin 'YOUR_PRIVATE_STORE_GIT_URL'
```

*(For a mounted store alias such as `work`, run `gopass git --store work remote add origin ...`.)*

---

## Configuration

Set a mounted store alias in **Plugin marketplace → Passwords → Options → Settings**, or edit `~/.config/kite/config.yaml` (`Ctrl+,` in `kite-shell`):

```yaml
plugins:
  gopass:
    enabled: true
    config:
      store: ""   # Set to a mounted store alias like "work", or leave empty for all stores
```

---

## Shortcuts

| Shortcut | Action |
| --- | --- |
| `Enter` | Open vault / unlock entry / trigger selection |
| `Alt+I` | Open Create Password form |
| `Ctrl+S` | Sync passwords with Git remote |
| `Ctrl+K` | Open Action Palette |
| `Ctrl+?` | Open or close this guide |
| `Ctrl+G` / `Esc` | Cancel form or return to previous screen |

---

## Safety & Troubleshooting

- **Browsing reads entry names only** (`gopass ls --flat`); secrets are never unlocked until you press `Enter` on a specific entry, and never passed in process `argv`.
- **Unlock timeout / failure:** Verify `gopass show <entry>` works in your terminal and your GPG agent/pinentry is running.
- **Disable / Uninstall:** Set `plugins.gopass.enabled: false` in `config.yaml`, or run `kite plugin uninstall gopass`.
