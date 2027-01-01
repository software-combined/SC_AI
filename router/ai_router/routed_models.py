"""Publish the mixed Codex list and the routed-only list beside it.

Switch Codex uses `routed-models.json` on external-only connections.
Both files use the same provider results and company policy. When access
drops to zero, existing connections need a loadable file with no selectable
models. A fresh switch needs a real row.
Hidden bare Luna IDs let Codex select its metadata helper without falling
back to the first chat model. Only recognised helpers use the external alias.
"""
import json
from pathlib import Path

from . import catalogue, codex_helpers, model_policy
from .atomic_write import replace_json
from .availability_scope import ROUTED_NAME as NAME
from .events import log_event
from .picker import selection


def refresh_files(home, available, openai_mode=None, *, allowed=None, lookup=None):
    """Give each file a chance to drop stale models even if the other write fails."""
    # The running service cannot route a newly granted model until its next start.
    allowed = model_policy.restrict_picker(home, allowed)
    custom = selection.projection(home, 'codex', allowed, lookup)
    try:
        sync(home, available, allowed, custom)
    except Exception:  # noqa: BLE001 - an independent mixed write must still run
        log_event('models_catalogue_sync_failed', catalogue='routed')
        routed_ok = False
    else:
        routed_ok = True
    catalogue.merge_file(Path(home) / 'mixed-models.json', openai_mode=openai_mode,
                         available=available, allowed=allowed, custom=custom)
    return routed_ok


def sync(home, available, allowed, custom=None):
    """Rewrite the list from `available`, a live snapshot's id set; True when written."""
    if available is None and custom is None:
        return False
    path = Path(home) / NAME
    merged = catalogue.merge({'models': []}, include_twins=True, allowed=allowed,
                             available=available, custom=custom)
    helper = codex_helpers.LUNA_TWIN
    if helper in (available or ()) and (allowed is None or helper in allowed):
        merged['models'].extend(codex_helpers.aliases(merged['models']))
    replace_json(path, catalogue.for_file(merged))
    return True


def rows(home):
    """The list's rows, or () when the file is missing, unreadable or malformed."""
    try:
        models = json.loads((Path(home) / NAME).read_text()).get('models')
    except (OSError, ValueError, AttributeError, RecursionError):
        return ()
    if not isinstance(models, list) or not all(isinstance(row, dict) for row in models):
        return ()
    return tuple(models)
