# Contributing to KITE Plugins

This repository hosts official optional plugin packages for `kite-shell` and provides the schema-2 pointer registry ([catalogue.json](catalogue.json)). Never commit personal configuration, secret stores, compiled binaries, or `.venv` / build caches.

---

## Plugin Directory Layout

Place each plugin under `plugins/<plugin-id>/` (or scaffold one via `kite sdk new <id> --lang <go|rust|zig|python>`):

```text
plugins/<id>/
├── plugin.json        # Manifest (id, name, version, api_version, sdk/entrypoint, configuration, requires)
├── config.yaml        # Default enabled flag & plugin settings block
├── README.md          # Overview, requirements, install, config options, and removal
├── HOWTO.md           # Concise in-app usage guide shown on Ctrl+? inside kite-shell
├── test/              # Self-contained tests (e.g. test/check_<id>.py)
└── ...                # Source files (__init__.py, main.go, src/main.rs, src/main.zig, etc.)
```

### Manifest Notes (`plugin.json`)
- **`"version"`**: Required semver string (e.g. `"0.2.0"`). `kite plugin update` compares installed vs upstream `plugin.json` `"version"` directly—no Git tags required.
- **`"sdk"`**: Set `"go"`, `"rust"`, `"zig"`, or `"python"` when using an official KITE SDK ([sdk docs](https://github.com/Kabil777/kite/blob/main/docs/PLUGIN_PROTOCOL.md)).
  - Compiled SDK plugins (`"go"`, `"rust"`, `"zig"`) **omit `"entrypoint"`**; KITE compiles them in staging during `kite plugin install` / `update` into `~/.local/share/kite/bin/<id>`.
  - Python packages with `__init__.py` infer `python3 -m plugin_api` automatically.
  - Custom executables in any language can set `"entrypoint": [...]` (NDJSON) or `"command": [...]` (JSON-RPC 2.0).
- **Dependencies**: List required CLI binaries under `"requires"` and Python packages under `"pip_requires"`, with optional distro package hints under `"packages"` (`arch`, `debian`, `fedora`, `opensuse`).

---

## Registering in `catalogue.json`

`catalogue.json` uses `"schema": 2` pointer entries mapping `<plugin-id>` to its relative directory (or an external Git repository `#subpath`):

```json
{
  "schema": 2,
  "name": "official",
  "plugins": {
    "calculator": "./plugins/calculator",
    "gopass": "./plugins/gopass",
    "hyprland-wallpapers": "./plugins/hyprland-wallpapers"
  }
}
```

KITE hydrates `name`, `description`, `version`, `requires`, and `config.yaml` directly from each plugin's folder when refreshing the catalog.

---

## Testing Before Submitting

1. Validate JSON syntax:
   ```sh
   python3 -m json.tool catalogue.json > /dev/null
   python3 -m json.tool plugins/<id>/plugin.json > /dev/null
   ```
2. Run the plugin's self-check (with mocked binaries/temp fixtures so no real user stores or secrets are touched):
   ```sh
   python3 plugins/<id>/test/check_<id>.py
   ```
3. Test clean install & uninstall locally via `kite`:
   ```sh
   kite plugin install ./plugins/<id> --no-deps
   kite plugin info <id>
   kite plugin uninstall <id>
   ```

Include what the plugin does, external tools required, safety/permission boundaries, and test results in your pull request.
