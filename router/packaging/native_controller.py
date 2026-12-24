"""Keep installer and download access available across runtime rollbacks.

Only manifest-verified release files enter the controller. Windows completion
can select a matching retained version; other callers preserve a newer controller.
"""
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loader  # noqa: E402
from native_payload import retain_directory  # noqa: E402


def _version(text):
    if not re.fullmatch(r'\d+(?:\.\d+){2,3}', text):
        raise ValueError('invalid controller version')
    return tuple(map(int, text.split('.')))


def installer(home):
    home = Path(home)
    try:
        version = (home / 'control-version').read_text().strip()
        _version(version)
    except (OSError, ValueError):
        return None
    path = home / 'control' / version / 'packaging' / 'install.py'
    return path if path.is_file() else None


def launcher_source(home, source):
    """A runtime install cannot downgrade a newer retained update launcher."""
    selected = installer(home)
    if selected:
        try:
            if _version(selected.parent.parent.name) >= _version(
                    (Path(source) / 'packaging/VERSION').read_text().strip()):
                return selected.parent.parent
        except (OSError, ValueError):
            return selected.parent.parent  # Unknown source identity cannot downgrade verified maintenance.
    return Path(source)


def install(home, source, *, activate=True, allow_rollback=False):
    """Verify before activation; Windows matching completion may select an older version."""
    home, source = Path(home), Path(source).resolve()
    manifest = json.loads((source / 'MANIFEST.json').read_text())
    version = (source / 'packaging' / 'VERSION').read_text().strip()
    candidate = _version(version)
    if manifest.get('version') != version:
        raise ValueError('controller identity mismatch')
    previous = installer(home)
    if previous and _version(previous.parent.parent.name) > candidate and not allow_rollback:
        return previous
    destination = home / 'control' / version
    destination.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if destination.is_symlink():
        raise ValueError('unsafe controller folder')
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        stage = Path(temporary) / 'release'
        reuse = destination.exists()
        if not reuse:
            stage.mkdir()
        for name, digest in manifest['files'].items():
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('unsafe controller member')
            member = source / relative
            if source not in member.resolve().parents:
                raise ValueError('unsafe controller file link')
            if hashlib.sha256(member.read_bytes()).hexdigest() != digest:
                raise ValueError('controller checksum mismatch')
            if reuse:
                if (source != destination and
                        hashlib.sha256((destination / relative).read_bytes()).hexdigest() != digest):
                    raise ValueError('installed controller files changed')
                continue
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(member, target)
        if not reuse:
            shutil.copy2(source / 'MANIFEST.json', stage / 'MANIFEST.json')
            retain_directory(stage, destination)
    if activate:
        _point(home, version)
    return destination / 'packaging' / 'install.py'


def _point(home, version):
    loader.load(Path(__file__).with_name('atomic_write.py')).replace_text(home / 'control-version', version + '\n')
