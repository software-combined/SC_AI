"""Per-provider, per-key external-model availability (Plan 145).

The shared registry stays authoritative for approved rows; this module
tracks which of those rows each installed provider key may currently use.
A snapshot is one validated model-list id set plus the provider, key and
region it was fetched with:

- fetched with the provider's ordinary inference key, never a management key;
- one snapshot per (provider, key fingerprint, region value);
- retained across temporary failures for the same provider and key;
- cleared on authentication rejection, never reused across credentials;
- request routing is fail-open before a provider's first snapshot lands
  (a fresh key may route briefly); the picker merge path hides rows of a
  keyed provider until that provider's snapshot lands.

An approved OpenRouter family also needs a concrete target in the same
key's list. Exact routes remain available independently of picker choices.
Custom chat metadata stays separate from the shared registry.
"""
import json
import logging
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import (availability_scope, capabilities, catalogue, key_store, model_families,
               provider_defs, registry, routed_models, snapshot_store)
from .picker import offers
from .model_metadata import FAMILIES
from .availability_scope import (current_bedrock_region as current_bedrock_region, current_key as current_key,
                                 current_region as current_region, key_fingerprint)

LOG = logging.getLogger('codex_router')
REFRESH_INTERVAL_S = 300

_LOCK = threading.Lock()
catalogue_lock = threading.RLock()
_RETRY_HOME = None
_LATEST = {}
_SNAPSHOTS = {}
# Providers that have held a snapshot in this process. Once one has, a
# cleared snapshot means "show nothing of that provider", not "no gate".
_HAD_SNAPSHOT = set()


def validate(payload):
    """Upstream-id set from one model-list document; ValueError when malformed."""
    if not isinstance(payload, dict):
        raise ValueError('availability payload must be an object')
    rows = payload.get('data')
    if not isinstance(rows, list):
        raise ValueError('availability payload needs a data list')
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str):
            raise ValueError('availability row needs a string id')
        slug = row['id'].strip()
        if slug:
            ids.add(slug)
    return frozenset(ids)


def _slugs_for(provider_id, upstream_ids):
    """Match exact routes independently of any previous alias resolution."""
    wanted = set(upstream_ids)
    return frozenset(row.slug for row in registry.MODELS
                     if row.provider == provider_id and row.slug not in FAMILIES
                     and registry.upstream_id_for(row) in wanted)


def apply_models(models, bindings):
    """Publish one generation for the registry, picker, and both protocol adapters."""
    rows = model_families.resolve(models, bindings)
    registry.MODELS = catalogue.MODELS = rows
    registry.BY_SLUG = {row.slug: row for row in rows}
    capabilities.rebuild(rows)
    return frozenset(FAMILIES.keys() & registry.BY_SLUG.keys())


def apply_feed(models):
    """Keep key-specific bindings through the hourly release feed swap."""
    with _LOCK:
        snap = _SNAPSHOTS.get(provider_defs.OPENROUTER.id, {})
        apply_models(models, snap.get('targets', {}))


def _install(snap):
    with _LOCK:
        provider_id = snap['provider']
        if provider_id == provider_defs.OPENROUTER.id:
            aliases = apply_models(registry.MODELS, snap['targets'])
            snap['models'] = snap['models'].difference(FAMILIES) | aliases
        _SNAPSHOTS[provider_id] = dict(snap)
        _HAD_SNAPSHOT.add(provider_id)
    return dict(snap)


def fetch(provider_id, host, key, _urlopen=None):
    """(status, document, auth_rejected) for one provider's model-list call.

    The request target comes from the provider definition, so no caller
    outside it names an availability path. A provider with no list path
    is never fetched.
    """
    defn = provider_defs.get(provider_id)
    if defn is None or not defn.availability_path or not host:
        raise ValueError('provider has no availability list')
    _urlopen = _urlopen or key_store._open_without_redirects
    if not defn.required and defn.key_info_url:
        # A public models list alone cannot establish an active key.
        if not key or host != defn.host:
            return 401, None, True
        try:
            key_store.check_key(provider_id, key, _urlopen)
        except key_store.KeyRejected as exc:
            if exc.status in (401, 403):
                return exc.status, None, True
            raise
    req = urllib.request.Request(
        'https://' + host + defn.availability_path,
        headers={'Authorization': 'Bearer ' + key})
    try:
        with _urlopen(req, timeout=30) as response:
            return response.status, json.load(response), False
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return exc.code, None, True
        raise


def current(provider_id=None):
    """In-memory snapshot for one provider, or None; default external provider when omitted."""
    provider_id = provider_id or provider_defs.DEFAULT_EXTERNAL
    with _LOCK:
        snap = _SNAPSHOTS.get(provider_id)
        return dict(snap) if snap is not None else None


