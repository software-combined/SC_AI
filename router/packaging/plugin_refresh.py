"""Keep optional plugin work bounded during a Router installation."""
import json
import os
import re
import subprocess
import tomllib
from pathlib import Path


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
            # The Chat spend binding can change even with the same plugin version.
            if not cache.is_dir() or any(
                    not (cache / path.relative_to(source)).is_file()
                    or (cache / path.relative_to(source)).read_bytes() != path.read_bytes()
                    for path in source.rglob('*') if path.is_file()):
                changed.append(name)
        return changed
    except (OSError, ValueError, TypeError, KeyError):
        return None  # Unknown layout or choices: ask the client before making changes.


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
