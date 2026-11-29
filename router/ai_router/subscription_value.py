"""Estimate the standard text API equivalent of observed subscription usage."""
from decimal import Decimal

# USD per million tokens. OpenAI API prices checked 2026-11-29.
# Fields are ordinary input, cached input, cache write, output, and context cap.
_RATES = {
    'gpt-6-luna': ('0.10', '0.01', '0.125', '0.50', 272000),
    'gpt-6-sol': ('2', '0.20', '2.50', '10', 272000),
    'gpt-6.1-sol': ('2', '0.10', '2.50', '10', 272000),
    'gpt-6.1-terra': ('1', '0.05', '1.25', '5', 272000),
    'gpt-6.2-sol': ('2', '0.10', '2.50', '10', 272000),
    'gpt-6.2-astra': ('8', '0.40', '10', '40', 272000),
    'gpt-5.6-luna': ('0.20', '0.02', '0.25', '1.20', 272000),
    'gpt-5.6-terra': ('2', '0.20', '2.50', '12', 272000),
    'gpt-5.3-codex': ('1.75', '0.175', '2.1875', '14', None),
}


def estimate(model, usage):
    """Return a partial API-equivalent estimate, never a subscription charge.

    Unknown cache-write retention is estimated at the 30-minute rate.
    Missing cache fields are treated as uncached.
    """
    if model not in _RATES or not isinstance(usage, dict):
        return None
    incoming, outgoing = usage.get('input_tokens'), usage.get('output_tokens')
    cached = usage.get('cached_input_tokens', 0)
    written = usage.get('cache_write_input_tokens', 0)
    if any(type(n) is not int or not 0 <= n <= 10_000_000
           for n in (incoming, outgoing, cached, written)):
        return None
    if cached + written > incoming:
        return None
    input_rate, cached_rate, write_rate, output_rate, cap = _RATES[model]
    input_rate, cached_rate, write_rate, output_rate = map(
        Decimal, (input_rate, cached_rate, write_rate, output_rate))
    if cap is not None and incoming > cap:
        input_rate *= 2
        cached_rate *= 2
        write_rate *= 2
        output_rate *= Decimal('1.5')
    cost = ((incoming - cached - written) * input_rate + cached * cached_rate
            + written * write_rate + outgoing * output_rate)
    return cost / 1_000_000
