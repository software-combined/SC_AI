"""The authenticated local desktop editor. Never make a model call from this route."""
import json
from . import preferences, selection
from .. import availability, atomic_write, errors
from ..clients.roster import CLIENT_IDS


def _save(home, client, view, fields):
    custom = fields.get('custom')
    ids = fields.get('selected')
    if (type(custom) is not bool or not isinstance(ids, list)
            or any(not isinstance(key, str) or key not in view.rows for key in ids)):
        raise ValueError('Invalid selection')
    current = view.selected()
    if not custom and view.preference.selected is None and set(ids) == current:
        return  # Keep the first Custom selection in step with Crafted until edited.
    selected = current - view.rows.keys()
    preferences.save(home, client, view.preference, custom, selected.union(ids))


def _body(handler):
    headers = handler.headers
    if (headers.get('Transfer-Encoding') or headers.get('Content-Encoding')
            or headers.get('Content-Type') != 'application/json'
            or len(headers.get_all('Content-Length', [])) != 1):
        raise ValueError('Expected one JSON body')
    size = int(headers['Content-Length'])
    if not 0 < size <= preferences.MAX_BYTES:
        raise ValueError('Invalid length')
    data = handler.rfile.read(size)
    if len(data) != size:
        raise ValueError('Incomplete body')
    fields = json.loads(data)
    if not isinstance(fields, dict):
        raise ValueError('Expected an object')
    return fields


def serve(handler, client, via_path):
    """Only bearer-authenticated native requests may read or change a picker."""
    if via_path or handler.headers.get('Origin') or client not in CLIENT_IDS:
        return handler.error(errors.forbidden())
    credentials = handler.server.credentials
    home, allowed = credentials.home, handler.server.state.get('allowed_models')
    try:
        fields = _body(handler) if handler.command == 'POST' else None
        with availability.catalogue_lock:
            view = selection.view(home, client, allowed, availability.current, credentials)
            if fields is None:
                reply = view.document()
            else:
                if fields.get('revision') != view.revision():
                    raise atomic_write.ConcurrentChange('Stale model list')
                _save(home, client, view, fields)
                applied = client != 'codex' or availability.sync_catalogue(home, allowed=allowed)
                reply = {'saved': True, 'applied': applied}
    except atomic_write.ConcurrentChange:
        return handler.error(errors.RouterError(409, 'PICKER_CHANGED', 'Reload the model list before saving.'))
    except (ValueError, RecursionError):
        return handler.error(errors.invalid_payload())
    except OSError:
        return handler.error(errors.RouterError(503, 'PICKER_UNAVAILABLE', 'Check access to Router settings.'))
    return handler.send_json(200, reply, {'Cache-Control': 'no-store'})
