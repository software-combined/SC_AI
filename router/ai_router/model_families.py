"""Resolve approved family choices from the same key's alias and model list."""
import re
from dataclasses import replace

from . import capabilities, catalogue, provider_defs, registry
from .model_metadata import FAMILIES, refresh_display_name


def targets(rows):
    """Keep only bounded, public model facts in the key's availability snapshot."""
    live = {}
    for row in rows:
        slug = row['id']
        live[slug] = row if slug not in live else None
    result = {}
    for alias in FAMILIES:
        target = (live.get(alias) or {}).get('alias_target')
        if not isinstance(target, dict) or not isinstance(target.get('slug'), str):
            continue
        slug = target['slug']
        concrete = live.get(slug)
        if not concrete or concrete.get('alias_target'):
            continue
        name = concrete.get('name') or target.get('name')
        if target.get('name', name) != name:
            continue
        top = concrete.get('top_provider') or {}
        arch = concrete.get('architecture') or {}
        reasoning = concrete.get('reasoning') or {}
        if not all(isinstance(part, dict) for part in (top, arch, reasoning)):
            continue
        params = concrete.get('supported_parameters')
        if not isinstance(params, list) or 'tools' not in params:
            continue
        facts = dict(slug=slug, name=name, context=concrete.get('context_length'),
                     output=top.get('max_completion_tokens'), inputs=arch.get('input_modalities'),
                     efforts=reasoning.get('supported_efforts'))
        if valid(alias, facts):
            result[alias] = facts
    return result


def valid(alias, facts):
    """Check live and persisted targets alike. Never accept another family or variant."""
    if alias not in FAMILIES or not isinstance(facts, dict):
        return False
    slug, name = facts.get('slug'), facts.get('name')
    if (not isinstance(slug, str) or not re.fullmatch(r'[\w-]{1,40}/[\w.-]{1,100}', slug, re.ASCII)
            or slug in catalogue.RETIRED_SLUGS
            or not isinstance(name, str) or not name.strip() or len(name) > 120
            or not name.isprintable() or 'latest' in name.casefold() or '·' in name
            or not all(part.strip() for part in name.split(':'))):
        return False
    family = alias[1:].removesuffix('-latest')
    # Match the full product name after removing version and snapshot
    # tokens. A Sonnet alias cannot become Opus, nor GLM become GLM Flash.
    vendor, model = slug.split('/')
    product = vendor + '/' + re.sub(r'-(?:v|k)?\d+(?:\.\d+)*(?=-|$)', '', model)
    if family != product and not (family == 'google/gemini-flash' and product == 'google/gemini-helium'):
        return False
    if re.findall(r'\d+', model) != re.findall(r'\d+', name.split(':')[-1]):
        return False
    for key in ('context', 'output'):
        value = facts.get(key)
        if type(value) is not int or not 0 < value <= 100_000_000:
            return False
    return all(isinstance(facts.get(key), list) and len(facts[key]) <= 32
               and all(isinstance(v, str) and len(v) <= 32 for v in facts[key])
               for key in ('inputs', 'efforts')) and 'text' in facts['inputs']


def _resolved(row, alias, facts):
    if (row.provider != provider_defs.OPENROUTER.id or not row.listed or row.tier != 'verified'
            or registry.upstream_id_for(row) != row.slug):
        return None
    levels = tuple(level for level in row.reasoning if level in facts['efforts'])
    if row.default_reasoning not in levels:
        return None
    label = refresh_display_name({'slug': alias, 'vendor': row.vendor, 'provider': row.provider},
                                 {'alias_target': facts})
    same = facts['slug'] == row.slug
    return replace(row, slug=alias, upstream_id=facts['slug'], display_name=label,
                   reasoning=levels, modalities=tuple(m for m in row.modalities if m in facts['inputs']),
                   context_window=min(row.context_window, facts['context']),
                   max_output_tokens=min(row.max_output_tokens, facts['output']),
                   apply_patch=row.apply_patch if same else 'none',
                   reasoning_summary=row.reasoning_summary if same else 'none',
                   experimental_tools=row.experimental_tools if same else (),
                   observed_item_types=row.observed_item_types if same else ())


def apply(models, bindings):
    """Publish one generation for the registry, picker, and both protocol adapters."""
    base = {m.slug: m for m in models if m.slug not in FAMILIES}
    aliases = {}
    for alias, pin in FAMILIES.items():
        if pin not in base or alias not in bindings:
            continue
        facts = bindings[alias]
        if not valid(alias, facts):
            continue
        existing = base.get(facts['slug'])
        if existing is not None and existing.slug != pin:
            # A separately registered target owns its own verification and visibility.
            continue
        row = _resolved(base[pin], alias, facts)
        if row is not None:
            aliases[alias] = row
    rows = (*base.values(), *aliases.values())
    registry.MODELS = catalogue.MODELS = rows
    registry.BY_SLUG = {**base, **aliases}
    capabilities.rebuild(rows)
    return frozenset(aliases)