def permitted(slug, snapshot=None, provider_id=None):
    """True when one slug survives its provider's snapshot gate.

    With no provider argument the row is resolved from the registry, so
    existing single-provider callers keep their meaning. None snapshot
    for that provider means no gate yet.
    """
    if snapshot is not None:
        return slug in (snapshot.get('models') or frozenset())
    if provider_id is None:
        row = registry.by_slug(slug)
        provider_id = row.provider if row is not None else provider_defs.DEFAULT_EXTERNAL
    snap = current(provider_id)
    if offers.reserved(slug):
        return bool(snap and any(offers.identifier(provider_id, row.id) == slug for row in snap.get('offers', ())))
    return snap is None or slug in (snap.get('models') or frozenset())


def request_key(provider, row, credentials):
    """Refuse a private model if the provider key changed during request preparation."""
    key = credentials.key_for(provider.defn.id)
    if row is not None and offers.reserved(row.slug):
        from .errors import UnknownModel
        snap = current(provider.defn.id)
        if (not availability_scope.matches(snap, key, provider.region)
                or not permitted(row.slug, provider_id=provider.defn.id)):
            raise UnknownModel(row.slug, ())
    return key


def combined_ids():
    """Combined picker gate across external providers, or None.

    None only when no provider with registry rows has a snapshot yet.
    Once any keyed provider has spoken, every provider with rows must
    have a snapshot for its rows to show: a cleared or never-fetched
    provider contributes nothing, so its rows hide. Routing still gates
    each provider on its own snapshot alone.
    """
    with _LOCK:
        snaps = {pid: dict(s) for pid, s in _SNAPSHOTS.items()}
        had_any = bool(_HAD_SNAPSHOT)
    rowed = {row.provider for row in registry.MODELS
             if provider_defs.is_external(row.provider)}
    if not had_any and not any(pid in snaps for pid in rowed):
        return None
    ids = set()
    for pid, snap in snaps.items():
        ids.update(availability_scope.owned_ids(pid, snap))
    return frozenset(ids)


def begin_refresh(provider_id):
    """Order overlapping setup and timer passes before they look up the key."""
    ticket = object()
    with catalogue_lock:
        _LATEST[provider_id] = ticket
    return ticket


def _clear(home, provider_id):
    with _LOCK:
        _SNAPSHOTS.pop(provider_id, None)
        _HAD_SNAPSHOT.add(provider_id)
        if provider_id == provider_defs.OPENROUTER.id:
            apply_models(registry.MODELS, {})
    # Before the first routed write, keep a non-matching cache so a restart remembers the denial.
    if (Path(home) / routed_models.NAME).is_file() or not snapshot_store.write(home, provider_id, '', '', ()):
        snapshot_store.clear(home, provider_id)


def key_missing(home, provider_id, ticket, *, allowed=None):
    """Forget earlier results without gating other providers on a first install."""
    with catalogue_lock:
        if _LATEST.get(provider_id) is not ticket:
            return
        with _LOCK:
            initial = provider_id not in _HAD_SNAPSHOT
        known_home = (initial and provider_id == provider_defs.DEFAULT_EXTERNAL
                      and availability_scope.previously_filtered(home, provider_id))
        if known_home or current(provider_id) is not None or snapshot_store.path(home, provider_id).is_file():
            _clear(home, provider_id)
        elif _RETRY_HOME != home:
            return
        sync_catalogue(home, allowed=allowed)


def refresh(provider_id, host, key, home, region='global', _urlopen=None, *, ticket=None, allowed=None):
    """One availability pass for one provider; never raises.

    Return this provider's snapshot or None. Temporary failures retain
    only a matching key and region. Rejection clears just this provider.
    """
    ticket = ticket or begin_refresh(provider_id)
    with catalogue_lock:
        if _LATEST.get(provider_id) is not ticket:
            return None
    try:
        _status, doc, rejected = fetch(provider_id, host, key, _urlopen)
        ids = None if rejected else _slugs_for(provider_id, validate(doc))
        rows = [] if rejected else doc['data']
        targets = model_families.targets(rows) if provider_id == provider_defs.OPENROUTER.id else {}
        choices = offers.parse(rows)
    except Exception as exc:  # noqa: BLE001 - any fetch failure keeps current
        LOG.info(json.dumps({'event': 'models_availability_failed',
                             'provider': provider_id,
                             'reason': exc.__class__.__name__}))
        ids, rejected, choices, targets = None, False, (), {}
    with catalogue_lock:
        if _LATEST.get(provider_id) is not ticket:
            return None
        _publish(home, provider_id, key_fingerprint(key), region, ids, rejected, choices, targets)
        sync_catalogue(home, allowed=allowed)
        return current(provider_id)


