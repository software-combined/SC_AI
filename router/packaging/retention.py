"""Best-effort cleanup under install.lock, after activation and delivery."""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import loader

inventory = loader.load(Path(__file__).parent / 'platforms/retention.py')

VERSION = r'[0-9]+(?:\.[0-9]+){2,3}'
SETUP = re.compile(r'(' + VERSION + r')-([a-f0-9]{16})(?:-repair-[a-f0-9]{12})?')
POINTERS = {'releases': 'current', 'control': 'control-version', 'setup': 'setup-current'}


def _plain(path):
    info = path.lstat()
    return not (stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0)
                & stat.FILE_ATTRIBUTE_REPARSE_POINT or path.is_mount())


def _version(path):
    """Only claim an installer directory with a matching name and identity."""
    if not _plain(path) or not path.is_dir():
        return None
    if path.parent.name == 'setup':
        match = SETUP.fullmatch(path.name)
        if match and _plain(path / 'installer.json'):
            doc = json.loads((path / 'installer.json').read_text())
            if (doc.get('version') == match[1] and doc['sha256'][:16] == match[2]
                    and (path / 'runtime').is_dir()):
                return match[1]
    elif re.fullmatch(VERSION, path.name):
        if path.parent.name == 'releases' and not any(path.iterdir()):
            return path.name
        marker = path / 'packaging/VERSION'
        if _plain(marker.parent) and _plain(marker) and marker.read_text().strip() == path.name:
            if path.parent.name == 'releases':
                return path.name
            manifest = path / 'MANIFEST.json'
            if _plain(manifest) and json.loads(manifest.read_text()).get('version') == path.name:
                return path.name
    return None


def _candidates(home, tree, keep):
    root = home / tree
    if not root.exists() or not _plain(root):
        return []
    owned = {}
    for path in root.iterdir():
        try:
            version = _version(path)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        if version:
            owned[path] = version
    if len(owned) <= 3:
        return []
    pointer = home / POINTERS[tree]
    active = None
    if os.path.lexists(pointer):
        if not _plain(pointer):
            return []
        active = owned.get(root / pointer.read_text().strip())
        if not active:
            return []
    elif tree != 'releases':
        return []
    versions = sorted(set(owned.values()), key=lambda v: tuple(map(int, v.split('.'))), reverse=True)
    active = active or versions[0]
    previous = [v for v in versions if v != active][:2]
    return [p for p, v in owned.items() if v != active and v not in previous and v not in keep]


def _references(home, python):
    yield str(python)
    yield sys.executable
    yield __file__
    yield os.environ.get('SCG_NATIVE_RESOURCES', '')
    yield inventory.optional(home / 'claude-profile-hook-receipt.json')
    skills = loader.load(Path(__file__).with_name('agent_skills.py'))
    yield inventory.optional(skills.marketplace_root() / 'plugins/scg-chat-spend/codex-mcp.json')
    yield from inventory.processes()


def _protected(candidates, references):
    # Reduce paths immediately. Never persist command lines or process details.
    paths = {(p.parent.name, p.name): p for p in candidates}
    pattern = re.compile(r'/(setup|control|releases)/([0-9a-z.-]+)')
    pins = set()
    for text in references:
        normalized = text.replace('\\\\', '/').replace('\\', '/').casefold()
        for key in pattern.findall(normalized):
            if key in paths:
                pins.add(paths[key])
    return pins


def prune(home, keep, *, native=False, python=None):
    """Unknown process state defers cleanup. Scheduler pins also come from the backend."""
    try:
        if not _plain(home) or any(os.path.lexists(home / name) for name in (
                'installation-pending.json', 'codex-switch-pending.json',
                '.claude-profile-rotation-pending.json', '.router-removed')):
            return
        candidates = _candidates(home, 'releases', keep)
        if native:
            extra = _candidates(home, 'setup', keep) + _candidates(home, 'control', keep)
            if extra:
                pinned = _protected(extra, inventory.jobs())
                candidates.extend(p for p in extra if p not in pinned)
        if not candidates:
            return
        pinned = _protected(candidates, _references(home, python))
        for path in candidates:
            if path in pinned or not _plain(path.parent) or not _version(path) or inventory.locked(path):
                continue
            pointer = home / POINTERS[path.parent.name]
            if os.path.lexists(pointer):
                if not _plain(pointer) or pointer.read_text().strip() == path.name:
                    continue
            elif path.parent.name != 'releases':
                continue
            shutil.rmtree(path, ignore_errors=True)
    except (OSError, ValueError, subprocess.SubprocessError):
        return  # An unavailable inventory or a locked file can wait for the next install.
