"""Shared KITE Plugin API v2 contracts, settings validation, and standalone test helpers."""
from copy import deepcopy
from dataclasses import dataclass, field
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Callable, Literal, Protocol

API_VERSION = 2

_SETTING_KINDS = frozenset({
    'text', 'choice', 'boolean', 'number', 'directory', 'file',
    'directory_list', 'file_list', 'string_list', 'color',
})
_SETTING_PROPS = frozenset({
    'key', 'label', 'type', 'default', 'options', 'placeholder', 'help',
    'required', 'optional', 'group', 'advanced', 'min', 'max', 'step',
    'decimals', 'integer', 'max_length', 'max_items',
})
_ACTION_TYPES = frozenset({
    'noop', 'copy', 'open', 'exec', 'activate', 'clipboard', 'web', 'query', 'back',
})
_NODE_PROPS: dict[str, frozenset[str]] = {
    'column': frozenset({'spacing'}),
    'row': frozenset({'spacing'}),
    'label': frozenset({'text', 'wrap'}),
    'type_label': frozenset({'text'}),
    'icon': frozenset({'name', 'size'}),
    'button': frozenset({'text', 'variant'}),
    'form': frozenset({'title', 'description', 'error', 'submit_text'}),
    'shortcut_hint': frozenset({'keys'}),
    'markdown': frozenset({'text'}),
    'image_preview': frozenset({'source', 'alt'}),
    'text_input': frozenset({'text', 'placeholder', 'password'}),
    'select': frozenset({'options', 'value'}),
    'list': frozenset({'items', 'value'}),
}
_NODE_EVENTS: dict[str, frozenset[str]] = {
    'form': frozenset({'submit'}),
    'button': frozenset({'activate'}),
    'text_input': frozenset({'change'}),
    'select': frozenset({'change'}),
    'list': frozenset({'activate'}),
}
_RESERVED_SHORTCUTS = frozenset({
    'Ctrl+?', 'Ctrl+K', 'Ctrl+L', 'Ctrl+N', 'Ctrl+P',
    'Ctrl+A', 'Ctrl+C', 'Ctrl+V', 'Ctrl+X', 'Ctrl+Z', 'Ctrl+Y',
    'Ctrl+Shift+C', 'Ctrl+Shift+I', 'Ctrl+Shift+F', 'Ctrl+Shift+D',
})


@dataclass(frozen=True)
class Action:
    """Host-validated operation; values are data, never callbacks."""
    type: str = 'noop'
    value: str | list[str] | Any = ''
    push: bool = False


@dataclass(frozen=True)
class MenuAction:
    """Plugin-defined Actions menu entry."""
    id: str
    title: str
    action: Action
    glyph: str = ''
    shortcut: str = ''


@dataclass(frozen=True)
class Node:
    """Declarative UI/preview node."""
    type: str
    id: str
    props: dict[str, Any] = field(default_factory=dict)
    children: tuple['Node', ...] = ()
    events: dict[str, dict[str, Any]] = field(default_factory=dict)
    accessibility_label: str = ''


@dataclass(frozen=True)
class Result:
    id: str
    title: str
    subtitle: str = ''
    icon: str = 'application-x-executable'
    action: Action | None = None
    accessibility_label: str = ''
    keywords: str = ''
    glyph: str = ''
    tag: str = ''
    preview: Node | None = None
    expression: str = ''


def calc_result(
    id: str,
    title: str,
    expression: str = '',
    *,
    value: str | None = None,
    subtitle: str = '',
    tag: str = '',
    icon: str = 'accessories-calculator',
    glyph: str = '',
) -> Result:
    """Construct a calculator/inline math card Result with an explicit expression."""
    copy_val = title if value is None else value
    act = Action('noop', '') if title in ('', '…') else Action('copy', copy_val)
    return Result(
        id=id,
        title=title,
        subtitle=subtitle,
        icon=icon,
        action=act,
        keywords=expression,
        glyph=glyph,
        tag=tag,
        expression=expression,
    )