def _publish(home, provider_id, fingerprint, region, ids, rejected, choices, targets):
    """Keep the live result and its cache in the same order as the picker writes."""
    if rejected:
        _clear(home, provider_id)
        LOG.info(json.dumps({'event': 'models_availability_cleared',
                             'provider': provider_id, 'reason': 'auth_rejected'}))
        return
    if ids is None:
        snap = current(provider_id)
        if snap and (snap['key'] != fingerprint or snap['region'] != region):
            _clear(home, provider_id)
        return
    snap = _install({'provider': provider_id, 'key': fingerprint, 'region': region,
                     'models': ids, 'offers': choices, 'targets': targets, 'fetched_at': time.time()})
    if not snapshot_store.write(home, provider_id, fingerprint, region, snap['models'], targets, choices):
        snapshot_store.clear(home, provider_id)


def sync_catalogue(home, openai_mode=None, *, allowed=None):
    """Serialize the read and both file writes, without blocking request readers."""
    global _RETRY_HOME
    with catalogue_lock:
        try:
            synced = routed_models.refresh_files(home, combined_ids(), openai_mode,
                                                  allowed=allowed, lookup=current)
        except Exception:  # noqa: BLE001 - catalogue trouble must not stop the worker
            LOG.info(json.dumps({'event': 'models_catalogue_sync_failed'}))
            synced = False
        # After the last key disappears, no further provider response can repair a failed write.
        _RETRY_HOME = None if synced else home
        return synced


def restore(home, provider_id, key, region='global'):
    """Serve the persisted snapshot only for this provider, key and region.

    Returns the snapshot, or None when absent, malformed, or fetched for
    another credential or region. Called at startup so a restart keeps
    the last good visibility until the first live refresh lands.
    """
    doc = snapshot_store.read(home, provider_id)
    if not availability_scope.matches(doc, key, region):
        if availability_scope.previously_filtered(home, provider_id):
            with _LOCK:
                _HAD_SNAPSHOT.add(provider_id)
        return None
    targets = {k: v for k, v in doc['targets'].items() if k in doc['models']}
    return _install(dict(doc, provider=provider_id, targets=targets,
                         models=availability_scope.owned_ids(provider_id, doc)))


def effective_snapshot(home, provider_id):
    """Only consult a cache offline, never after losing a live result."""
    with _LOCK:
        if provider_id in _HAD_SNAPSHOT or provider_id in _SNAPSHOTS:
            return _SNAPSHOTS.get(provider_id)
    return snapshot_store.read(home, provider_id)


def effective_ids(home, key=None, region='global', provider_id=None):
    """Resolve picker access from live results first, then saved key and region data."""
    if provider_id is None:
        return availability_scope.combined(home, key, region, _effective)[0]
    return _effective(home, key, region, provider_id)[0]


def picker_scope(home):
    return availability_scope.combined(home, current_key(home), current_region(home), _effective)


def _effective(home, key, region, provider_id, rows=None):
    with _LOCK:
        snap = _SNAPSHOTS.get(provider_id)
        had = provider_id in _HAD_SNAPSHOT
    if availability_scope.matches(snap, key, region):
        return availability_scope.owned_ids(provider_id, snap), registry.MODELS
    if had or snap is not None:
        return frozenset(), None
    return availability_scope.saved_scope(home, key, region, provider_id, rows)


def start(provider_id, host_fn, key_fn, home, region_fn=None, _urlopen=None, *, allowed=None):
    """Refresh every five minutes. Check locally for the first optional key sooner."""
    try:
        key = key_fn()
    except (LookupError, PermissionError, ValueError, OSError):
        key = None
    # Startup already restored the cache before the first live refresh.
    if not key:
        key_missing(home, provider_id, begin_refresh(provider_id), allowed=allowed)

    def loop():
        definition = provider_defs.get(provider_id)
        optional = definition is not None and not definition.required
        waiting = optional and not key
        while True:
            # Watch for a first local key without making any network requests.
            time.sleep(5 if waiting else REFRESH_INTERVAL_S)
            ticket = begin_refresh(provider_id)
            try:
                live_key = key_fn()
            except (LookupError, PermissionError, ValueError, OSError):
                live_key = None
            waiting = optional and not live_key
            if not live_key:
                key_missing(home, provider_id, ticket, allowed=allowed)
                continue
            live_host, live_region = host_fn(), (
                region_fn() if region_fn is not None else 'global')
            if not live_host:
                continue
            refresh(provider_id, live_host, live_key, home, live_region, _urlopen,
                    ticket=ticket, allowed=allowed)

    thread = threading.Thread(target=loop, daemon=True,
                              name='model-availability-' + provider_id)
    thread.start()
    return thread
