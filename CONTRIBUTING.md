# Contributing to KITE Plugins

This repository hosts official optional plugin packages for `kite-shell` and provides the schema-2 pointer registry ([catalogue.json](catalogue.json)). Never commit personal configuration, secret stores, compiled binaries, or `.venv` / build caches.

---

## Generate Plugin Boilerplate with `kite sdk`

1. Install the target language SDK (`go`, `rust`, `zig`, or `python`, or `all`):
   ```sh
   kite sdk install <go|rust|zig|python|all>
   kite sdk list
   ```
2. Scaffold a runnable API v2 plugin directly under `plugins/<id>/` (from the `kite_plugins` root):
   ```sh
   kite sdk new <id> --lang <go|rust|zig|python> [--type <command|inline>] --dir plugins/<id> --with-catalog
   ```
   - `--type` chooses **`Command`** (`command`, default) or **`Command + Inline`** (`inline`, adds `"plugin_type": "command+inline"`, starter `"inline"` triggers, and inline handling).
   - `--dir plugins/<id> --with-catalog` generates `plugin.json` and starter source wired to the installed SDK, and automatically adds `"<id>": "./plugins/<id>"` to [catalogue.json](catalogue.json).
   - For a standalone plugin repository outside `kite_plugins`, run `kite sdk new <id> --lang <lang> --with-catalog --with-git` to generate `.gitignore`, run `git init`, and write a `"."` pointer into `catalogue.json`.
3. Add the remaining required package files (`config.yaml`, `README.md`, `HOWTO.md`, and `test/check_<id>.py`) and declare any CLI/Python dependencies in `plugin.json` (`requires`, `pip_requires`, `packages`).

---

## Create Plugins with AI Agents (`kite-plugin` Skill)

The main KITE repository ships an Agent Skill ([`skills/kite-plugin`](https://github.com/Kabil777/kite/tree/main/skills/kite-plugin)) following the open `SKILL.md` standard so AI coding agents (Claude Code, Codex, Cursor, Gemini CLI, Antigravity, etc.) can scaffold, validate, and test KITE plugins accurately.

1. **Install the skill** using the `kite` CLI (installs to `~/.agents/skills/kite-plugin`; pass `--local` for `./.agents/skills/kite-plugin`, or `--dir <path>` for a custom skills folder):
   ```sh
   kite skill install kite-plugin
   ```
   *(Or for project-local installation inside a repo: `kite skill install kite-plugin --local`.)*
2. **Prompt your agent** with what the plugin should do and mention `kite-plugin`. The skill guides the agent to:
   - Scaffold boilerplate with `kite sdk new` instead of writing manifests from scratch
   - Follow the API v2 NDJSON contract, `view.catalog` panel styles, and exact `Node` props (`references/protocol-v2.md`)
   - Keep external daemons user-managed (never auto-spawned by plugins) and surface missing tools/daemons as centered errors suggesting `Ctrl+?` (`HOWTO.md`)
   - Validate the finished plugin with `scripts/verify_plugin.py` and test `kite plugin install` / `kite plugin uninstall`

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
- **Plugin type (`"plugin_type"` & `"inline"`)**: Plugins default to **`Command`** (`"command"`). Set `"plugin_type": "command+inline"` and declare `"inline": {enabled, priority, min_chars, debounce_ms, triggers: {require_digit, starts_with, contains_any, keywords, digit_with_any}}` to also answer matching root-search queries inline (**`Command + Inline`**).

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
    "wallpapers": "./plugins/wallpapers"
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