@dataclass(frozen=True)
class Catalog:
    """Shared native results surface configuration."""
    placeholder: str = 'Search…'
    footer: str = ''
    heading: str = ''
    layout: Literal['list', 'grid', 'strip', 'list_detail'] | str = 'list'
    empty: str = 'No results'
    filters: tuple[str, ...] = ()
    preserve_order: bool = False
    primary_label: str = ''
    columns: int | None = None
    card_width: int | None = None
    card_height: int | None = None
    spacing: int | None = None
    show_search: bool | None = None
    show_footer: bool | None = None
    selection_style: Literal['border', 'fill', 'zoom'] | str = ''


@dataclass(frozen=True)
class Toast:
    """Transient host notification."""
    title: str
    message: str = ''
    tone: Literal['info', 'success', 'error'] | str = 'info'


@dataclass(frozen=True)
class View:
    nodes: tuple[Node, ...] = ()
    results: tuple[Result, ...] = ()
    title: str = ''
    error: str = ''
    catalog: Catalog | None = None
    actions: tuple[MenuAction, ...] = ()
    toast: Toast | None = None


@dataclass(frozen=True)
class Event:
    node_id: str
    name: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class HostServices:
    """Narrow host context passed to plugin search and event handlers."""
    config: dict[str, Any]
    cancelled: Callable[[], bool] = lambda: False


class Plugin(Protocol):
    """Entry modules export search(query, host) and optionally handle_event(event, host)."""
    def search(self, query: str, host: HostServices) -> View: ...
    def handle_event(self, event: Event, host: HostServices) -> View | Toast: ...


def plugin_config(host: HostServices | None, plugin_id: str) -> dict[str, Any]:
    """Return this plugin's resolved settings dictionary from HostServices."""
    cfg = getattr(host, 'config', None) if host is not None else None
    if not isinstance(cfg, dict):
        return {}
    plugins_map = cfg.get('plugins')
    if isinstance(plugins_map, dict):
        entry = plugins_map.get(plugin_id)
        if isinstance(entry, dict):
            sub = entry.get('config')
            return dict(sub) if isinstance(sub, dict) else dict(entry)
    direct = cfg.get(plugin_id)
    if isinstance(direct, dict):
        return dict(direct)
    return {}


def _field_default(spec: dict[str, Any]) -> Any:
    if 'default' in spec:
        return deepcopy(spec['default'])
    if spec.get('optional'):
        return None
    kind = spec['type']
    if kind == 'boolean':
        return False
    if kind == 'number':
        return 0
    if kind == 'color':
        return '000000ff'
    if kind == 'choice':
        return spec['options'][0]
    return [] if kind.endswith('_list') else ''


def _validate_setting_value(spec: dict[str, Any], data: Any) -> Any:
    kind, label = spec['type'], spec.get('label', spec['key'])
    if data is None and spec.get('optional'):
        return None
    if kind.endswith('_list'):
        if isinstance(data, str):
            try:
                data = json.loads(data) if data.strip() else []
            except (ValueError, RecursionError) as error:
                raise ValueError(f'{label}: stored list needs repair; add folders/items again.') from error
        if (not isinstance(data, list) or len(data) > spec.get('max_items', 16)
                or any(not isinstance(item, str) or not item or '\0' in item
                       or len(item) > spec.get('max_length', 4096) for item in data)):
            raise ValueError(f'{label}: use a bounded list of nonempty text values.')
        result: Any = list(dict.fromkeys(data))
    elif kind == 'boolean':
        if type(data) is not bool:
            raise ValueError(f'{label}: choose on or off.')
        result = data
    elif kind == 'number':
        if (type(data) not in (int, float) or not math.isfinite(data)
                or not spec.get('min', -1e9) <= data <= spec.get('max', 1e9)
                or spec.get('integer') and int(data) != data):
            raise ValueError(f'{label}: enter a finite number within the allowed range.')
        result = int(data) if spec.get('integer') else data
    else:
        if not isinstance(data, str) or '\0' in data or len(data) > spec.get('max_length', 1024):
            raise ValueError(f'{label}: enter bounded text.')
        if kind == 'choice' and data not in spec['options']:
            raise ValueError(f'{label}: select one of the declared choices.')
        if kind == 'color' and not re.fullmatch(r'#?[0-9a-fA-F]{6}([0-9a-fA-F]{2})?', data):
            raise ValueError(f'{label}: use RRGGBB or RRGGBBAA.')
        result = data
    if kind in ('directory', 'file', 'directory_list', 'file_list'):
        paths = result if isinstance(result, list) else ([result] if result else [])
        if any(not (path.startswith('/') or path.startswith('~/')) for path in paths):
            raise ValueError(f'{label}: use absolute paths or ~/ paths.')
    if spec.get('required') and result in ('', [], None):
        raise ValueError(f'{label}: a value is required.')
    return result


