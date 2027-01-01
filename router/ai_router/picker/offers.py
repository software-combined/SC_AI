"""Chat metadata from the configured providers' key-scoped model lists.

Keep the minimum local facts for Custom. A provider cannot assign a
route, change the shipped registry or claim that its model is verified.
"""
import hashlib
import re
from dataclasses import dataclass

from .. import model_metadata, provider_defs, registry
from ..retired_slugs import EXTERNAL as RETIRED

PREFIX = 'scg-custom/'
CHAT = (provider_defs.RESPONSES, provider_defs.MESSAGES)


def identifier(provider, upstream):
    """One stable choice per billing route, even when two keys list the same ID."""
    return PREFIX + provider + '/' + hashlib.sha256(upstream.encode()).hexdigest()[:32]


def reserved(slug):
    return isinstance(slug, str) and slug.startswith(PREFIX)


def valid_identifier(slug):
    """A preference contains only opaque IDs. Known providers may become unavailable."""
    return reserved(slug) and bool(re.fullmatch(r'[a-z0-9_-]+/[0-9a-f]{32}', slug[len(PREFIX):]))


def _text(value, limit):
    return isinstance(value, str) and 0 < len(value) <= limit and value.isprintable() and value == value.strip()


def _limit(value, default):
    return value if type(value) is int and 0 < value <= 10_000_000 else default


@dataclass(frozen=True)
class Offer:
    id: str
    name: str
    context_length: int
    max_completion_tokens: int
    protocols: tuple
    input_modalities: tuple

    def preview(self, provider):
        vendor, label = model_metadata.qualify_name(self.id, {'name': self.name})
        return registry.Model(
            slug=identifier(provider, self.id), upstream_id=self.id, provider=provider,
            vendor=vendor, display_name=label + ' · ' + provider_defs.label_for(provider),
            reasoning=('none',), default_reasoning='none', modalities=self.input_modalities,
            context_window=self.context_length, max_output_tokens=self.max_completion_tokens,
            protocols=self.protocols, web_search=False, tier='preview', listed=False)


def _parse(row):
    upstream = row['id']
    if (upstream in RETIRED or reserved(upstream)
            or upstream in model_metadata.FAMILIES or row.get('alias_target')):
        return None
    arch = row.get('architecture', {})
    if (not isinstance(arch, dict) or row.get('media_kind')
            or row.get('type') in ('embedding', 'embeddings', 'rerank', 'image', 'audio', 'video')):
        return None
    modality = arch.get('modality')
    if isinstance(modality, str) and '->' in modality:
        if not all('text' in section.split('+') for section in modality.split('->')):
            return None
    outputs = arch.get('output_modalities', row.get('output_modalities', ['text']))
    inputs = arch.get('input_modalities', row.get('input_modalities', ['text']))
    protocols = row.get('protocols', list(CHAT))
    if (not all(isinstance(items, list) for items in (inputs, outputs, protocols))
            or 'text' not in inputs or 'text' not in outputs):
        return None
    protocols = tuple(p for p in CHAT if p in protocols)
    if not protocols:
        return None
    top = row.get('top_provider') or {}
    maximum = top.get('max_completion_tokens') if isinstance(top, dict) else None
    name = row.get('name') or row.get('display_name')
    if not _text(name, 160) or name.startswith(':') or name.endswith(':'):
        name = 'Model: ' + upstream if upstream.startswith(':') else upstream
    return Offer(upstream, name,
                 _limit(row.get('context_length'), 32768),
                 _limit(maximum or row.get('max_completion_tokens'), 4096),
                 protocols, tuple(m for m in ('text', 'image') if m in inputs))


def parse(rows):
    """Normalise live and cached metadata identically, skipping conflicting duplicates."""
    if not isinstance(rows, list):
        return ()
    unique = {}
    for row in rows:
        if not isinstance(row, dict) or not _text(row.get('id'), 512):
            continue
        item = _parse(row)
        if unique.setdefault(row['id'], item) != item:
            unique[row['id']] = None
    return tuple(item for item in unique.values() if item is not None)
