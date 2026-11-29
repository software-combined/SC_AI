"""Recover provider-reported charges for saved OpenRouter response IDs."""
import argparse
import http.client
import json
import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

from . import provider_defs, state, thread_spend
from .codex_spend_history import GENERATION, History, obj
from .credentials import Credentials
from .request_evidence import identifier, thread_id

LIMIT = 5000


def fetch(host, key, generation):
    if not GENERATION.fullmatch(generation):
        raise ValueError('Invalid generation ID')
    path = provider_defs.OPENROUTER.generation_path + '?' + urlencode({'id': generation})
    with closing(http.client.HTTPSConnection(host, timeout=5)) as conn:
        conn.request('GET', path, headers={'Authorization': 'Bearer ' + key})
        reply = conn.getresponse()
        if reply.status == 404:
            return None
        if reply.status != 200:
            raise OSError(f'OpenRouter returned HTTP {reply.status}')
        body = reply.read(128 * 1024 + 1)
    if len(body) > 128 * 1024:
        raise ValueError('OpenRouter response exceeds lookup limit')
    data = obj(obj(json.loads(body, parse_float=Decimal)).get('data'))
    cost = data.get('total_cost')
    model = identifier(data.get('model'))
    if data.get('id') != generation or type(cost) not in (int, Decimal) or model is None:
        raise ValueError('Invalid OpenRouter charge record')
    cost = Decimal(cost)
    if not cost.is_finite() or not 0 <= cost <= 10**10 or cost.as_tuple().exponent < -100:
        raise ValueError('Invalid OpenRouter charge amount')
    return model, cost.copy_abs()


def recover(home, history, chat=None, limit=LIMIT, lookup=fetch):
    """Perform bounded metadata requests. Persist only validated charges and IDs."""
    if not 1 <= limit <= LIMIT:
        raise ValueError('Lookup limit out of range')
    rows, _ = thread_spend.read_ledger(home, chat) if chat else ((), {})
    records, _ = history.read(chat, {row[0] for row in rows})
    candidates = {row.id for row in records if GENERATION.fullmatch(row.id)}
    candidates.update(thread_spend.unpriced_openrouter_ids(home, chat, rows))
    cached = thread_spend.known_openrouter_charges(home)
    pending = sorted(candidates - cached, reverse=True)
    if not pending:
        return 0, 0, 0
    config = state.read(state.path(home)) or {}
    provider = provider_defs.OPENROUTER
    host = provider_defs.region_host(provider.id, config.get('openrouter_region', 'global'))
    if host is None:
        raise ValueError('OpenRouter region is unavailable')
    key = Credentials(config, home=home).key_for(provider.id)
    saved = missing = 0
    for rid in pending[:limit]:
        try:
            charge = lookup(host, key, rid)
        except (OSError, http.client.HTTPException, ValueError) as exc:
            # No redirects, retries, or raw upstream error bodies.
            if type(exc) is OSError and str(exc).startswith('OpenRouter returned HTTP '):
                reason = str(exc)
            else:
                reason = type(exc).__name__
            raise RuntimeError(f'Lookup stopped after {saved} recovered and {missing} missing: {reason}') from None
        if charge is None:
            missing += 1
        else:
            thread_spend.save_recovered_charge(home, rid, *charge)
            saved += 1
    return saved, missing, max(0, len(pending) - limit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument('--thread', type=thread_id)
    scope.add_argument('--all', action='store_true')
    parser.add_argument('--limit', type=int, default=LIMIT)
    parser.add_argument('--home', type=Path, default=state.default_home())
    args = parser.parse_args()
    if not args.all and args.thread is None:
        parser.error('Invalid thread ID')
    try:
        saved, missing, remaining = recover(args.home, History(), args.thread, args.limit)
    except RuntimeError as exc:
        parser.exit(1, f'{exc}\n')
    except (OSError, LookupError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f'OpenRouter recovery unavailable: {type(exc).__name__}\n')
    print(f'Recovered: {saved}; no provider record: {missing}; unqueried this run: {remaining}')


if __name__ == '__main__':
    main()
