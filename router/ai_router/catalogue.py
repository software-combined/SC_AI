"""Generate merged client catalogues from registry and subscription rows."""
import json
import sys
from pathlib import Path
from . import context_recovery, provider_defs, state as state_mod
from .atomic_write import ConcurrentChange, replace_json
from .availability_scope import installed_scope
from .capabilities import describe
from .picker import offers, selection
from .clients.codex import ROW_TEMPLATE, capability_fields as codex_projection, external_priorities, picker_rows
from .clients import client_ids, models_for
from .model_instructions import (SUBAGENT_MODEL_PLACEHOLDER,
                                 SUBSCRIBER_INSTRUCTIONS, instructions_for,
                                 is_routed_text)
from .clients.registry import available_for_picker, prefer_families
from .model_metadata import FAMILIES
from .registry import MODELS
from .retired_slugs import EXTERNAL as RETIRED_SLUGS
from .retired_slugs import SUBSCRIPTION as RETIRED_SUBSCRIPTION_SLUGS
from .subscription_roster import SUBSCRIPTION_SLUGS, replace_successors
from .subscription_catalogue import managed_entry

EMPTY_SLUG = 'scg-no-models-available'

# Native reasoning levels per subscription slug; Max is the top served effort.
_M = ('low', 'medium', 'high', 'xhigh', 'max')
_X = ('low', 'medium', 'high', 'xhigh')
SUBSCRIPTION_REASONING = {
    'gpt-6-astra': ('medium', _M), 'gpt-6-sol': ('medium', _M),
    'gpt-5.6-terra': ('medium', _M), 'gpt-6-luna': ('medium', _M),
    'gpt-5.5': ('medium', _X), 'gpt-5.4-mini': ('medium', _X),
    'gpt-5.3-codex-spark': ('high', _X), 'codex-auto-review': ('medium', _M),
}

# Picker labels for the subscription side, matching the live Codex picker.
SUBSCRIPTION_DISPLAY_NAMES = {
    'gpt-6-astra': 'GPT-6-Astra',
    'gpt-6-sol': 'GPT-6-Sol',
    'gpt-5.6-terra': 'GPT-5.6-Terra',
    'gpt-6-luna': 'GPT-6-Luna',
    'gpt-5.5': 'GPT-5.5',
    'gpt-5.4-mini': 'GPT-5.4-Mini',
    'gpt-5.3-codex-spark': 'GPT-5.3-Codex-Spark',
    'codex-auto-review': 'Codex Auto Review',
}


# Plan 123: the roster leaf owns the slug set, these tables the presentation.
if (set(SUBSCRIPTION_REASONING) != set(SUBSCRIPTION_SLUGS)
        or set(SUBSCRIPTION_DISPLAY_NAMES) != set(SUBSCRIPTION_SLUGS)):
    raise ValueError('subscription roster and catalogue tables disagree')


def subscription_stub(slug, instructions=None):
    """Full-schema placeholder row for a subscription-side picker slug.

    Routing ignores these fields (the subscription provider owns the slug),
    but the Codex parser requires the complete schema.
    """
    default, efforts = SUBSCRIPTION_REASONING.get(slug, ('medium', ('medium',)))
    if instructions is None:
        instructions = instructions_for(_visible_rows('codex', None)[0],
                                        base=SUBSCRIBER_INSTRUCTIONS)
    return {**ROW_TEMPLATE,
            'slug': slug,
            'display_name': SUBSCRIPTION_DISPLAY_NAMES.get(slug, slug),
            'description': 'ChatGPT subscription billing.',
            'default_reasoning_level': default,
            'supported_reasoning_levels': [{'effort': level, 'description': describe(level)}
                                           for level in efforts],
            'supports_reasoning_summary_parameter': False,
            'context_window': 272000,
            'max_context_window': 272000,
            'input_modalities': ['text', 'image'],
            'priority': 1,
            'model_messages': {'instructions_template': instructions}}


def catalog_name(model):
    # display_name is stored qualified (<Vendor>: <Model> <Version?>).
    return model.display_name.removesuffix(' · ' + label_of(model))


def label_of(row):
    """Provider label for a registry row or a raw models.json row."""
    provider_id = row.get('provider') if isinstance(row, dict) else getattr(row, 'provider', None)
    return provider_defs.label_for(provider_id or provider_defs.DEFAULT_EXTERNAL)


