# Use Wallpapers in KITE

Browse local wallpaper folders in a centered **carousel strip** (default) or **thumbnail grid** inside `kite-shell` and apply any image across your displays with [`awww`](https://codeberg.org/LGFae/awww). Selecting thumbnails never changes your desktop—only pressing `Enter` applies a wallpaper.

> **Works on any Wayland compositor:** The plugin talks directly to `awww` / `awww-daemon` (no compositor-specific APIs), so it works identically on **Hyprland, Sway, Niri**, and other `wlr-layer-shell` compositors.

---

## Setup

1. **Install and start `awww-daemon`** in your Wayland session:

   - **Hyprland** (`~/.config/hypr/hyprland.conf`):
     ```ini
     exec-once = awww-daemon
     ```
   - **Sway** (`~/.config/sway/config`):
     ```ini
     exec awww-daemon
     ```
   - **Niri** (`~/.config/niri/config.kdl`):
     ```kdl
     spawn-at-startup "awww-daemon"
     ```

2. **Install the plugin** via `kite` CLI (or **Plugin marketplace** in `kite-shell`):

   ```sh
   kite source refresh
   kite plugin install wallpapers --install-deps
   ```

3. **Add your wallpaper folders** in **Plugin marketplace → Wallpapers → Options → Settings**, or in `~/.config/kite/config.yaml` (`Ctrl+,` in `kite-shell`):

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

   *(Up to 16 folder paths; `~/` is supported, no shell variables like `$HOME`.)*

---

## How to Use in `kite-shell`

1. Open `kite-shell`, search **Wallpapers**, and press `Enter`.
2. **Browse & search:** Use arrow keys (`↑`/`↓`/`←`/`→`, or Vim `h`/`j`/`k`/`l` in Normal mode) or type filenames/folder keywords to filter.
3. **Filter by folder (`/` or `Ctrl+L`):** Narrow results to a specific configured directory via the filter menu.
4. **Switch layout (`Ctrl+B` or `Ctrl+K`):** Toggle between the default centered **carousel strip** and the **thumbnail grid** view.
5. **Refresh (`Ctrl+R`):** Rescan configured folders after adding, removing, or renaming wallpapers.
6. **Apply (`Enter`):** Runs `awww img ... -- <path>` across all outputs in the default `awww-daemon` namespace (5-second command timeout). Press `Esc` to go back or close without changing your wallpaper.

---

## Key Image & Transition Options

Leave any option unset (`null`) to let `awww` defaults or `AWWW_TRANSITION_*` environment variables apply:

| Key | Purpose |
| --- | --- |
| `directories` | Folder paths to scan (up to 16) |
| `resize` / `crop_gravity` / `fill_color` / `filter` | Fit mode (`crop`, `fit`, `stretch`, `no`), crop anchor, `fit` padding hex color, and scaling filter |
| `transition_type` | `none`, `simple`, `fade`, `left`/`right`/`top`/`bottom`, `wipe`, `wave`, `grow`, `center`, `any`, `outer`, `random` |
| `transition_duration` / `transition_step` / `transition_fps` / `transition_angle` | Animation timing (`0–120s`), step (`1–255`), FPS (`1–240`), and wipe/wave angle (`-360–360`) |
| `position` / `position_x` / `position_y` / `invert_y` | Origin anchor or custom coordinates (`0–1` fraction or integer pixels) |
| `bezier_x1..y2` / `wave_width` / `wave_height` | Custom cubic-bezier curve (`4` coords) or `wave` dimensions (`2` values) |

---

## Shortcuts

| Shortcut | Action |
| --- | --- |
| `Enter` | Apply selected wallpaper across displays |
| `Ctrl+B` | Toggle grid vs carousel strip layout |
| `Ctrl+R` | Refresh scanned wallpaper index |
| `Ctrl+L` / `/` | Filter by configured folder |
| `Ctrl+K` | Open Action Palette |
| `Ctrl+?` | Open or close this guide |
| `Esc` | Go back or exit without changing wallpaper |

---

## Supported Formats & Limits

- Formats: `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.bmp`, `.tif`, `.tiff`, `.avif` (regular non-empty files up to 32 MiB; hidden `.` entries and nested symlinks are skipped).
- Scan caps: up to 10,000 entries examined, 2,000 images indexed, and 200 matching cards displayed per query.
- **No wallpapers shown:** Check `plugins.wallpapers.config.directories` in `kite config` and press `Ctrl+R`.
- **`awww` error:** Ensure `awww-daemon` is running in the same Wayland session.
