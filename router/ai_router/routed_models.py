"""Publish the routed-only Codex list beside the mixed list.

Switch Codex uses `routed-models.json` on external-only connections.
Both files use the same provider results and company policy. When access
drops to zero, existing connections need a loadable file with no selectable
models. A fresh switch needs a real row.
Hidden bare Luna IDs let Codex select its metadata helper without falling
back to the first chat model. Only recognised helpers use the external alias.
"""
import json
from pathlib import Path

from . import catalogue, codex_helpers
from .atomic_write import replace_json
from .availability_scope import ROUTED_NAME as NAME


def sync(home, available, allowed):
    """Rewrite the list from `available`, a live snapshot's id set; True when written."""
    if available is None:
        return False
    path = Path(home) / NAME
    merged = catalogue.merge({'models': []}, include_twins=True, allowed=allowed,
                             available=available)
    helper = codex_helpers.LUNA_TWIN
    if helper in available and (allowed is None or helper in allowed):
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