def external_entry(model, instructions=None):
    projected = codex_projection(model)
    label = label_of(model)
    if instructions is None:
        instructions = instructions_for(_visible_rows('codex', None)[0])
    return {**ROW_TEMPLATE,
            'slug': model.slug,
            'display_name': (model.display_name + ' · Preview'
                             if model.tier == 'preview' else model.display_name),
            'description': (('Preview, not yet verified with Codex. '
                             if model.tier == 'preview' else '')
                            + f'{label} billing. Switch to this model mid-thread; '
                            + f'history carries over. {label}: ' + catalog_name(model)),
            'default_reasoning_level': model.default_reasoning,
            'supported_reasoning_levels': projected.pop('supported_reasoning_levels'),
            'priority': model.priority,
            'context_window': None if model.media_kind else model.context_window,
            'max_context_window': None if model.media_kind else model.context_window,
            'auto_compact_token_limit': model.auto_compact_token_limit,
            'model_messages': {'instructions_template': instructions},
            **projected,
            'default_reasoning_summary': model.reasoning_summary,
            'supports_reasoning_summary_parameter': model.reasoning_summary == 'auto',
            'apply_patch_tool_type': 'freeform' if model.apply_patch == 'freeform' else None,
            'experimental_supported_tools': list(model.experimental_tools),
            'web_search_tool_type': 'text_and_image' if model.web_search else 'text'}


def _visible_rows(client, allowed, include_twins=False, available=None, custom=None, source=None):
    """(visible, hidden) external registry rows for one client and allowlist.

    `allowed` is the optional portco allowlist (Plan 068); `available` is
    the optional combined key-filtered slug set across providers.
    None keeps required providers visible. Optional providers need a match.
    The registry is never pruned: hidden rows return with the next merge.
    """
    rows = MODELS if source is None else source
    allowset = None if allowed is None else frozenset(allowed)
    avail = None if available is None else frozenset(available)
    visible = custom
    if visible is None:
        crafted = [m for m in models_for(rows, client, include_twins=include_twins)
                   if provider_defs.is_external(m.provider)
                   and (allowset is None or m.slug in allowset)
                   and available_for_picker(m, avail)]
        visible = prefer_families(crafted)
    shown = {m.slug for m in visible}
    hidden = [m for m in rows
              if provider_defs.is_external(m.provider) and m.slug not in shown]
    return visible, hidden


def drop_ultra(row):
    """Strip Ultra from one served row in place, stale rows included."""
    levels = row.get('supported_reasoning_levels') or []
    kept = [entry for entry in levels if entry.get('effort') != 'ultra']
    if len(kept) == len(levels):
        return
    row['supported_reasoning_levels'] = kept
    if row.get('default_reasoning_level') == 'ultra':
        pinned = SUBSCRIPTION_REASONING.get(row.get('slug'))
        row['default_reasoning_level'] = (pinned[0] if pinned
                                          else (kept[0]['effort'] if kept else 'medium'))


