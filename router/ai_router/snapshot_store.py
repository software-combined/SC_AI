"""Persisted availability snapshots (Plan 145 leaf).

One owner per provider document: the default external provider keeps
`models-availability.json`; every other provider gets
`models-availability-<provider>.json` beside it. Read, write and clear
share one shape check. Pure file handling; network and in-memory state
stay in availability.py.
"""
import json
import math
import time
from pathlib import Path

from . import provider_defs
from .atomic_write import replace_json
from .events import log_event
from .picker import offers

SNAPSHOT_NAME = 'models-availability.json'


def path(home, provider_id=None):
    provider_id = provider_id or provider_defs.DEFAULT_EXTERNAL
    if provider_id == provider_defs.DEFAULT_EXTERNAL:
        return Path(home) / SNAPSHOT_NAME
    return Path(home) / f'models-availability-{provider_id}.json'


def read(home, provider_id=None):
    """Persisted snapshot dict, or None when absent or malformed."""
    try:
        doc = json.loads(path(home, provider_id).read_text())
    except (OSError, ValueError, RecursionError):
        return None
    if (not isinstance(doc, dict) or not isinstance(doc.get('key'), str)
            or not isinstance(doc.get('region'), str)
            or not isinstance(doc.get('models'), list)
            or any(not isinstance(s, str) for s in doc['models'])
            or type(doc.get('fetched_at')) not in (int, float)):
        return None
    try:
        fetched = float(doc['fetched_at'])
    except OverflowError:
        return None
    targets = doc.get('targets', {})
    if not isinstance(targets, dict) or not math.isfinite(fetched):
        return None
    return {'targets': targets, 'key': doc['key'], 'region': doc['region'],
            'models': frozenset(doc['models']), 'fetched_at': fetched,
            'offers': offers.parse(doc.get('offers'))}


def write(home, provider_id, fingerprint, region, ids, targets=None, choices=()):
    """Persist one provider snapshot; False when the home is unwritable."""
    try:
        replace_json(path(home, provider_id),
                     {'key': fingerprint, 'region': region,
                      'targets': targets or {}, 'models': sorted(ids), 'fetched_at': time.time(),
                      'offers': [vars(item) for item in choices]})
    except OSError:
        return False
    return True


def clear(home, provider_id=None):
    """Remove the cache, or invalidate it if replacement still works."""
    try:
        path(home, provider_id).unlink()
    except FileNotFoundError:
        return True
    except OSError:
        # An empty fingerprint cannot match any key on the next offline boot.
        if write(home, provider_id, '', '', ()):
            return True
        log_event('models_availability_cache_clear_failed', provider=provider_id)
        return False
    return True
