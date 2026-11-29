# Wallpapers Plugin for KITE

Browse local wallpapers in a centered **carousel strip** (default) or **thumbnail grid** and apply them across displays with `awww` (`id: wallpapers`) for `kite-shell` and compatible API-v2 KITE hosts. Selecting a thumbnail never changes your wallpaper—only pressing `Enter` applies it.

> **Compositor support:** The plugin has **no Hyprland-specific code**—it invokes `awww` directly and works across **Hyprland, Sway, Niri**, and any Wayland compositor running `awww-daemon`.

**Optional plugin.** Cloning this repository does not install or activate it, and the plugin does not install `awww`, start `awww-daemon`, or edit your compositor configuration.

## Requirements

- `kite-shell` (or another API-v2 KITE host) with `python3` plugin support on Wayland (Hyprland, Sway, Niri, etc.)
- [awww](https://codeberg.org/LGFae/awww) installed and a default-namespace `awww-daemon` running in the same Wayland session (`exec-once = awww-daemon` in Hyprland, `exec awww-daemon` in Sway, `spawn-at-startup "awww-daemon"` in Niri)
- One or more local image folders configured in `config.yaml`

## Install

### Option A: Using `kite` CLI (Catalog)

```sh
kite source refresh
kite plugin install wallpapers
```

This installs the package to `~/.local/share/kite/plugins/wallpapers/`.

### Option B: Manual Symlink (Local Checkout)

If you cloned `kite_plugins` locally (e.g. to `~/Projects/kite_plugins`), link the plugin directory:

```sh
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin"
ln -sT "$HOME/Projects/kite_plugins/plugins/wallpapers" "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/wallpapers"
```

Links in `~/.config/kite/plugin/` take precedence over catalog installs in `~/.local/share/kite/plugins/`.

## Configuration

Inspect the plugin's bundled [`config.yaml`](config.yaml) defaults with:

```sh
kite plugin config wallpapers
```

Configure your wallpaper folders and optional `awww` flags in `~/.config/kite/config.yaml` (press `Ctrl+,` in `kite-shell` to open it):

```yaml
plugins:
  wallpapers:
    enabled: true
    config:
      directories:
        - ~/Pictures/Wallpapers
      resize: crop
      transition_type: fade
      transition_duration: 0.8
```

Leaving an option `null` (or omitted) does not pass that CLI flag, allowing `awww` defaults and `AWWW_TRANSITION_*` environment variables to apply.

### Supported Options (`plugin.json` / `config.yaml`)

| Group | Key | Values / Constraints |
| --- | --- | --- |
| **Folders** | `directories` | List of up to 16 absolute or `~/` folder paths (max 4,096 chars each; no `$HOME` expansion; legacy JSON-list string also accepted) |
| **Appearance** | `view_style` | `carousel` (default, horizontal zoom-focused strip) or `grid` (multi-column card gallery) |
| **Display & Fit** | `resize` | `crop`, `fit`, `stretch`, `no` |
| | `crop_gravity` | `top-left`, `top`, `top-right`, `left`, `center`, `right`, `bottom-left`, `bottom`, `bottom-right` (requires `resize: crop` or `null`) |
| | `fill_color` | RGB/RGBA hex color (e.g. `#232428` or `#112233ff`) for `fit` padding |
| | `filter` | `Nearest`, `Bilinear`, `CatmullRom`, `Mitchell`, `Lanczos3` |
| **Transitions** | `transition_type` | `none`, `simple`, `fade`, `left`, `right`, `top`, `bottom`, `wipe`, `wave`, `grow`, `center`, `any`, `outer`, `random` |
| | `transition_duration` | `0`–`120` seconds (unused by `simple` and `none`) |
| | `transition_fps` | Integer `1`–`240` |
| | `transition_step` | Integer `1`–`255` (`simple` speed; `255` is instant) |
| | `transition_angle` | `-360`–`360` degrees (for `wipe` / `wave`) |
| | `position` | `center`, `top`, `left`, `right`, `bottom`, `top-left`, `top-right`, `bottom-left`, `bottom-right`, `custom-fraction`, `custom-pixels` |
| | `invert_y` | `true` or `false` (`false` explicitly sets `INVERT_Y=false`) |
| **Custom Curves & Origin** | `position_x`, `position_y` | `0`–`32768`; both required for `custom-fraction` (`0`–`1`) or `custom-pixels` (whole numbers) |
| | `bezier_x1`, `bezier_y1`, `bezier_x2`, `bezier_y2` | `-10`–`10`; all four must be set together (`0,0,0,0` is invalid—use `0,0,1,1` for linear) |
| | `wave_width`, `wave_height` | `0.001`–`10000`; both must be set together |

## Usage in `kite-shell`

1. Open `kite-shell`, search for **Wallpapers**, and press `Enter`.
2. Navigate the centered carousel strip (or toggle the multi-column thumbnail grid with **`Ctrl+B`**) using `↑`/`↓`/`←`/`→`, or type keywords to filter by filename and folder path.
3. Filter by a specific configured folder with **`Ctrl+L`** (or `/` in Vim Normal mode), refresh scanned folders with **`Ctrl+R`**, open [HOWTO.md](HOWTO.md) with **`Ctrl+?`**, or open **Action Palette** with **`Ctrl+K`**.
4. Press `Enter` on a wallpaper to run `awww img ... -- <path>` across all outputs in the default `awww-daemon` namespace (5-second command timeout). Press `Esc` or click Back to return without changing your wallpaper.

### Limits & Validation

- **Supported formats:** `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.bmp`, `.tif`, `.tiff`, `.avif` (regular non-empty files up to 32 MiB).
- **Skipping rules:** Hidden files/folders (`.`) and nested file/directory symlinks are skipped (an explicitly configured root folder symlink resolves to its target).
- **Scan caps:** Up to 10,000 directory entries examined, 2,000 images indexed, and 200 matching cards shown per query.
- **Safety recheck:** Before running `awww`, the backend re-verifies the file stays within configured folders and matches its scanned fingerprint.

## Disable or Remove

- **Disable without uninstalling:** Set `plugins.wallpapers.enabled: false` in `~/.config/kite/config.yaml`.
- **Uninstall catalog install:** `kite plugin uninstall wallpapers`
- **Remove symlink install:** `rm "${XDG_CONFIG_HOME:-$HOME/.config}/kite/plugin/wallpapers"`

## Test

Run the standalone contract check from the `kite_plugins` repository root with a `kite` core checkout/installation on `PYTHONPATH` (uses temporary fixture files and a fake `awww` executable—no live daemon or personal wallpapers are touched):

```sh
python3 plugins/wallpapers/test/check_wallpapers.py
```

If you also have a sibling PySide6 `kite` checkout with `uv` ready, you can run its UI integration checks from there:

```sh
QT_QPA_PLATFORM=offscreen uv run --locked --no-sync python -m tests.check_catalog_detail
QT_QPA_PLATFORM=offscreen uv run --locked --no-sync python -m tests.check_plugin_settings
```
