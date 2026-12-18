"""First-run key window over the loopback router (Plan 047 G, stdlib only).

The installer normally opens a native popup (`ai_router.key_prompt`) and the
running router spawns one when a request arrives keyless. Both submit here,
through the same single-use nonce route the HTML page uses, so validation,
owner-only storage and nonce closure stay in one place. The URL
carries a short-lived nonce distinct from the long-lived path token. Browsers
POST with an Origin header, so the route enforces same-origin itself; the
generic DNS-rebinding rejection stays closed for everything else.
"""
import hmac
import json
import os
import sys
import time
from contextlib import nullcontext
from http.client import HTTPException
from pathlib import Path
from urllib.parse import parse_qsl

from . import atomic_write, key_prompt, key_store, provider_defs, setup_page, state as state_mod
from .events import log_event

_ON_WINDOWS = os.name == 'nt'

SETUP_TTL_S = 15 * 60
FORM_LIMIT = 4096


setup_pending = state_mod.setup_pending


def valid_nonce(state, nonce, now=None):
    """Constant-time nonce check that also honors expiry (single-use on success)."""
    if not isinstance(nonce, str) or not nonce:
        return False
    cfg = state.get('setup') if isinstance(state, dict) else None
    expected = cfg.get('nonce') if isinstance(cfg, dict) else None
    if not isinstance(expected, str) or not expected:
        return False
    # Byte compares (Plan 136): compare_digest rejects non-ASCII str with
    # TypeError, which would drop a live setup-window request.
    if not hmac.compare_digest(nonce.encode('iso-8859-1'), expected.encode('iso-8859-1')):
        return False
    return setup_pending(state, now)


def same_origin(origin, port):
    return origin is None or origin == f'http://127.0.0.1:{port}'


def handle_setup(state, home, nonce, is_post, form, _urlopen=None, _now=None):
    """(status, html body) for an already-routed setup request."""
    provider_id = key_store.window_provider(state)
    if not valid_nonce(state, nonce, _now):
        return 404, setup_page.not_found()
    if not is_post:
        return 200, setup_page.form(nonce, provider_id)
    status, result = _submit(state, home, form, _urlopen)
    if result.get('ok'):
        return status, setup_page.done(result.get('label'), result.get('limit'),
                                       result.get('usage'),
                                       result.get('mode') or state.get('openai_mode', ''),
                                       state.get('clients', 'codex'))
    return status, setup_page.form(nonce, provider_id, result.get('error'))


def handle_setup_json(state, home, nonce, form, _urlopen=None, _now=None, *, _lock=None):
    """(status, payload) for a popup POST; the same checks as the page."""
    pending = state.get('setup') if isinstance(state, dict) else None
    if not valid_nonce({'setup': pending}, nonce, _now):
        return 404, {'ok': False, 'error': 'unknown or expired setup link; '
                                           're-run the installer'}
    if form == b'cancel=1':
        return _cancel_setup(state, home, pending.copy(), nonce, _urlopen, _now, _lock)
    return _submit(state, home, form, _urlopen)


def _cancel_setup(state, home, pending, nonce, fetch, now, lock):
    """Close a replacement window only while its existing key still verifies."""
    from . import availability

    refused = 409, {'ok': False}
    provider = key_store.window_provider({'setup': pending})
    definition = provider_defs.get(provider)
    if not definition or not definition.key_info_url or definition.key_info_shape not in key_store.KEY_INFO_READERS:
        return refused
    try:
        key = availability.current_key(home, provider)
        if not isinstance(key, str) or not key:
            return refused
        key_store.check_key(provider, key, fetch)
        with lock if lock is not None else nullcontext():
            if state.get('setup') != pending:
                return refused
            cleared = False

            def clear(doc):
                nonlocal cleared
                cleared = (doc.get('setup') == pending and valid_nonce(doc, nonce, now)
                           and availability.current_key(home, provider) == key)
                if cleared:
                    doc.pop('setup')

            if _update_state(home, clear) is None or not cleared:
                return refused
            state.pop('setup', None)
    except (OSError, ValueError, HTTPException):
        return refused
    return 200, {'ok': True}


