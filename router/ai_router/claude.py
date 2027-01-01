"""Anthropic Messages ingress for Claude Code. Same billing split, no translation.

Claude Code points ANTHROPIC_BASE_URL at the loopback router with the path
token in the URL, as the Codex base URL does. Requests arrive and leave in
Anthropic Messages format: an external provider listed in provider_defs with
a messages prefix serves a faithful Anthropic-compatible endpoint, so those
requests need only a host swap and a key swap while the body travels
byte-identical, which keeps thinking blocks, tool_use IDs and cache_control
exactly as the client sent them. Registry slugs owned by such a provider
take that route; every other model passes through to the subscription
upstream with the client's own credentials, mirroring SubscriptionProvider:
the router key never accompanies those requests and client credentials are
never stored or logged.
"""
import hashlib
import json
import sys

from . import claude_compat, messages_events, outbound, provider_defs, request_context, transport
from .errors import ClaudeSubscriptionRequired, PreparationError, UnknownModel, unsupported_route
from . import model_policy, registry
from .model_metadata import FAMILIES
from .picker import selection
from .clients import registry as client_table
from .registry import by_slug, row_serves, upstream_id_for
from .retired_slugs import EXTERNAL as RETIRED_EXTERNAL

# POST-only Messages paths; a future GET-only route (like /v1/models) must
# not silently become POST-routable.
CLAUDE_POST_PATHS = frozenset({'/v1/messages', '/v1/messages/count_tokens'})
CLAUDE_ALIAS_PREFIX = 'claude/'
CLAUDE_ROUTE_PREFIX = 'claude/scg/'


def claude_alias(slug):
    """Discovery id for one registry slug; None when it must not list."""
    return row_alias(by_slug(slug) if isinstance(slug, str) else None)


def row_alias(entry):
    """Discovery id for one registry row; None when it must not list."""
    defn = provider_defs.get(entry.provider) if entry is not None else None
    if defn is None or not row_serves(entry, provider_defs.MESSAGES):
        return None
    slug = entry.slug
    bare = slug.removeprefix('~')
    if bare.startswith('anthropic/'):
        return bare
    # Desktop accepts this stable gateway token; display_name keeps the actual
    # vendor/model/provider. It does not confer Claude family capabilities.
    return CLAUDE_ROUTE_PREFIX + hashlib.sha256(slug.encode()).hexdigest()


# Tier words the desktop accepts in anthropic_family_tier (client 1.49585.0).
FAMILY_TIERS = frozenset({'sonnet', 'opus', 'haiku', 'fable', 'mythos'})


def family_tier(alias):
    """Actual Claude family tier, or None for another vendor."""
    if isinstance(alias, str) and alias.startswith('anthropic/claude-'):
        word = alias.removeprefix('anthropic/claude-').split('-', 1)[0]
        if word in FAMILY_TIERS:
            return word
    return None


def models_listing(allowed=None, credentials=None):
    """Anthropic-style {data: [{id, display_name, anthropic_family_tier}]}.

    Verified rows first A-Z by display name, then preview rows A-Z.
    External rows outside the combined key-filtered set hide, matching
    the picker, the prompt and request routing; subscription rows list on.
    A portco allowlist (Plan 068) hides external rows it does not name, so
    a managed install without a policy announces nothing external.
    """
    from . import availability as _availability
    home = getattr(credentials, 'home', None)
    allowed = model_policy.restrict_picker(home, allowed)
    custom = selection.projection(home, 'claude', allowed, _availability.current, credentials)
    avail = _availability.combined_ids()
    allowset = None if allowed is None else frozenset(allowed)
    defn = client_table.get('claude')
    visible = [row for row in registry.MODELS if defn.discovery_visible(row)
               and (not provider_defs.is_external(row.provider)
                    or (custom is None and (allowset is None or row.slug in allowset)
                        and client_table.available_for_picker(row, avail)))]
    source = client_table.prefer_families(visible) if custom is None else [*visible, *custom]
    rows = []
    for entry in sorted(source, key=lambda m: (m.tier != 'verified', m.display_name.casefold())):
        alias = row_alias(entry)
        if alias is not None:
            preview = custom is not None and entry.tier == 'preview'
            row = {'id': alias, 'display_name': entry.display_name + (' · Preview' if preview else '')}
            tier = family_tier(alias)
            if tier is not None:
                row['anthropic_family_tier'] = tier
            rows.append(row)
    return {'data': rows}


USAGE = 'usage: python3.14 -m ai_router.claude --listing'


if __name__ == '__main__':
    if sys.argv[1:] != ['--listing']:
        raise SystemExit(USAGE)
    print(json.dumps(models_listing(), sort_keys=True))


def resolve(model, catalogue=None):
    """Registry slug for a discovery id or direct slug; model untouched if unknown."""
    rows = request_context.capture() if catalogue is None else catalogue
    slug = model
    if isinstance(slug, str) and slug in rows:
        return slug
    if isinstance(model, str) and '~' + model in rows:
        return '~' + model  # truthful discovery IDs retain tracking-row membership
    if isinstance(model, str) and model.startswith(CLAUDE_ROUTE_PREFIX):
        return next((entry.slug for entry in rows.values()
                     if row_alias(entry) == model), model)
    return model


