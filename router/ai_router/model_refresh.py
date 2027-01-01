"""Hourly model-data refresh (Plan 099 residual, offline-testable).

The router starts the thread at boot (`__main__.py`) behind the feed's
models_url (Plan 099 Step 3).

Polls models_url with If-None-Match, validates through registry.load, and
swaps the live registry atomically on success; any failure keeps the current
registry and logs models_refresh_failed with the exception class name. The
bundled models.json is always first; a valid models-cache.json overlays it
at startup. No network in tests: fetch is injectable.
"""
import json
import logging
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from .atomic_write import replace_text

from . import availability, model_families, model_prompt
from .model_feed import BUNDLED, CACHE_NAME, _read as _read, cached_models, overlay, validate

LOG = logging.getLogger('codex_router')
REFRESH_INTERVAL_S = 3600
REFRESH_JITTER_S = 300


def apply_fetched(models):
    """Apply one cached or fetched roster through the bundle-first overlay.

    Both paths land here: the boot cache and the hourly payload can each be
    written by a different release than the bundle being served, so neither
    may retire a pinned row or restore a retired one on its own.
    """
    availability.apply_feed(overlay(BUNDLED, models))


def fetch(url, etag, _urlopen=urllib.request.urlopen):
    """GET with ETag revalidation. Returns (status, body, etag)."""
    req = urllib.request.Request(url, headers={'If-None-Match': etag} if etag else {})
    try:
        with _urlopen(req, timeout=30) as response:
            return response.status, response.read(), response.headers.get('ETag', etag)
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return 304, b'', etag
        raise


def poll_once(models_url, home, etag, _urlopen=urllib.request.urlopen):
    """One refresh pass. Returns (models_or_None, etag); never raises."""
    try:
        status, body, etag = fetch(models_url, etag, _urlopen)
    except Exception as exc:  # noqa: BLE001 - any fetch failure keeps current
        LOG.info(json.dumps({'event': 'models_refresh_failed', 'reason': exc.__class__.__name__}))
        return None, etag
    if status == 304:
        return None, etag
    try:
        models = validate(body.decode())
    except (SystemExit, ValueError, UnicodeDecodeError) as exc:
        LOG.info(json.dumps({'event': 'models_refresh_failed', 'reason': exc.__class__.__name__}))
        return None, etag
    try:
        replace_text(Path(home) / CACHE_NAME, body.decode())
    except OSError as exc:
        LOG.info(json.dumps({'event': 'models_refresh_failed', 'reason': exc.__class__.__name__}))
        return None, etag
    return models, etag


def apply(models):
    """Swap the live registry and rebuild import-time derived maps.

    capabilities.* and claude.models_listing snapshot MODELS at import; a swap
    without a rebuild would serve new slugs with stale gates, so the swap and
    the rebuild travel together in capabilities.rebuild (Plan 125).
    """
    model_families.apply(models, {})


def check_pending(home):
    """Keep the new-model snapshot current; never disturb the refresh.

    Plan 135: the offer itself belongs to the updater's notify path, which
    queries the running router over loopback. This call keeps the seen-set
    honest, so a model that arrives through the refresh reads there as a
    difference instead of being seeded away silently by the first query.
    Any failure is ignored: the refresh outcome must not change.
    """
    try:
        model_prompt.pending(home)
    except Exception:
        pass


def start(models_url, home, _urlopen=urllib.request.urlopen):
    """Overlay cache at boot, then refresh hourly in a daemon thread."""
    if not models_url:
        return None
    cached = cached_models(home)
    if cached is not None:
        apply_fetched(cached)
        check_pending(home)
    etag_path = Path(home) / 'models-etag'
    try:
        etag = etag_path.read_text().strip() or None
    except OSError:
        etag = None

    def loop():
        nonlocal etag
        import random
        while True:
            time.sleep(REFRESH_INTERVAL_S + random.uniform(0, REFRESH_JITTER_S))
            if (Path(home) / 'download-auth.json').exists():
                # Download credentials belong to the independent updater.
                # A signed-feed checksum protects its cache; failure retains it.
                models = cached_models(home)
                if models is not None:
                    apply_fetched(models)
                    check_pending(home)
                continue
            models, etag = poll_once(models_url, home, etag, _urlopen)
            if models is not None:
                apply_fetched(models)
                check_pending(home)
            if etag:
                try:
                    replace_text(etag_path, etag + '\n')
                except OSError:
                    pass

    thread = threading.Thread(target=loop, daemon=True, name='model-refresh')
    thread.start()
    return thread
