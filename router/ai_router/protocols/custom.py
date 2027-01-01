"""Resolve only explicitly selected private model IDs for this protocol."""
from types import MappingProxyType

from .. import availability, claude, provider_defs, request_context
from ..errors import UnknownModel
from ..picker import offers, selection


def extend(context, protocol, credentials, allowed):
    """The native discovery fallback must never claim a stale Router ID."""
    model = context.slug
    if context.row is not None or not isinstance(model, str):
        return context
    if protocol == provider_defs.MESSAGES and model.startswith(claude.CLAUDE_ROUTE_PREFIX):
        client, alias = 'claude', claude.row_alias
    elif protocol == provider_defs.RESPONSES and offers.reserved(model):
        client, alias = 'codex', lambda row: row.slug
    elif offers.reserved(model):
        raise UnknownModel(model, ())
    else:
        return context
    home = getattr(credentials, 'home', None)
    rows = selection.projection(home, client, allowed, availability.current, credentials)
    for row in rows or ():
        if offers.reserved(row.slug) and alias(row) == model:
            items = MappingProxyType({**context.catalogue, row.slug: row})
            return request_context.resolve(model, items, row.slug)
    raise UnknownModel(model, ())
