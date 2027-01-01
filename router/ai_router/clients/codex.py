"""Codex capability projection (Plan 064). One owner for Codex fields.

Consumed by catalogue merge (new/merged entries) and the legacy apply path
(live refreshes). The same snapshot through either path yields identical
capability fields. Pinned exclusions, default reasoning, schema quirks,
tier, and probe-gated flags are preserved, never promoted.
"""
from ..capabilities import (COMP_HASH, MULTI_AGENT_VERSION, NODE_REPL_DISABLED,
                            advertised_or_pinned, client_fields,
                            checked_level_entries)
from ..registry import picker_key

ROW_TEMPLATE = {
    'shell_type': 'unified_exec',
    'visibility': 'list',
    'supported_in_api': True,
    'additional_speed_tiers': [],
    'service_tiers': [],
    'availability_nux': None,
    'upgrade': None,
    'model_messages': None,
    'include_skills_usage_instructions': True,
    'include_plugin_usage_instructions': True,
    'include_apps_usage_instructions': True,
    'default_reasoning_summary': 'none',
    'support_verbosity': False,
    'default_verbosity': 'low',
    'apply_patch_tool_type': None,
    'web_search_tool_type': 'text_and_image',
    'truncation_policy': {'mode': 'tokens', 'limit': 10000},
    'supports_image_detail_original': True,
    'comp_hash': COMP_HASH,
    'effective_context_window_percent': 90,
    'experimental_supported_tools': [],
    'supports_search_tool': True,
    'use_responses_lite': False,
    'node_repl_auto_review_required': False,
    'node_repl_disabled': NODE_REPL_DISABLED,
    'tool_mode': None,
    'multi_agent_version': MULTI_AGENT_VERSION,
    'multi_agent_reasoning_effort': None,
    # Codex >=0.153.4 needs these too or chat creation fails without them.
    'available_in_plans': ['business', 'edu', 'edu_plus', 'edu_pro', 'education',
                           'enterprise', 'enterprise_cbp_automation', 'enterprise_cbp_trial',
                           'enterprise_cbp_usage_based', 'finserv', 'free', 'free_workspace',
                           'go', 'hc', 'k12', 'plus', 'pro', 'prolite', 'quorum', 'sci',
                           'self_serve_business_prolite', 'self_serve_business_usage_based',
                           'team'],
    'prefer_websockets': True,
    'minimal_client_version': '0.153.0',
    'supports_parallel_tool_calls': True,
    'supports_reasoning_summaries': True,
    'default_service_tier': None,
    'model_specialty': None,
    'auto_compact_token_limit': None,
    'auto_review_model_override': None,
}


def capability_fields(model, live=None, default=None):
    """Codex capability fields for one validated Model snapshot.

    `live` is the optional live metadata entry for the same slug; when
    absent, pinned snapshot values stand. `default` overrides the snapshot
    default reasoning level; the apply path passes the catalogue row's own
    default so existing rows keep their operative value. Returns the patch
    dict applied onto catalogue rows by both merge and apply paths.
    """
    slug = model.slug
    patch = client_fields(slug)
    advertised = advertised_or_pinned(
        slug, ((live or {}).get('reasoning') or {}).get('supported_efforts')) or model.reasoning
    patch['supported_reasoning_levels'] = checked_level_entries(
        slug, advertised, model.default_reasoning if default is None else default)
    arch = ((live or {}).get('architecture') or {})
    if 'input_modalities' in arch:
        mods = arch['input_modalities']
        patch['input_modalities'] = [m for m in model.modalities if m in mods]
    else:
        patch['input_modalities'] = list(model.modalities)
    return patch


def external_priorities(rows, subscription_count, custom):
    """Custom can mix registry rows with previews that all start at priority 100."""
    ordered = sorted(rows, key=lambda row: picker_key(row.vendor, row.tier, row.display_name, row.slug))
    start = max(100, subscription_count + 1)
    return {row.slug: rank if custom else row.priority for rank, row in enumerate(ordered, start)}


def picker_rows(entries, subscriptions, visible, custom):
    """Align file order and Codex priority without changing the registry."""
    for index, slug in enumerate(subscriptions, 1):
        entries[slug]['priority'] = index
    priorities = external_priorities(visible, len(subscriptions), custom)
    for slug, priority in priorities.items():
        entries[slug]['priority'] = priority
    return [entries[slug] for slug in (*subscriptions, *priorities)]