def _submit(state, home, form, _urlopen):
    """(status, result) for a setup POST: one writer, both renderers."""
    _fetch = _urlopen or key_store._open_without_redirects
    provider_id = key_store.window_provider(state)
    fields = dict(parse_qsl(form.decode('utf-8', 'replace'), keep_blank_values=True))
    key = fields.get('key', '').strip()
    # The popup and the page send only the key, so saved modes stay as the
    # installer set them. Older callers may still send a mode, which is
    # validated and saved; their starter `profile` field is ignored.
    mode = fields.get('mode')
    claude_mode = fields.get('claude_mode')
    if not key:
        return 422, {'ok': False, 'error': 'paste a key before saving'}
    if mode is not None and mode not in ('subscription', 'none'):
        return 422, {'ok': False, 'error': 'unknown choice; resubmit the form'}
    if claude_mode is not None and claude_mode not in ('subscription', 'none'):
        return 422, {'ok': False, 'error': 'unknown choice; resubmit the form'}
    try:
        label, limit, usage = key_store.check_key(provider_id, key, _fetch)
    except ValueError as exc:
        return 422, {'ok': False, 'error': str(exc)}
    except OSError:
        return 502, {'ok': False, 'error': 'could not reach %s; retry shortly'
                                        % provider_defs.label_for(provider_id)}
    error = save_checked_key(home, provider_id, key,
        lambda stored: key_store._stored_key_live(provider_id, stored, _fetch))
    if error:
        return error
    if not _finish_setup(state, home, mode, claude_mode):
        return 500, {'ok': False, 'key_saved': True, 'error':
                     'Your key is saved, but setup needs attention. '
                     'Open Softcom Router and choose Check setup, or contact Software Combined IT.'}
    return 200, {'ok': True, 'label': label, 'limit': limit, 'usage': usage,
                 'mode': mode, 'claude_mode': claude_mode or ''}


def save_checked_key(home, provider_id, key, check_live=None):
    """Share the protected writer without changing clients or first-run setup."""
    try:
        key_path = key_store.store_key(home, key, provider_id, _check_live=check_live)
    except key_store.KeyExists:
        return 409, {'ok': False, 'error':
                     'A key is already saved. Open Softcom Router and choose Check setup.'}
    except OSError:
        return 500, {'ok': False, 'error': 'could not store the key'}
    if _ON_WINDOWS:
        # A Windows setup window never leaves an exposed key: refuse instead.
        from . import winacl
        try:
            winacl.check(key_path)
            protected = True
        except SystemExit:
            protected = False
        if not protected:
            try:
                key_path.unlink()
            except OSError:
                return 500, {'ok': False, 'error':
                             'could not protect %s; delete it and resubmit this page'
                             % key_path}
            return 500, {'ok': False, 'error': 'could not protect the key file'}
    return None


def open_key_window(server, home, provider_id=None, _opener=None, _prompt=None):
    """Mint one setup nonce and open the key window; True when opened.

    Plan 107 Stage 3: at most one window per live nonce. When
    `setup_pending` already holds, the existing page is the window and no
    new nonce is minted. The nonce stays bound to the provider it was
    minted for: a request for another provider is deferred until that
    window closes, so a key can never be saved under the wrong provider.

    Plan 139: the native popup is the primary window and runs on its own
    worker thread (it submits back to this server). The URL carries the
    per-install path token: it is printed only on a TTY and otherwise
    recorded as a token-free event.
    """
    import secrets as _secrets
    import webbrowser as _webbrowser
    opener = _opener or _webbrowser.open
    prompt = _prompt or key_prompt.open_window
    state = server.state
    if not provider_defs.is_external(provider_id):
        provider_id = provider_defs.DEFAULT_EXTERNAL
    with server.lock:
        if setup_pending(state):
            # The open window keeps collecting for its own provider. The
            # caller still answers its request; only the window defers.
            return key_store.window_provider(state) == provider_id
        nonce = _secrets.token_urlsafe(32)
        expires = int(time.time()) + SETUP_TTL_S

        def mint(doc):
            doc['setup'] = {'nonce': nonce, 'expires': expires,
                            'provider': provider_id}
        try:
            if _update_state(home, mint) is None:
                return False
        except (OSError, ValueError):
            return False
        if isinstance(state, dict):
            mint(state)
        url = ('http://127.0.0.1:%s/%s/setup/%s'
               % (state.get('port'), state.get('token'), nonce))
    try:
        opened = prompt(url, thread=True, opener=opener,
                        provider_id=provider_id) is not False
    except (OSError, ValueError):
        try:
            opened = opener(url) is not False
        except OSError:
            opened = False
    if sys.stdout.isatty():
        print('open %s to connect your %s key'
              % (url, provider_defs.label_for(provider_id)))
    else:
        log_event('setup_window_opened' if opened else 'setup_window_pending',
                  port=state.get('port'), path='/setup/')
    return opened



