"""Map the current key's chat models to the exact versions a person can choose."""
import hashlib
import json
from collections import Counter
from dataclasses import dataclass, replace

from .. import availability_scope, model_feed, model_policy, provider_defs, registry, snapshot_store
from ..clients import registry as clients
from ..model_metadata import FAMILIES
from ..retired_slugs import EXTERNAL as RETIRED
from . import offers, preferences


def snapshots(home, lookup=None, credentials=None):
    """Use live results when serving. Install and repair use the matching local caches."""
    for provider in provider_defs.external_defs():
        pid = provider.id
        snap = lookup(pid) if lookup else snapshot_store.read(home, pid)
        if snap is None:
            continue
        try:
            key = credentials.key_for(pid) if credentials else availability_scope.current_key(home, pid)
        except (LookupError, PermissionError, ValueError, OSError):
            continue
        region = (availability_scope.current_bedrock_region(home) if provider.regional
                  else availability_scope.current_region(home))
        if availability_scope.matches(snap, key, region):
            yield pid, snap


def candidates(client, sources, allowed, models, selected=None):
    """Prefer exact registry rows. An alias must never replace a user's pinned version."""
    protocol = clients.get(client).protocol
    pinned = {}
    for row in models:
        if row.slug in FAMILIES:
            continue
        upstream = registry.upstream_id_for(row)
        key = row.provider, upstream
        if key not in pinned or row.slug == upstream:
            pinned[key] = row
    rows = {}
    for pid, source in sources:
        for fact in source.get('offers', ()):
            if protocol not in fact.protocols:
                continue
            choice = offers.identifier(pid, fact.id)
            if selected is not None and choice not in selected:
                continue
            row = pinned.get((pid, fact.id))
            if row is None:
                row = fact.preview(pid)
            elif (row.media_kind or row.slug in RETIRED or row.slug not in source['models']
                  or (not row.listed and row.tier != 'preview')):
                continue
            if registry.row_serves(row, protocol) and (allowed is None or row.slug in allowed):
                rows[choice] = row
    # Two different versions on one provider can have the same marketing name.
    names = Counter(row.display_name.casefold() for row in rows.values())
    for key, row in rows.items():
        if names[row.display_name.casefold()] > 1:
            suffix = ' · ' + provider_defs.label_for(row.provider)
            name = row.display_name.removesuffix(suffix)
            rows[key] = replace(row, display_name=f'{name} [{registry.upstream_id_for(row)}]{suffix}')
    return rows


def _defaults(client, sources, allowed, models):
    """Start Custom with the concrete versions the Crafted list would show today."""
    visible = clients.get(client).discovery_visible
    listed = [row for row in models if visible(row) and row.provider in sources
              and row.slug in sources[row.provider]['models'] and (allowed is None or row.slug in allowed)]
    return frozenset(offers.identifier(row.provider, registry.upstream_id_for(row))
                     for row in clients.prefer_families(listed))


@dataclass(frozen=True)
class View:
    preference: preferences.Preference
    rows: dict
    defaults: frozenset
    scope: tuple

    def selected(self):
        if self.preference.selected is not None:
            return self.preference.selected
        return self.defaults.intersection(self.rows)

    def revision(self):
        """A credential change must invalidate an editor even if the model IDs match."""
        details = sorted((key, row.display_name, row.tier) for key, row in self.rows.items())
        data = json.dumps([self.preference.revision, self.scope, details, sorted(self.selected())])
        return hashlib.sha256(data.encode()).hexdigest()

    def document(self):
        selected = self.selected()
        ordered = sorted(self.rows.items(), key=lambda pair: pair[1].display_name.casefold())
        return dict(revision=self.revision(), custom=self.preference.custom,
                    damaged=self.preference.damaged, unavailable=len(selected - self.rows.keys()),
                    models=[dict(id=key, name=row.display_name, upstream=registry.upstream_id_for(row),
                                 preview=row.tier == 'preview', checked=key in selected)
                            for key, row in ordered])


def view(home, client, allowed, lookup=None, credentials=None):
    pref = preferences.read(home, client)
    pref.require_source()
    policy = model_policy.restrict_picker(home, allowed)
    current = dict(snapshots(home, lookup, credentials))
    scope = tuple((pid, snap['key'], snap['region']) for pid, snap in current.items())
    models = registry.MODELS if lookup else availability_scope.saved_families(
        model_feed.installed(home), current.get(provider_defs.OPENROUTER.id))
    return View(pref, candidates(client, current.items(), policy, models),
                _defaults(client, current, policy, models), scope)


def projection(home, client, allowed, lookup=None, credentials=None, *, models=None):
    """Skip provider lookups and keep the existing picker path in Crafted mode."""
    pref = preferences.read(home, client)
    if not pref.custom:
        return None
    if not pref.selected:
        return ()
    policy = model_policy.restrict_picker(home, allowed)
    if models is None:
        models = registry.MODELS if lookup else model_feed.installed(home)
    rows = candidates(client, snapshots(home, lookup, credentials), policy, models, pref.selected)
    return tuple(rows.values())