class ExternalMessagesProvider:
    """One external provider serving Anthropic Messages (Plan 141)."""

    def __init__(self, defn, region='global'):
        self.defn = defn
        self.name = defn.id
        if defn.regional:
            self.region = (region if provider_defs.valid_bedrock_region(region)
                           else 'us-east-1')
        else:
            self.region = region if provider_defs.valid_region(region) else 'global'
        self.host = provider_defs.host_for(defn.id, self.region)
        self.kind = defn.kind

    def prepare(self, model, path, payload, raw_body, headers, credentials, decoded_len=None,
                context=None):
        if path not in CLAUDE_POST_PATHS:
            raise PreparationError('Claude ingress serves messages only')
        if path == '/v1/messages/count_tokens' and not self.defn.messages_token_count:
            # Claude Code estimates locally when this optional endpoint is absent.
            raise unsupported_route()
        body = raw_body
        if context is None:  # a direct call; routed requests resolved at ingress
            context = request_context.resolve(model, request_context.capture(), resolve(model))
        slug, entry = context.slug, context.row
        if getattr(entry, 'media_kind', None) is not None:
            raise PreparationError('Media generation models require the Codex Responses route')
        upstream = upstream_id_for(entry) if entry is not None else slug
        projected = outbound.project_messages_external(payload, model, upstream)
        # Unchanged bodies keep client serialization. Encoded external input
        # leaves decoded because these fresh headers omit Content-Encoding.
        if projected is not payload or transport.encoded(headers):
            body = json.dumps(projected).encode()
        from . import availability
        key = availability.request_key(self, entry, credentials)
        if self.defn.regional:
            # Bedrock Mantle Messages: the API key travels as x-api-key
            # with the Anthropic version header (AWS Messages guide).
            headers = {'x-api-key': key,
                       'anthropic-version': '2023-06-01',
                       'Content-Type': 'application/json',
                       'Accept-Encoding': 'identity'}
            headers.update(dict(self.defn.request_headers))
        else:
            headers = {'Authorization': 'Bearer ' + key,
                       'Content-Type': 'application/json',
                       'Accept-Encoding': 'identity'}
        return transport.Prepared(
            self.host, self.defn.path_for(provider_defs.MESSAGES, path), headers,
            body, set(), self.name, context=context, decoded_body_bytes=len(body))

    def adapt(self, response, tool_names, notes=None):
        chunks = transport.passthrough(response)
        kind, encoding = transport.describe_response(response)
        if kind == 'sse':
            chunks = claude_compat.shape(chunks)
        elif kind == 'json' and encoding == 'identity':
            chunks = [claude_compat.shape_json(
                transport.read_capped(response, transport.MAX_UPSTREAM_BODY))]
        yield from chunks

    def events(self, response, notes):
        return messages_events.external_events(
            claude_compat.shaped_frames(transport.passthrough(response)), notes)


class ClaudeSubscriptionProvider:
    """The client's own Claude login; the router holds no credential."""

    def __init__(self):
        self.defn = provider_defs.ANTHROPIC
        self.name = self.defn.id
        self.host = self.defn.host
        self.kind = self.defn.kind

    def prepare(self, model, path, payload, raw_body, headers, credentials, decoded_len=None,
                context=None):
        auth = headers.get('Authorization', '')
        if not (auth.startswith('Bearer ') or 'x-api-key' in headers):
            raise PermissionError('Claude subscription authentication required')
        fwd = {k: v for k, v in headers.items() if k.lower() not in transport.HOP_HEADERS}
        projected = outbound.project_messages_subscription(payload)
        body = raw_body if projected is payload else json.dumps(projected).encode()
        return transport.Prepared(self.host, path, fwd, body, set(), self.name,
                                  context=context, decoded_body_bytes=decoded_len)

    def adapt(self, response, tool_names, notes=None):
        yield from transport.passthrough(response)


def select(model, path, openai_mode='subscription', anthropic_mode=None,
           region='global', bedrock_region='us-east-1',
           allowed=None, catalogue=None):
    rows = request_context.capture() if catalogue is None else catalogue
    slug = resolve(model, rows)
    if isinstance(model, str) and slug == model and (
            model.startswith(CLAUDE_ALIAS_PREFIX)
            or (model not in rows and (model in RETIRED_EXTERNAL or model in FAMILIES or '~' + model in FAMILIES))):
        raise UnknownModel(model, ())
    entry = rows.get(slug) if isinstance(model, str) else None
    defn = provider_defs.get(entry.provider) if entry is not None else None
    if defn is not None and defn.kind == provider_defs.EXTERNAL:
        if not row_serves(entry, provider_defs.MESSAGES):
            raise PreparationError(
                f'{defn.label} models are available to Codex only: '
                'this model does not serve the Anthropic Messages API')
        # Plan 068: a portco allowlist gates routing, never just the picker.
        # None means no policy provisioned (today's behavior). Aliases and
        # bare Anthropic ids resolve to the registry slug before the check.
        if allowed is not None and slug not in frozenset(allowed):
            raise UnknownModel(slug, ())
        # Key-filtered availability gates routing like the picker: with no
        # successful snapshot the key shows no approved external models.
        from . import availability as _availability
        if not _availability.permitted(slug, provider_id=defn.id):
            raise UnknownModel(slug, ())
        return ExternalMessagesProvider(
            defn, bedrock_region if defn.regional else region)
    # Independent subscription choice; missing mode reproduces the legacy
    # behavior of following openai_mode. Never widened by migration.
    if (anthropic_mode if anthropic_mode is not None else openai_mode) == 'none':
        raise ClaudeSubscriptionRequired()
    return ClaudeSubscriptionProvider()