def merge(catalog, roster=(), client='codex', allowed=None, include_twins=False,
          available=None, subscription_rows=(), custom=None, source=None):
    """Combine subscriptions with the scoped Crafted or Custom list.
    Live subscription rows keep advertised IDs. Static stubs follow local retirement.
    """
    native = {row['slug']: row for row in subscription_rows}
    roster = roster if native else replace_successors(roster)
    visible, hidden_rows = _visible_rows(client, allowed, include_twins,
                                         available=available, custom=custom, source=source)
    instructions = instructions_for(visible, client)
    sub_instructions = instructions_for(visible, client,
                                        base=SUBSCRIBER_INSTRUCTIONS)
    shown = {m.slug for m in visible}
    hidden = {m.slug for m in hidden_rows}
    active = {m.slug for m in MODELS}
    models = [m for m in catalog.get('models', [])
              if m['slug'] not in FAMILIES
              and (m['slug'] not in RETIRED_SLUGS or m['slug'] in active)
              and not offers.reserved(m['slug'])
              and m['slug'] not in hidden and m['slug'] != EMPTY_SLUG
              and (m['slug'] in native or m['slug'] in roster or m['slug'] in SUBSCRIPTION_SLUGS
                   or not is_routed_text((m.get('model_messages') or {}).get('instructions_template')))]
    entries = {}
    for model in models:
        stub = subscription_stub(model['slug'], instructions)
        entries[model['slug']] = (managed_entry(native[model['slug']], model, stub)
                                  if model['slug'] in native else {**stub, **model})
    for slug, row in entries.items():
        if slug in SUBSCRIPTION_SLUGS or slug in native:
            # A row an older merge wrote with the routed text is upgraded to
            # the subscription wording; a hand-tuned row is left alone.
            template = (row.get('model_messages') or {}).get('instructions_template')
            if is_routed_text(template):
                row['model_messages'] = {'instructions_template': sub_instructions}
            else:
                row['model_messages'] = context_recovery.refresh_model_messages(
                    row.get('model_messages'), instructions)
        # Frozen 0.6.10.23 single-medium signature, exact match only.
        if (slug in SUBSCRIPTION_REASONING
                and row.get('default_reasoning_level') == 'medium'
                and row.get('supported_reasoning_levels') == [
                    {'effort': 'medium', 'description': 'Balanced.'}]):
            fresh = subscription_stub(slug)
            row['default_reasoning_level'] = fresh['default_reasoning_level']
            row['supported_reasoning_levels'] = fresh['supported_reasoning_levels']
    for model in visible:
        entries[model.slug] = external_entry(model, instructions)
    for slug in RETIRED_SUBSCRIPTION_SLUGS - native.keys():
        entries.pop(slug, None)
    for slug in roster:
        # A roster stub repairs a fresh file only, never a hidden row.
        if not offers.reserved(slug) and slug not in entries and slug not in hidden and (
                slug in native or slug not in RETIRED_SUBSCRIPTION_SLUGS):
            stub = subscription_stub(slug, sub_instructions)
            entries[slug] = (managed_entry(native[slug], None, stub)
                             if slug in native else stub)
    for row in entries.values():  # Ultra never reaches the picker, at any age
        drop_ultra(row)
    if include_twins:
        subs = []
    else:
        subs = [s for s in dict.fromkeys(roster) if s in entries]
        subs += [m['slug'] for m in models if m['slug'] in entries
                 and m['slug'] not in shown and m['slug'] not in subs]
    catalog['models'] = picker_rows(entries, subs, visible, custom is not None)
    return catalog


def _state_doc(catalog_path):
    """State dict beside the catalogue; {} when missing or unreadable."""
    return state_mod.read(state_mod.path(Path(catalog_path).parent)) or {}


def read_roster(catalog_path):
    """Subscription roster from the state file beside the catalogue; () when absent."""
    roster = _state_doc(catalog_path).get('openai_models')
    return tuple(replace_successors(roster)) if isinstance(roster, list) else ()


def read_openai_mode(catalog_path):
    """openai_mode from the state file beside the catalogue; 'subscription' when absent."""
    mode = _state_doc(catalog_path).get('openai_mode')
    return mode if mode in ('none', 'subscription') else 'subscription'


def _empty_row():
    # Codex rejects an empty file. This schema-only row cannot be picked,
    # is absent from every plan and has no provider or billing route.
    return dict(subscription_stub(EMPTY_SLUG, instructions=''), visibility='none',
                supported_in_api=False, available_in_plans=[], display_name='No models available',
                description='No models are available on this connection.')


def for_file(merged, client='codex'):
    """Keep the non-selectable row confined to saved Codex files."""
    if client == 'codex' and not merged['models']:
        return dict(merged, models=[_empty_row()])
    return merged


def seed_installed(path):
    """Retry once from current access if the live service refreshed during installation."""
    try:
        return merge_file(path, scope=installed_scope)
    except ConcurrentChange:
        return merge_file(path, scope=installed_scope)


def merge_file(path, client='codex', allowed=None, openai_mode=None,
               available=None, *, scope=None, custom=None):
    """Merge the catalogue file for the install's openai_mode and write it atomically."""
    path = Path(path)
    before = path.read_bytes() if path.exists() else None
    source = None
    if scope:
        allowed, available, source = scope(path.parent)
        custom = selection.projection(path.parent, client, allowed, models=source)
    mode = openai_mode if openai_mode is not None else read_openai_mode(path)
    base = json.loads(before) if before is not None else {'models': []}
    roster = read_roster(path)
    merged = merge(base, roster, client, allowed,
                   include_twins=(mode == 'none'), available=available, custom=custom, source=source)
    document = for_file(merged, client)
    if scope:
        if (scope(path.parent) != (allowed, available, source)
                or selection.projection(path.parent, client, allowed, models=source) != custom):
            raise ConcurrentChange('Picker access changed during installation.')
        replace_json(path, document, expected=before)
        # A running release can publish between the comparison and the rename.
        if (scope(path.parent) != (allowed, available, source)
                or selection.projection(path.parent, client, allowed, models=source) != custom):
            raise ConcurrentChange('Picker access changed during publication.')
    else:
        replace_json(path, document)
    return document