def validate_fields(fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate configuration schema definitions in plugin.json."""
    if not isinstance(fields, list) or len(fields) > 32:
        raise ValueError('Plugin configuration must have at most 32 fields')
    keys: set[str] = set()
    for spec in fields:
        if (not isinstance(spec, dict) or set(spec) - _SETTING_PROPS
                or not isinstance(spec.get('type'), str) or spec['type'] not in _SETTING_KINDS
                or not isinstance(spec.get('key'), str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,63}', spec['key'])
                or spec['key'] in keys or not isinstance(spec.get('label'), str)
                or not spec['label'].strip() or len(spec['label']) > 128):
            raise ValueError('Invalid plugin configuration field or unsupported field kind')
        keys.add(spec['key'])
        if spec.get('required') and spec.get('optional'):
            raise ValueError('A field cannot be both required and optional')
        for name in ('placeholder', 'help', 'group'):
            if name in spec and (not isinstance(spec[name], str) or len(spec[name]) > 1024):
                raise ValueError('Invalid field help/placeholder/group')
        for name in ('required', 'optional', 'advanced', 'integer'):
            if name in spec and type(spec[name]) is not bool:
                raise ValueError('Invalid field boolean metadata')
        for name, maximum in (('max_items', 1000), ('max_length', 4096), ('decimals', 6)):
            if name in spec and (type(spec[name]) is not int or not 0 <= spec[name] <= maximum):
                raise ValueError('Invalid field size/precision limit')
        for name in ('min', 'max', 'step'):
            if name in spec and (type(spec[name]) not in (int, float) or not math.isfinite(spec[name]) or abs(spec[name]) > 1e9):
                raise ValueError('Invalid numeric field bounds')
        if spec.get('min', -1e9) > spec.get('max', 1e9) or spec.get('step', 1) <= 0:
            raise ValueError('Invalid numeric field range/step')
        if spec['type'] == 'choice':
            options = spec.get('options')
            if (not isinstance(options, list) or not 1 <= len(options) <= 64
                    or any(not isinstance(item, str) or len(item) > 256 for item in options)
                    or len(set(options)) != len(options)):
                raise ValueError('Choice configuration needs bounded unique options')
        _validate_setting_value({**spec, 'required': False} if 'default' not in spec else spec, _field_default(spec))
    validate_settings([{**spec, 'required': False} for spec in fields], {})
    return fields


def validate_settings(fields: list[dict[str, Any]], values: dict[str, Any], partial: bool = False) -> dict[str, Any]:
    """Validate and normalize runtime plugin setting values against schema fields."""
    if not isinstance(values, dict):
        raise ValueError('Plugin settings must be a mapping')
    result = {
        spec['key']: _validate_setting_value(spec, values.get(spec['key'], _field_default(spec)))
        for spec in fields
        if not partial or spec['key'] in values
    }
    try:
        size = len(json.dumps(result, ensure_ascii=False, allow_nan=False).encode('utf-8'))
    except (ValueError, UnicodeError) as error:
        raise ValueError('Invalid settings text/number encoding') from error
    if size > 16384:
        raise ValueError('Plugin settings exceed 16 KiB')
    return result


def validate_toast(toast: Toast) -> None:
    if (not isinstance(toast, Toast) or toast.tone not in ('info', 'success', 'error')
            or not isinstance(toast.title, str) or not toast.title.strip() or len(toast.title) > 128
            or not isinstance(toast.message, str) or len(toast.message) > 512):
        raise ValueError('Invalid toast: nonempty title up to 128 chars, message up to 512, info/success/error tone required')


def _canonical_shortcut(value: str) -> str:
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError('Shortcut must be a string up to 64 characters')
    if not value:
        return ''
    parts = value.split('+')
    names = {'ctrl': 'Ctrl', 'alt': 'Alt', 'shift': 'Shift', 'meta': 'Meta'}
    if any(part.lower() not in names for part in parts[:-1]):
        raise ValueError('Unsupported shortcut modifier')
    modifiers = [names[part.lower()] for part in parts[:-1]]
    if len(set(modifiers)) != len(modifiers):
        raise ValueError('Duplicate shortcut modifier')
    key = parts[-1].upper()
    if not re.fullmatch(r'[A-Z0-9?\/]|F(?:[1-9]|1[0-9]|2[0-4])', key):
        raise ValueError('Shortcut key must be a letter, digit, ?, / or F1–F24')
    if (not key.startswith('F') or len(key) == 1) and not any(m in modifiers for m in ('Ctrl', 'Alt', 'Meta')):
        raise ValueError('Typing keys require Ctrl, Alt or Meta')
    if key == '/' and 'Shift' in modifiers:
        key = '?'
    if key == '?' and 'Shift' in modifiers:
        modifiers.remove('Shift')
    result = '+'.join([m for m in ('Ctrl', 'Alt', 'Shift', 'Meta') if m in modifiers] + [key])
    if result in _RESERVED_SHORTCUTS:
        raise ValueError('Shortcut is reserved for host navigation, help or editing')
    return result


def _validate_action(action: Action) -> None:
    if not isinstance(action, Action):
        raise ValueError('Plugin action must be an Action')
    if action.type not in _ACTION_TYPES:
        raise ValueError('Unsupported plugin action')
    if type(action.push) is not bool or action.push and action.type not in ('activate', 'query'):
        raise ValueError('Only activate/query actions may push navigation history')
    value = action.value
    if action.type == 'exec':
        if not isinstance(value, list) or not value or len(value) > 64 or not all(isinstance(part, str) and part for part in value):
            raise ValueError('exec action requires a nonempty argv list')
    elif not isinstance(value, str) or len(value) > 4096:
        raise ValueError('Action value must be a string up to 4096 characters')
    if action.type == 'back' and value != '':
        raise ValueError('Back actions use an empty value')


def validate_view(view: View) -> None:
    """Validate a View tree returned by a plugin."""
    if not isinstance(view, View):
        raise TypeError('Plugin must return plugin_api.View')
    seen: set[str] = set()
    node_count = 0

    def check_node(node: Node, depth: int) -> None:
        nonlocal node_count
        node_count += 1
        if depth > 16 or node_count > 2000:
            raise ValueError('Plugin view exceeds depth/node limits')
        if not isinstance(node, Node) or node.type not in _NODE_PROPS:
            raise ValueError('Unsupported plugin UI node')
        if not isinstance(node.id, str) or not node.id or len(node.id) > 128 or node.id in seen:
            raise ValueError('Plugin UI node IDs must be unique nonempty strings up to 128 characters')
        seen.add(node.id)
        if not isinstance(node.props, dict) or not isinstance(node.events, dict):
            raise ValueError('Plugin node props/events must be mappings')
        if set(node.props) - _NODE_PROPS[node.type]:
            raise ValueError(f'Unsupported properties for {node.type}')
        try:
            prop_limit = 6 * 131072 + 1024 if node.type == 'markdown' else 16384
            if len(json.dumps(node.props, ensure_ascii=False)) > prop_limit or len(json.dumps(node.events)) > 16384:
                raise ValueError('Plugin node data exceeds limits')
        except (TypeError, ValueError) as error:
            raise ValueError('Plugin node data must be JSON-compatible') from error
        if any(not isinstance(key, str) or len(key) > 64 for key in (*node.props, *node.events)):
            raise ValueError('Plugin node property/event names must be strings up to 64 characters')
        if set(node.events) - _NODE_EVENTS.get(node.type, frozenset()) or any(not isinstance(p, dict) for p in node.events.values()):
            raise ValueError(f'Unsupported events for {node.type}')
        if not isinstance(node.accessibility_label, str) or len(node.accessibility_label) > 512:
            raise ValueError('Invalid accessibility label')
        props = node.props
        if node.type == 'image_preview':
            source, alt = props.get('source'), props.get('alt', '')
            if not isinstance(source, str) or not source or len(source) > 4096 or '\0' in source or not Path(source).is_absolute():
                raise ValueError('Image source must be an absolute local path up to 4096 characters')
            if not isinstance(alt, str) or len(alt) > 512:
                raise ValueError('Image alt text must be a string up to 512 characters')
        if not isinstance(node.children, tuple) or (node.children and node.type not in ('row', 'column', 'form')):
            raise ValueError('Only row/column/form nodes accept tuple children')
        for child in node.children:
            check_node(child, depth + 1)

    if not isinstance(view.title, str) or len(view.title) > 256 or not isinstance(view.error, str) or len(view.error) > 512:
        raise ValueError('Invalid plugin view title/error')
    if view.toast is not None:
        validate_toast(view.toast)
    if not isinstance(view.nodes, tuple) or not isinstance(view.results, tuple):
        raise ValueError('Plugin view nodes/results must be tuples')
    for node in view.nodes:
        check_node(node, 1)
    if view.catalog is not None:
        cat = view.catalog
        if (not isinstance(cat, Catalog) or cat.layout not in ('list', 'grid', 'strip', 'list_detail')
                or type(cat.preserve_order) is not bool or not isinstance(cat.filters, tuple) or len(cat.filters) > 20
                or not all(isinstance(t, str) and len(t) <= 256 for t in (cat.placeholder, cat.footer, cat.heading, cat.empty, *cat.filters))):
            raise ValueError('Invalid native catalog description')
        for metric_name, lo, hi in (('columns', 1, 24), ('card_width', 40, 2048), ('card_height', 40, 2048), ('spacing', 0, 128)):
            val = getattr(cat, metric_name)
            if val is not None and (type(val) is not int or not lo <= val <= hi):
                raise ValueError(f'Invalid catalog {metric_name}')
        for bname in ('show_search', 'show_footer'):
            bval = getattr(cat, bname)
            if bval is not None and type(bval) is not bool:
                raise ValueError(f'Invalid catalog {bname}')
        if cat.selection_style not in ('', 'border', 'fill', 'zoom'):
            raise ValueError('Invalid catalog selection_style')
    if not isinstance(view.actions, tuple) or len(view.actions) > 32:
        raise ValueError('Plugin menu actions must be a tuple of at most 32 items')
    menu_ids, shortcuts = set(), set()
    for item in view.actions:
        if not isinstance(item, MenuAction) or not isinstance(item.id, str) or not item.id or len(item.id) > 128 or item.id in menu_ids:
            raise ValueError('Plugin menu action IDs must be unique nonempty strings up to 128 characters')
        menu_ids.add(item.id)
        chord = _canonical_shortcut(item.shortcut)
        if chord and chord in shortcuts:
            raise ValueError('Duplicate plugin menu shortcut')
        if chord:
            shortcuts.add(chord)
        _validate_action(item.action)
    if len(view.results) > 5000:
        raise ValueError('Plugin returned too many results')
    result_ids: set[str] = set()
    for result in view.results:
        if not isinstance(result, Result) or not isinstance(result.id, str) or not result.id or len(result.id) > 512 or result.id in result_ids:
            raise ValueError('Plugin result IDs must be unique nonempty strings')
        result_ids.add(result.id)
        if result.preview is not None:
            if not isinstance(result.preview, Node) or result.preview.type != 'image_preview' or result.preview.children or result.preview.events:
                raise ValueError('Result previews must be passive local image nodes')
            check_node(result.preview, 1)
        if result.action is not None:
            _validate_action(result.action)


def load_plugin(directory: Path | str, module_prefix: str = '_kite_plugin_') -> tuple[dict[str, Any], Any]:
    """Load a plugin package from disk for execution or standalone tests."""
    pkg_dir = Path(directory).resolve()
    manifest = json.loads((pkg_dir / 'plugin.json').read_text(encoding='utf-8'))
    entry = pkg_dir / manifest.get('entry', '__init__.py')
    mod_name = module_prefix + re.sub(r'[^a-zA-Z0-9_]', '_', manifest['id'])
    spec = importlib.util.spec_from_file_location(mod_name, str(entry), submodule_search_locations=[str(pkg_dir)])
    if spec is None or spec.loader is None:
        raise ValueError(f'Cannot load plugin: {entry}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return manifest, module


def serialize_node(node: Node | None, depth: int = 0) -> dict[str, Any] | None:
    """Serialize a declarative Node tree into standard KITE wire JSON."""
    if node is None or depth > 16:
        return None
    children = []
    for ch in (getattr(node, 'children', ()) or ()):
        sc = serialize_node(ch, depth + 1)
        if sc is not None:
            children.append(sc)
    out: dict[str, Any] = {
        'type': str(getattr(node, 'type', '')),
        'id': str(getattr(node, 'id', '')),
        'props': dict(getattr(node, 'props', {}) or {}),
    }
    if children:
        out['children'] = children
    events = dict(getattr(node, 'events', {}) or {})
    if events:
        out['events'] = events
    al = getattr(node, 'accessibility_label', '') or ''
    if al:
        out['accessibility_label'] = str(al)
    return out


def serialize_view(view: View, plugin_id: str) -> dict[str, Any]:
    """Serialize a View into the standard KITE NDJSON response payload."""
    rows = []
    for item in getattr(view, 'results', ()):
        act = getattr(item, 'action', None)
        kind = getattr(act, 'type', 'noop') if act else 'noop'
        val = getattr(act, 'value', '') if act else ''
        push = bool(getattr(act, 'push', False)) if act else False
        rid = 'plugin:' + plugin_id + ':' + str(item.id)
        if kind == 'activate':
            kind = 'plugin_action'
            val = {'result_id': item.id, 'value': val}
        elif kind == 'clipboard':
            kind = 'clip'
        rows.append({
            'id': rid,
            'title': item.title,
            'subtitle': item.subtitle or '',
            'icon': item.icon or 'application-x-executable',
            'glyph': getattr(item, 'glyph', '') or '',
            'keywords': getattr(item, 'keywords', '') or '',
            'expression': getattr(item, 'expression', '') or ((item.keywords or '') if item.id == 'math' else ''),
            'kind': kind,
            'value': val,
            'tag': getattr(item, 'tag', '') or '',
            'push': push,
            'preview': serialize_node(getattr(item, 'preview', None)),
        })
    if len(rows) > 240:
        rows = rows[:240]
    nodes = [sn for sn in (serialize_node(n) for n in (getattr(view, 'nodes', ()) or ())) if sn is not None]
    actions = []
    for ma in getattr(view, 'actions', ()) or ():
        act = getattr(ma, 'action', None)
        akind = getattr(act, 'type', 'noop') if act else 'noop'
        aval = getattr(act, 'value', '') if act else ''
        apush = bool(getattr(act, 'push', False)) if act else False
        if akind == 'activate':
            akind = 'plugin_action'
            aval = {'result_id': ma.id, 'value': aval}
        elif akind == 'clipboard':
            akind = 'clip'
        actions.append({
            'id': str(ma.id),
            'title': str(ma.title),
            'glyph': getattr(ma, 'glyph', '') or '',
            'shortcut': getattr(ma, 'shortcut', '') or '',
            'action_type': akind,
            'action_value': aval,
            'push': apush,
        })
    cat = getattr(view, 'catalog', None)
    filters = [str(f) for f in (getattr(cat, 'filters', ()) or ())] if cat else []
    catalog_obj: dict[str, Any] = {}
    if cat is not None:
        for k in ('layout', 'placeholder', 'empty', 'selection_style'):
            v = getattr(cat, k, '') or ''
            if v:
                catalog_obj[k] = str(v)
        for k in ('columns', 'card_width', 'card_height', 'spacing', 'show_search', 'show_footer'):
            v = getattr(cat, k, None)
            if v is not None:
                catalog_obj[k] = v
    err = getattr(view, 'error', '') or ''
    toast_text = None
    t = getattr(view, 'toast', None)
    if t is not None:
        tbody = getattr(t, 'message', '') or getattr(t, 'body', '') or ''
        toast_text = f'{t.title}: {tbody}'.strip(': ') if tbody else t.title
    return {
        'results': rows,
        'nodes': nodes,
        'actions': actions,
        'filters': filters,
        'catalog': catalog_obj or None,
        'error': err or None,
        'toast': toast_text,
    }


def serve_stdio(
    search_fn: Callable[[str, HostServices], View],
    handle_event_fn: Callable[[Event, HostServices], Any] | None = None,
    plugin_id: str | None = None,
    inline_fn: Callable[[str, HostServices], View | None] | None = None,
) -> None:
    """Serve a plugin over the standard KITE stdin/stdout NDJSON protocol."""
    import os
    pid = plugin_id or os.environ.get('KITE_PLUGIN_ID', '') or 'plugin'
    proto_out = sys.stdout
    sys.stdout = sys.stderr

    def send(obj: dict[str, Any]) -> None:
        proto_out.write(json.dumps(obj, ensure_ascii=False) + '\n')
        proto_out.flush()

    while True:
        raw = sys.stdin.readline()
        if not raw:
            break
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            settings = req.get('settings', {})
            host_cfg = {'plugins': {pid: {'config': settings}}, pid: settings}
            host = HostServices(host_cfg, lambda: False)
            op = req.get('op', 'search')
            if op == 'search':
                view = search_fn(req.get('query', ''), host)
                send({'status': 'ok', **serialize_view(view, pid)})
            elif op == 'inline':
                fn = inline_fn if callable(inline_fn) else search_fn
                view = fn(req.get('query', ''), host)
                if view is None:
                    send({'status': 'ok', 'results': []})
                else:
                    send({'status': 'ok', **serialize_view(view, pid)})
            elif op == 'event':
                if not callable(handle_event_fn):
                    send({'type': 'ok'})
                    continue
                rid = req.get('result_id', '')
                ev_name = req.get('event') or ('filter' if rid == 'catalog' else 'activate')
                ev_payload: dict[str, Any] = {'value': req.get('value'), 'query': req.get('query', '')}
                if isinstance(req.get('inputs'), dict):
                    ev_payload['inputs'] = req['inputs']
                res = handle_event_fn(Event(rid, ev_name, ev_payload), host)
                if isinstance(res, Toast):
                    body = getattr(res, 'message', '') or getattr(res, 'body', '') or ''
                    send({'type': 'toast', 'title': res.title, 'body': body, 'is_error': res.tone == 'error'})
                elif isinstance(res, View):
                    send({'type': 'view', **serialize_view(res, pid)})
                else:
                    send({'type': 'ok'})
            else:
                send({'status': 'error', 'error': f'Unknown op: {op}'})
        except Exception as exc:
            send({
                'status': 'error',
                'type': 'toast',
                'title': 'Plugin Error',
                'body': str(exc),
                'is_error': True,
                'error': str(exc),
            })


def run_plugin_stdio(plugin_dir: Path | str | None = None, plugin_id: str | None = None) -> None:
    """Load a Python plugin package and serve it over KITE's standard NDJSON protocol."""
    import os
    target_dir = Path(plugin_dir or os.environ.get('KITE_PLUGIN_DIR') or '.').resolve()
    manifest, mod = load_plugin(target_dir, module_prefix='kite_plugin_')
    pid = plugin_id or os.environ.get('KITE_PLUGIN_ID') or manifest['id']
    serve_stdio(
        mod.search,
        getattr(mod, 'handle_event', None),
        plugin_id=pid,
        inline_fn=getattr(mod, 'inline', None),
    )


__all__ = [
    'API_VERSION',
    'Action',
    'Catalog',
    'Event',
    'HostServices',
    'MenuAction',
    'Node',
    'Plugin',
    'Result',
    'Toast',
    'View',
    'calc_result',
    'load_plugin',
    'plugin_config',
    'run_plugin_stdio',
    'serialize_node',
    'serialize_view',
    'serve_stdio',
    'validate_fields',
    'validate_settings',
    'validate_toast',
    'validate_view',
]

if __name__ == '__main__':
    import plugin_api as _self_api
    args = sys.argv[1:]
    _self_api.run_plugin_stdio(args[0] if len(args) >= 1 else None, args[1] if len(args) >= 2 else None)