def _update_state(home, mutate):
    # A crash between create and replace leaves the deterministic tmp behind;
    # the writer's default policy clears it once and retries, so a later nonce
    # mint or close cannot fail closed forever until someone unlinks it by hand.
    try:
        return state_mod.update(home, mutate, atomic_write, mode=None,
                                tmp_name=state_mod.STATE_NAME + '.setup.tmp')
    except atomic_write.StaleTmp:
        # Only a leftover we could not clear is remapped; every other OSError
        # keeps its own reason for the caller.
        raise OSError('could not replace %s' % state_mod.path(home))


def _finish_setup(state, home, mode=None, claude_mode=None):
    """Drop the nonce and persist any mode an older caller still sends."""
    def finish(doc):
        doc.pop('setup', None)
        if mode in ('subscription', 'none'):
            doc['openai_mode'] = mode
        if claude_mode in ('subscription', 'none'):
            doc['claude_mode'] = claude_mode
            doc['anthropic_mode'] = claude_mode

    try:
        from . import catalogue
        doc = state_mod.read(state_mod.path(home))
        if doc is None:
            return False
        from . import availability as _availability
        from . import provider_defs as _defs
        # A fresh key changes what its provider allows: refresh every
        # provider whose key now resolves, so a provider that was keyless
        # at startup joins availability without a service restart.
        _refreshed = False
        for _defn in _defs.external_defs():
            _key = _availability.current_key(home, _defn.id)
            _region = (_availability.current_bedrock_region(home)
                       if _defn.regional
                       else _availability.current_region(home))
            _host = _defs.host_for(_defn.id, _region)
            if _key and _host:
                _refreshed = (_availability.refresh(
                    _defn.id, _host, _key, home, _region) is not None
                    or _refreshed)
        # No successful refresh: keep today's file rather than hiding
        # every row behind an empty set.
        _avail = _availability.combined_ids() if _refreshed else None
        catalogue.merge_file(Path(home) / 'mixed-models.json',
                             openai_mode=mode or doc.get('openai_mode', 'subscription'),
                             available=_avail)
        if _update_state(home, finish) is None:
            return False
    except (OSError, ValueError):
        return False
    if isinstance(state, dict):
        finish(state)
    return True


def _reject(handler, status):
    """Empty rejection that always closes the connection."""
    handler.send_response(status)
    handler.send_header('Content-Length', '0')
    handler.end_headers()
    handler.close_connection = True
    return True


def serve(handler, nonce, is_post):
    """Answer a routed setup request from the handler; always returns True."""
    state = handler.server.state
    home = handler.server.credentials.home
    if is_post:
        try:
            length = int(handler.headers.get('Content-Length', '-1'))
        except ValueError:
            length = -1
        if length < 0 or length > FORM_LIMIT:
            return _reject(handler, 413)
        form = handler.rfile.read(length)
        # The bound socket, not server_port: socket-activated production boots
        # skip server_bind, which is the only place stdlib sets server_port.
        if not same_origin(handler.headers.get('Origin'),
                                handler.server.socket.getsockname()[1]):
            return _reject(handler, 403)
    else:
        form = None
    # The native popup asks for JSON; browsers keep the page unchanged.
    if is_post and 'application/json' in (handler.headers.get('Accept') or ''):
        status, payload = handle_setup_json(state, home, nonce, form, _lock=handler.server.lock)
        body = json.dumps(payload).encode()
        content_type = 'application/json; charset=utf-8'
    else:
        status, body = handle_setup(state, home, nonce, is_post, form)
        content_type = 'text/html; charset=utf-8'
    handler.send_response(status)
    handler.send_header('Content-Type', content_type)
    handler.send_header('Content-Length', str(len(body)))
    handler.send_header('Connection', 'close')
    handler.end_headers()
    handler.wfile.write(body)
    handler.close_connection = True
    return True