def _same(old, new, key):
    if key == 'supported_reasoning_levels':
        return ([e['effort'] for e in old.get(key, [])]
                == [e['effort'] for e in new.get(key, [])])
    return old.get(key) == new.get(key)


def check(path, client='codex', allowed=None, include_twins=None,
          available=None, source=None, *, use_picker=True):
    path = Path(path)
    include_twins = read_openai_mode(path) == 'none' if include_twins is None else include_twins
    catalog = json.loads(Path(path).read_text())
    existing = {m['slug']: m for m in catalog.get('models', [])}
    if client == 'codex' and (not existing or EMPTY_SLUG in existing and catalog['models'] != [_empty_row()]):
        print('Invalid empty Codex catalogue')
        return False
    roster = read_roster(path)
    for slug in roster:
        if include_twins == (slug in existing):
            print(f'{slug}: roster row is {"still listed" if slug in existing else "missing"}')
            return False
    for slug, row in existing.items():
        missing = subscription_stub(slug).keys() - row.keys()
        if missing:
            print(f'{slug}: missing schema fields: {", ".join(sorted(missing))}')
            return False
        template = (row.get('model_messages') or {}).get('instructions_template') or ''
        if SUBAGENT_MODEL_PLACEHOLDER in template:
            print(f'{slug}: unrendered model roster placeholder')
            return False
    custom = selection.projection(path.parent, client, allowed, models=source) if use_picker else None
    visible, hidden = _visible_rows(client, allowed, include_twins, available, custom, source)
    managed = {slug for slug in existing if slug in FAMILIES or offers.reserved(slug)}
    shown = {model.slug for model in visible}
    if managed - shown:
        print('Catalogue contains an unavailable family or custom model')
        return False
    identical = 0
    for model in hidden:
        if model.slug in existing:
            print(f'{model.slug}: hidden from the {client} picker but present')
            return False
    instructions = instructions_for(visible, client)
    for slug in existing.keys() - shown:
        row = existing[slug]
        if is_routed_text((row.get('model_messages') or {}).get('instructions_template')):
            print(f'{slug}: unexpected routed instructions in saved row')
            return False
    priorities = external_priorities(visible, len(existing) - len(visible), custom is not None)
    for model in visible:
        old = existing.get(model.slug)
        if old is None:
            print(f'{model.slug}: missing from catalogue')
            continue
        new = external_entry(model, instructions)
        new['priority'] = priorities[model.slug]
        diff = [k for k in set(old) | set(new) if not _same(old, new, k)]
        if diff:
            print(f'{model.slug}: differs in {", ".join(sorted(diff))}')
        else:
            identical += 1
    print(f'identical: {identical} entries')
    return identical == len(visible)


def _take_set(args, flag):
    # Optional comma flag for tool/CI pins; (ids-or-None, rest).
    if args[:1] != [flag]:
        return None, args
    if len(args) < 2 or not args[1].strip():
        raise SystemExit(USAGE)
    return (frozenset(s.strip() for s in args[1].split(',') if s.strip()),
            args[2:])


USAGE = ('usage: python3.14 -m ai_router.catalogue '
         '[--client codex|claude] [--allowed slug,...] [--available slug,...] '
         '--check|--merge <catalogue>')


if __name__ == '__main__':
    args = sys.argv[1:]
    client = 'codex'
    if args[:1] == ['--client']:
        if len(args) < 2 or args[1] not in client_ids():
            raise SystemExit(USAGE)
        client = args[1]
        args = args[2:]
    # Tool/CI-only pins; never widen the stored file policy at runtime.
    allowed, args = _take_set(args, '--allowed')
    available, args = _take_set(args, '--available')
    if len(args) != 2 or args[0] not in ('--merge', '--check'):
        raise SystemExit(USAGE)
    path = Path(args[1])
    installed = client == 'codex' and allowed is None and available is None
    if args[0] == '--check':
        source = None
        if installed:
            allowed, available, source = installed_scope(path.parent)
        sys.exit(0 if check(path, client, allowed, available=available, source=source, use_picker=installed) else 1)
    merged = seed_installed(path) if installed else merge_file(path, client, allowed, available=available)
    print(f'rows={len(merged.get("models", []))} bytes={path.stat().st_size}')
