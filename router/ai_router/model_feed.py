"""Read and combine the validated release feed without changing runtime state."""
from dataclasses import replace
from pathlib import Path

from . import registry
from .model_metadata import FAMILIES
from .retired_slugs import EXTERNAL as RETIRED_SLUGS

CACHE_NAME = 'models-cache.json'


def validate(text):
    """registry.load with the refresh-specific guards: capped list, slugs shaped."""
    models = registry.load(text)
    if len(models) > 200:
        raise SystemExit('model refresh: more than 200 models')
    for model in models:
        for identifier in (model.slug, registry.upstream_id_for(model)):
            for part in identifier.split('/'):
                if not part or not all(c.isalnum() or c in '._-:~' for c in part):
                    raise SystemExit('model refresh: bad slug %r' % identifier)
    return models


def _read(path):
    try:
        return Path(path).read_text(encoding='utf-8')
    except (OSError, UnicodeError):
        return None


def cached_models(home):
    """Validated cache rows, or None when absent or invalid."""
    text = _read(Path(home) / CACHE_NAME)
    if not text:
        return None
    try:
        return validate(text)
    except (SystemExit, TypeError, AttributeError, RecursionError, ValueError):
        return None


# The import-time roster. apply() swaps registry.MODELS, so an overlay must
# be measured against the bundle rather than against whatever a previous
# apply left there, or one stale roster could hide the rows this release
# pinned from every later one.
BUNDLED = registry.MODELS


def _pin_release(row, bundled_by_slug):
    """Keep what this release pinned when a feed row names the same slug.

    The feed may add a row the bundle has never seen. It must not shrink or
    widen the effort list this release pinned, or a restart loads the older
    gate and refuses an effort the picker just offered. The release also owns
    its schema profile, compaction limit and measured wire shapes; an older cache must not
    remove them or broaden the measurement to another model.
    """
    pinned = bundled_by_slug.get(row.slug)
    if pinned is None:
        return row
    if row.slug in RETIRED_SLUGS:
        # Saved-session compatibility targets must not revert to an old cache.
        return pinned
    same_target = ((row.provider, registry.upstream_id_for(row)) ==
                   (pinned.provider, registry.upstream_id_for(pinned)))
    return replace(row, reasoning=pinned.reasoning,
                   default_reasoning=pinned.default_reasoning,
                   schema_mode=pinned.schema_mode if same_target else row.schema_mode,
                   auto_compact_token_limit=pinned.auto_compact_token_limit,
                   observed_item_types=pinned.observed_item_types if same_target else ())


def overlay(bundled, cached):
    """Bundled rows first: the cache updates and extends, never rewrites.

    A cache written by an older release still names the id that release
    pinned and knows nothing about a row pinned since, so applying it whole
    resurrects a retired slug and hides the current one: the picker then
    offers a row the router refuses. The bundle stays authoritative for its
    own rows, the cache carries live data forward and may add rows the
    bundle has never seen, and a slug the bundle retired stays retired.
    A feed row for a bundled slug keeps that release's reasoning list and
    compaction limit. Its schema profile and measured wire shapes stay pinned
    for the same upstream target.
    """
    retired = RETIRED_SLUGS.union(FAMILIES)
    bundled_by_slug = {row.slug: row for row in bundled}
    merged = [_pin_release(row, bundled_by_slug) for row in cached
              if row.slug in bundled_by_slug or row.slug not in retired]
    known = {row.slug for row in merged}
    merged.extend(row for row in bundled if row.slug not in known)
    return tuple(merged)


def installed(home):
    """Return the release rows a fresh service would load, without publishing them."""
    cached = cached_models(home)
    return overlay(BUNDLED, cached) if cached is not None else BUNDLED
