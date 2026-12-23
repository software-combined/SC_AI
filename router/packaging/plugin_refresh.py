"""Keep optional plugin work bounded during a Router installation."""
import json
import os
import re
import subprocess
import tomllib
from pathlib import Path


def _matches(source, cached):
    if not cached.is_file():
        return False
    left, right = source.read_bytes(), cached.read_bytes()
    if left == right:
        return True
    # Windows checkouts and release archives can differ only in text line endings.
    return (source.suffix in {'.json', '.py', '.html', '.mjs', '.md'}
            and left.replace(b'\r\n', b'\n') == right.replace(b'\r\n', b'\n'))


def pending(root, names, marketplace):
    """Use only explicit Codex choices for our already registered local source."""
    root = Path(root)
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    try:
        config = tomllib.loads((home / 'config.toml').read_text(encoding='utf-8'))
        entry = config['marketplaces'][marketplace]
        if entry['source_type'] != 'local' or not root.samefile(entry['source']):
            return None
        changed = []
        for name in names:
            enabled = config['plugins'][name + '@' + marketplace]['enabled']
            if type(enabled) is not bool:
                return None
            if not enabled:
                continue
            source = root / 'plugins' / name
            manifest = json.loads((source / '.codex-plugin/plugin.json').read_text(encoding='utf-8'))
            version = manifest['version']
            if not re.fullmatch(r'\d+(?:\.\d+){2,3}', version):
                return None
            cache = home / 'plugins/cache' / marketplace / name / version
            differences = []
            for path in source.rglob('*'):
                if not path.is_file():
                    continue
                relative = path.relative_to(source)
                cached = cache / relative
                if not _matches(path, cached):
                    differences.append(relative)
            if (marketplace == 'scg-agent-plugins' and name == 'scg-chat-spend'
                    and differences == [Path('codex-mcp.json')]):
                import chat_spend_binding
                if chat_spend_binding.refresh_cached(source, cache):
                    continue
            if differences:
                changed.append(name)
        return changed
    except (OSError, ValueError, TypeError, KeyError):
        return None  # Unknown layout or choices: ask the client before making changes.


def fallback_names(client, root, names, marketplace, installed, off):
    """A new sibling can force discovery after Chat Spend was already rebound."""
    active = [name for name in names if name not in off]
    chat = 'scg-chat-spend'
    if (client == 'codex' and marketplace == 'scg-agent-plugins' and chat in active
            and f'{chat}@{marketplace}' in installed and pending(root, [chat], marketplace) == []):
        active.remove(chat)
    return active


def bounded(run):
    """Share read-only listings across both marketplaces for this install only."""
    listings = {}

    def invoke(command, **kwargs):
        if command[1:2] != ['plugin'] or command[-2:] != ['list', '--json']:
            return run(command, **kwargs)
        key = tuple(command)
        if key not in listings:
            try:
                listings[key] = run(command, **kwargs)
            except subprocess.TimeoutExpired:
                listings[key] = subprocess.CompletedProcess(command, 1)
        return listings[key]

    return invoke
