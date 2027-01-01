"""Pure model metadata normalization (Plan 064). No command/client imports.

Vendor/name qualification, Codex modality projection, and refresh display
names. Consumed by models.py (new rows) and live_refresh.py (derived
fields). Must never import models, live_refresh, catalogue, providers,
installer, or clients.
"""
import re

from . import provider_defs

# Codex input vocabulary: change this one line if Codex widens InputModality.
CODEX_MODALITIES = ('text', 'image', 'audio')

# Only published family aliases may replace these picker choices. Keep the
# release's exact routes for saved chats and policies that only grant a pin.
FAMILIES = {
    '~anthropic/claude-opus-latest': 'anthropic/claude-opus-5.6',
    '~anthropic/claude-sonnet-latest': 'anthropic/claude-sonnet-5.6',
    '~anthropic/claude-fable-latest': 'anthropic/claude-fable-5.2',
    '~anthropic/claude-haiku-latest': 'anthropic/claude-haiku-5.5',
    '~deepseek/deepseek-flash-latest': 'deepseek/deepseek-v4.1-flash-1214',
    '~deepseek/deepseek-pro-latest': 'deepseek/deepseek-v4-pro-0813',
    '~google/gemini-carbon-latest': 'google/gemini-4-carbon',
    '~google/gemini-neon-latest': 'google/gemini-4-neon',
    '~google/gemini-flash-latest': 'google/gemini-helium',
    '~moonshotai/kimi-pro-latest': 'moonshotai/kimi-k3.1-pro',
    '~openai/gpt-astra-latest': 'openai/gpt-6.3-astra',
    '~openai/gpt-sol-latest': 'openai/gpt-6.2-sol',
    '~openai/gpt-terra-latest': 'openai/gpt-6.1-terra',
    '~openai/gpt-luna-latest': 'openai/gpt-6-luna',
    '~x-ai/grok-latest': 'x-ai/grok-4.7',
    '~z-ai/glm-latest': 'z-ai/glm-5.4',
    '~z-ai/glm-flash-latest': 'z-ai/glm-5.3-flash',
}

VENDOR_BY_SLUG_PREFIX = {
    'anthropic': 'Anthropic', 'deepseek': 'DeepSeek', 'google': 'Google',
    'meta': 'Meta', 'moonshotai': 'MoonshotAI', 'openai': 'OpenAI',
    'qwen': 'Qwen', 'x-ai': 'SpaceXAI', 'z-ai': 'Z.ai',
}


def qualify_name(slug, live):
    """Qualified label (<Vendor>: <Short>) for one live metadata entry.

    Keeps any version/snapshot token verbatim, so a pinned row never
    masquerades as a tracking row; drops one redundant leading vendor word
    ("DeepSeek: DeepSeek V4 ..." -> "DeepSeek: V4 ..."). A live name without
    a vendor prefix falls back to the registry VENDOR_BY_SLUG_PREFIX map.
    """
    target = live.get('alias_target')
    name = target.get('name') if isinstance(target, dict) else None
    name = name or live.get('name', slug)
    vendor, sep, short = name.partition(':')
    if sep:
        vendor, short = vendor.strip(), short.strip()
    else:
        prefix = slug.split('/')[0].lstrip('~')
        vendor = VENDOR_BY_SLUG_PREFIX.get(prefix, prefix.replace('-', ' ').title())
        short = name
    first, _, rest = short.strip().partition(' ')
    if rest and first.rstrip('s').lower() == vendor.rstrip('s').lower().split()[-1]:
        short = rest
    # Upstream joins a model to its version with hyphens (MiMo-V2.6-Flash).
    # The picker reads <Model> <Version>, so a hyphen before a new word
    # becomes a space. A hyphen inside one token (GPT-5.6, V2.6) stays.
    short = re.sub(r'(?<=[A-Za-z0-9])-(?=[A-Z])', ' ', short.strip())
    return vendor, f'{vendor}: {short}'


def project_modalities(live_modalities):
    """Canonical Codex modalities advertised live, in canonical order."""
    return [m for m in CODEX_MODALITIES if m in (live_modalities or [])]


def refresh_display_name(row, live):
    """Use the resolved model name, retaining the release vendor and provider."""
    target = live.get('alias_target')
    name = target.get('name') if isinstance(target, dict) else None
    if row['slug'].startswith('~'):
        if not isinstance(name, str) or not name.strip() or 'latest' in name.casefold():
            return row.get('display_name')
        vendor, qualified = qualify_name(row['slug'], {'name': name})
        short = qualified.removeprefix(vendor + ': ')
        label = provider_defs.label_for(row.get('provider') or provider_defs.DEFAULT_EXTERNAL)
        return f"{row.get('vendor') or vendor}: {short} · {label}"
    name = name or live.get('name')
    if name:
        vendor, qualified = qualify_name(row['slug'], {'name': name})
        if vendor == row.get('vendor'):
            label = provider_defs.label_for(
                row.get('provider') or provider_defs.DEFAULT_EXTERNAL)
            return qualified + ' \u00b7 ' + label
    return row.get('display_name')
