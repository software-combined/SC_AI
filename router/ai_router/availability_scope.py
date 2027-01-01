"""Read the installed provider scope for picker files and switch checks.

The installer has only saved snapshots. A running Router can supply live
IDs for the same providers. Neither path can borrow another key or region.
"""
import hashlib
from pathlib import Path

from . import (credentials, model_families, model_feed, model_policy, provider_defs,
               registry, snapshot_store, state as state_mod)

ROUTED_NAME = 'routed-models.json'


def key_fingerprint(key):
    """Stable non-secret identity for one credential value."""
    return hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]


def current_key(home, provider_id=None):
    # Installed inference key for one provider, or None while keyless.
    state = state_mod.read(state_mod.path(home))
    if state is None:
        return None
    try:
        return credentials.Credentials(state, home).key_for(
            provider_id or provider_defs.DEFAULT_EXTERNAL)
    except (LookupError, PermissionError, ValueError, OSError):
        return None


def current_region(home):
    # OpenRouter region profile for one home; unknown names fail to global.
    state = state_mod.read(state_mod.path(home))
    region = state.get('openrouter_region') if state is not None else None
    return region if provider_defs.valid_region(region) else 'global'


def current_bedrock_region(home):
    # AWS region for one home; invalid or absent means the default.
    state = state_mod.read(state_mod.path(home))
    region = state.get('bedrock_region') if state is not None else None
    return region if provider_defs.valid_bedrock_region(region) else 'us-east-1'


def previously_filtered(home, provider_id):
    # Losing access clears the snapshot. A file from a previous successful
    # refresh still distinguishes this home from a first installation.
    return snapshot_store.path(home, provider_id).is_file() or (Path(home) / ROUTED_NAME).is_file()


def matches(snapshot, key, region):
    return bool(snapshot and key and snapshot['key'] == key_fingerprint(key) and snapshot['region'] == region)


def owned_ids(provider_id, snapshot, models=None):
    """A registry update can change or retire a row between provider refreshes."""
    rows = registry.MODELS if models is None else models
    return frozenset(row.slug for row in rows
                     if row.provider == provider_id and row.slug in snapshot['models'])


def saved_families(rows, snapshot):
    """Apply only validated OpenRouter targets from a matching snapshot."""
    if not snapshot or not snapshot.get('targets'):
        return rows
    bindings = {k: v for k, v in snapshot['targets'].items() if k in snapshot['models']}
    return model_families.resolve(rows, bindings)


def saved_scope(home, key, region, provider_id, rows=None):
    """Cold starts need the validated family rows as well as their IDs."""
    snapshot = snapshot_store.read(home, provider_id)
    if not matches(snapshot, key, region):
        return (frozenset() if previously_filtered(home, provider_id) else None), None
    if rows is None:
        rows = model_feed.installed(home)
    if provider_id == provider_defs.OPENROUTER.id:
        rows = saved_families(rows, snapshot)
    return owned_ids(provider_id, snapshot, rows), rows


def combined(home, key, region, lookup):
    """None means no evidence yet. An empty response means no eligible models."""
    sets, models = [], None
    for provider in provider_defs.external_defs():
        if provider.id == provider_defs.DEFAULT_EXTERNAL:
            credential, location = key, region
        else:
            if not any(row.provider == provider.id for row in registry.MODELS):
                continue
            credential = current_key(home, provider.id)
            if not credential:
                continue
            location = current_bedrock_region(home) if provider.regional else current_region(home)
        ids, rows = lookup(home, credential, location, provider.id, models)
        if rows is not None:
            models = rows
        if ids is not None:
            sets.append(ids)
    return (frozenset().union(*sets) if sets else None), models


def installed_scope(home):
    return model_policy.load(home)[2], *combined(home, current_key(home), current_region(home), saved_scope)
