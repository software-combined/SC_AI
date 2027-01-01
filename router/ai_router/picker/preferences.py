"""Private, independent model-picker choices. Only the Router service writes these."""
import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path

from .. import atomic_write
from ..clients.roster import CLIENT_IDS
from . import offers

MAX_BYTES = 1024 * 1024


def path(home, client):
    if client not in CLIENT_IDS:
        raise ValueError('Unsupported picker')
    return Path(home) / f'picker-{client}.json'


@dataclass(frozen=True)
class Preference:
    custom: bool = False
    selected: frozenset | None = None
    source: bytes | None = None
    damaged: bool = False

    def require_source(self):
        if self.damaged and self.source is None:
            raise OSError('Cannot safely replace unreadable picker settings')

    @property
    def revision(self):
        return hashlib.sha256(b'new' if self.source is None else self.source).hexdigest()


def _check_file(file):
    """A saved choice belongs to one client, even if both names point to a regular file."""
    try:
        info = file.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise OSError('Expected an unlinked regular settings file')


def read(home, client):
    """Missing means Crafted. Damaged settings must not enable private previews."""
    if home is None:
        return Preference()
    file = path(home, client)
    try:
        _check_file(file)
        with file.open('rb') as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise OSError('Picker settings too large')
    except FileNotFoundError:
        return Preference()
    except OSError:
        return Preference(True, frozenset(), damaged=True)
    try:
        doc = json.loads(raw)
    except (ValueError, RecursionError):
        doc = None
    if isinstance(doc, dict) and doc.keys() - {'custom', 'selected'}:
        # A newer Router may own fields this version cannot preserve.
        return Preference(True, frozenset(), damaged=True)
    if (not isinstance(doc, dict) or type(doc.get('custom')) is not bool
            or not isinstance(doc.get('selected'), list)
            or not all(offers.valid_identifier(item) for item in doc['selected'])):
        return Preference(True, frozenset(), raw, damaged=True)
    return Preference(doc['custom'], frozenset(doc['selected']), raw)


def save(home, client, previous, custom, selected):
    """Commit one complete preference or leave the previous file in place."""
    previous.require_source()
    if type(custom) is not bool or not all(offers.valid_identifier(item) for item in selected):
        raise ValueError('Invalid selection')
    doc = {'custom': custom, 'selected': sorted(selected)}
    size = len((json.dumps(doc, indent=2) + '\n').replace('\n', os.linesep))
    if size > MAX_BYTES:
        raise ValueError('Too many selections')
    file = path(home, client)
    _check_file(file)
    atomic_write.replace_json(file, doc, expected=previous.source)
