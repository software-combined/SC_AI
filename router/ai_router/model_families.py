"""Resolve published aliases and local families from one key's model list."""
import re
from dataclasses import replace

from . import capabilities, catalogue, provider_defs, registry
from .model_metadata import FAMILIES, LOCAL_FAMILIES, PUBLISHED_FAMILIES, refresh_display_name


def _version(alias, slug):
    """Compare numeric components first, then a snapshot within that version."""
    match = re.fullmatch(LOCAL_FAMILIES[alias][1], slug)
    if not match:
        return None
    version, *snapshot = match.groups('0')
    return tuple(map(int, version.split('.'))), int(snapshot[0]) if snapshot else 0


def _facts(concrete, name, profile=None):
    if not concrete or concrete.get('alias_target') is not None:
        return None
    top = concrete.get('top_provider')
    arch = concrete.get('architecture')
    reasoning = concrete.get('reasoning', {})
    if not all(isinstance(part, dict) for part in (top, arch, reasoning)):
        return None
    params = concrete.get('supported_parameters')
    if not isinstance(params, list) or 'tools' not in params:
        return None
    slug = concrete['id']
    efforts = reasoning.get('supported_efforts')
    if profile is not None:
        if arch.get('output_modalities') != ['text']:
            return None
        if profile.default_reasoning == 'none' and reasoning.get('mandatory') is True:
            return None
        if 'supported_efforts' not in reasoning:
            # Ergo and MiMo omit the levels. Only the verified pin can reuse
            # measured settings. A successor can opt out if explicitly optional.
            if slug == profile.slug:
                efforts = list(profile.reasoning)
            elif reasoning.get('mandatory') is False:
                efforts = ['none']
        # Some titles omit the numeric suffix. The whole label must still
        # match the product and version in the concrete ID.
        if isinstance(name, str) and not re.search(r'\d', name):
            suffix = re.search(r'-([0-9]+(?:\.[0-9]+)*)$', slug)
            if suffix:
                name = f'{name} {suffix[1]}'
    return dict(slug=slug, name=name, context=concrete.get('context_length'),
                output=top.get('max_completion_tokens'), inputs=arch.get('input_modalities'), efforts=efforts)


def _compatible(profile, facts):
    """Local upgrades must still accept the release's inputs and settings."""
    if profile.default_reasoning not in facts['efforts']:
        return False
    if facts['slug'] == profile.slug:
        return True
    limit = profile.auto_compact_token_limit
    return (set(profile.modalities).issubset(facts['inputs'])
            and (limit is None or limit < facts['context']))


def _local_target(alias, live, models):
    pin = FAMILIES[alias]
    profile = models.get(pin)
    if profile is None:
        return None
    candidates = {}
    for slug, row in live.items():
        if not row or (slug in models and slug != pin):
            continue
        version = _version(alias, slug)
        if version is None:
            continue
        facts = _facts(row, row.get('name'), profile)
        if not valid(alias, facts) or not _compatible(profile, facts):
            continue
        # Distinct IDs with the same rank are ambiguous. Never use list order.
        candidates[version] = facts if version not in candidates else None
    return next((candidates[v] for v in sorted(candidates, reverse=True) if candidates[v]), None)


def targets(rows):
    """Keep only bounded, public model facts in the key's availability snapshot."""
    live = {}
    for row in rows:
        slug = row['id']
        live[slug] = row if slug not in live else None
    result = {}
    for alias in PUBLISHED_FAMILIES:
        target = (live.get(alias) or {}).get('alias_target')
        if not isinstance(target, dict) or not isinstance(target.get('slug'), str):
            continue
        slug = target['slug']
        concrete = live.get(slug)
        if not concrete:
            continue
        name = concrete.get('name') or target.get('name')
        if target.get('name', name) != name:
            continue
        facts = _facts(concrete, name)
        if valid(alias, facts):
            result[alias] = facts
    models = registry.BY_SLUG
    for alias in LOCAL_FAMILIES:
        facts = _local_target(alias, live, models)
        if facts:
            result[alias] = facts
    return result


def _matches_product(alias, slug, name):
    vendor, model = slug.split('/')
    if re.findall(r'\d+', model) != re.findall(r'\d+', name.split(':')[-1]):
        return False
    if alias in LOCAL_FAMILIES:
        version = _version(alias, slug)
        if version is None or version < _version(alias, FAMILIES[alias]) or name.count(':') > 1:
            return False
        # Match the label as well as the ID. A Pro row must never say Flash.
        product = model.replace('-', '')
        short = re.sub(r'[ ()-]', '', name.split(':')[-1].lower())
        return short == product or short == vendor + product
    family = alias[1:].removesuffix('-latest')
    product = vendor + '/' + re.sub(r'-(?:v|k)?\d+(?:\.\d+)*(?=-|$)', '', model)
    return family == product or (family == 'google/gemini-flash' and product == 'google/gemini-helium')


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
    if not _matches_product(alias, slug, name):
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
    if alias in LOCAL_FAMILIES and not _compatible(row, facts):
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
