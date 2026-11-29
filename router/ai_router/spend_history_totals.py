"""Reconcile Codex usage rows against Router attempts using exact response IDs."""
from collections import Counter, defaultdict
from decimal import Decimal

from . import provider_defs, subscription_value
from .codex_spend_history import GENERATION

_OPENROUTER = provider_defs.OPENROUTER.id
_OPENAI = provider_defs.OPENAI.id
_KINDS = ('reported', 'plan', 'unavailable')
_LEGACY_ROUTES = {'reported': _OPENROUTER, 'plan': _OPENAI}


def merge(rows, responses, recovered, tokens):
    legacy_paid, legacy_plan = set(), set()
    records = {record.id: record for record in responses}
    seen, merged = {}, []
    reconciled = set()
    # A duplicate observation without a charge must not hide a reported one.
    for chat, kind, model, usd, route, attempted, effort, rid in sorted(rows, key=_evidence_rank):
        if rid and route in (_OPENAI, _OPENROUTER):
            key = route, rid
            if key in seen:
                continue
            seen[key] = kind
        elif not rid:
            if route in (None, _OPENROUTER) and kind == 'reported':
                legacy_paid.add(chat)
            if kind == 'plan':
                legacy_plan.add(chat)
        saved = recovered.get(rid) if route == _OPENROUTER else None
        if saved is not None and kind != 'reported':
            model, usd = saved
            kind = 'reported'
            reconciled.add(rid)
        record = records.get(rid)
        if record and record.chat == chat and kind == 'plan':
            estimate = subscription_value.estimate(record.model, record.usage)
            if record.provider == _OPENAI and estimate is not None and usd is None:
                model, usd = record.model, estimate
        merged.append((chat, kind, model, usd, route, attempted, effort, rid))

    counts = Counter(recovered_calls=0, reconciled_calls=len(reconciled), overlap_calls=0, unrecovered_calls=0)
    amounts = Counter()
    for record in responses:
        chat, rid, model, effort = record.chat, record.id, record.model, record.effort
        if GENERATION.fullmatch(rid):
            counts['generation_calls'] += 1
            evidence = seen.get((_OPENROUTER, rid))
            if rid in reconciled or evidence == 'reported':
                continue
            if evidence is not None:
                counts['unrecovered_calls'] += 1
                continue
            if rid not in recovered:
                counts['unrecovered_calls'] += 1
                continue
            served, cost = recovered[rid]
            if chat in legacy_paid:
                counts['overlap_calls'] += 1
                amounts['overlap_usd'] += cost
            else:
                counts['recovered_calls'] += 1
                merged.append((chat, 'reported', served, cost, _OPENROUTER, model, effort, rid))
        elif record.provider == _OPENAI:
            if (_OPENAI, rid) in seen:
                continue
            estimate = subscription_value.estimate(model, record.usage)
            if chat in legacy_plan:
                if estimate is not None:
                    counts['historical_plan_calls'] += 1
                    amounts['historical_plan_usd'] += estimate
            else:
                counts['historical_plan_added'] += 1
                merged.append((chat, 'plan', model, estimate, _OPENAI, model, effort, rid))

    usage_chats = {record.chat for record in responses}
    counts['token_only'] = sum(n for chat, n in tokens.items() if chat not in usage_chats)
    if not responses and not counts['token_only'] and not reconciled:
        return merged, {}
    return merged, {'history': {
        'responses': len(responses),
        **dict(counts),
        **{key: format(value, 'f') for key, value in amounts.items()},
    }}


def _evidence_rank(row):
    if row[1] == 'reported':
        return 0
    return 1 if row[3] is not None else 2


def _usd(amount):
    return format(amount.normalize(), 'f')


def _add_charge(charges, model, effort, amount):
    key = model, effort
    cost, calls = charges.get(key, (Decimal(0), 0))
    charges[key] = cost + amount, calls + 1


def _cost_breakdown(charges):
    models = defaultdict(Decimal)
    efforts = []
    ordered = sorted(charges.items(), key=lambda row: (-row[1][0], row[0][0] or '', row[0][1] or ''))
    for (model, effort), (cost, calls) in ordered:
        models[model] += cost
        efforts.append({'model': model, 'effort': effort, 'usd': _usd(cost), 'calls': calls})
    total = _usd(sum(models.values(), Decimal(0))) if models else None
    return {'total_usd': total, 'efforts': efforts,
            'models': [{'model': model, 'usd': _usd(cost)} for model, cost in
                       sorted(models.items(), key=lambda row: (-row[1], row[0] or ''))]}


def _coverage(counts):
    return {f'{kind}_calls': counts[kind] for kind in _KINDS}


def _routed_attempts(routes):
    ordered = sorted(routes.items(), key=lambda row: (row[0][0] or '', row[0][1] or ''))
    return [{'route': route, 'model': model, 'calls': sum(counts[kind] for kind in _KINDS),
             'usd': _usd(counts['usd']) if counts['reported'] else None, **_coverage(counts),
             **({'subscription_usd': _usd(counts['subscription_usd'])} if 'subscription_usd' in counts else {})}
            for (route, model), counts in ordered]


class Spend:
    def __init__(self):
        self.counts = Counter()
        self.charges = {}
        self.routes = defaultdict(Counter)

    def add(self, kind, model, amount, route, attempt_model, effort):
        self.counts[kind] += 1
        routed = self.routes[route or _LEGACY_ROUTES.get(kind), attempt_model or model]
        routed[kind] += 1
        if kind == 'plan' and amount is not None:
            routed['subscription_usd'] += amount
        elif amount is not None:
            routed['usd'] += amount
            _add_charge(self.charges, model, effort, amount)

    def snapshot(self):
        result = {**_cost_breakdown(self.charges), **_coverage(self.counts),
                  'routed_attempts': _routed_attempts(self.routes)}
        priced = [Decimal(row['subscription_usd']) for row in result['routed_attempts']
                  if 'subscription_usd' in row]
        if priced:
            included = sum(priced)
            result['subscription_usd'] = _usd(included)
            result['full_usd'] = _usd(Decimal(result['total_usd'] or '0') + included)
        return result
