"""Offline contracts for historical usage and exact OpenRouter reconciliation."""
import io
import json
import sqlite3
import unittest
from contextlib import closing
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ai_router import spend_recovery, thread_spend
from ai_router.codex_spend_history import History
from tests.harness import tmp_home

CHAT, CHILD, OLDER, TOKEN_ONLY = (f'00000000-0000-4000-8000-{n:012d}' for n in range(1, 5))


def row(kind, **payload):
    return {'type': kind, 'payload': payload}


def usage(chat, response):
    return row('token_usage_record', thread_id=chat, turn_id='test-turn', response_id=response,
               usage={'input_tokens': 1000, 'output_tokens': 2000, 'unexpected': 'synthetic content'})


def rollout(home, chat, *events, archived=False):
    folder = home / ('archived_sessions' if archived else 'sessions')
    folder.mkdir(exist_ok=True)
    path = folder / f'rollout-test-{chat}.jsonl'
    rows = [row('session_meta', id=chat, model_provider='openai'),
            row('turn_context', turn_id='test-turn', model='gpt-6-luna', effort='high'), *events]
    path.write_text(''.join(json.dumps(value) + '\n' for value in rows), encoding='utf-8')
    return path


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.history = History(self.home / 'codex')
        self.history.home.mkdir()

    def link(self):
        with closing(sqlite3.connect(self.history.home / 'state_5.sqlite')) as db, db:
            db.execute('CREATE TABLE threads(id TEXT, tokens_used INTEGER)')
            db.execute('INSERT INTO threads VALUES (?, ?)', (TOKEN_ONLY, 1000))
            db.execute('CREATE TABLE thread_spawn_edges(parent_thread_id TEXT, child_thread_id TEXT)')
            db.execute('INSERT INTO thread_spawn_edges VALUES (?, ?)', (CHAT, CHILD))

    def test_current_and_archived_chat_use_exact_id_and_subscription_is_separate(self):
        self.link()
        active = rollout(self.history.home, CHAT, usage(CHAT, 'gen-active'), usage(CHAT, 'resp_included'))
        rollout(self.history.home, CHILD, usage(CHILD, 'gen-child'))
        rollout(self.history.home, OLDER, usage(OLDER, 'gen-older'), archived=True)
        for rid, price in [('gen-active', '0.02'), ('gen-child', '0.03'), ('gen-older', '0')]:
            thread_spend.save_recovered_charge(self.home, rid, 'test/served', Decimal(price))
        current = thread_spend.read_snapshot(self.home, CHAT, self.history)
        self.assertEqual(current['total_usd'], '0.05')
        self.assertEqual(current['subscription_usd'], '0.0011')
        self.assertEqual(current['subagents'][0]['total_usd'], '0.03')
        self.assertEqual(current['history']['recovered_calls'], 2)
        older = thread_spend.read_snapshot(self.home, OLDER, self.history)
        self.assertEqual(older['total_usd'], '0')
        self.assertEqual(older['history']['recovered_calls'], 1)
        unknown = thread_spend.read_snapshot(self.home, TOKEN_ONLY, self.history)
        self.assertEqual(unknown['history']['token_only'], 1000)
        self.assertIsNone(unknown['total_usd'])
        with active.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(usage(CHAT, 'gen-next')) + '\n')
        changed = thread_spend.read_snapshot(self.home, CHAT, self.history)
        self.assertEqual(changed['history']['unrecovered_calls'], 1)
        records, _ = self.history.read(CHAT)
        self.assertNotIn('unexpected', records[0].usage)

    def test_reused_id_across_chats_is_not_attributed_in_all_chat_recovery(self):
        rollout(self.history.home, CHAT, usage(CHAT, 'gen-shared'), usage(OLDER, 'gen-wrong-thread'))
        rollout(self.history.home, OLDER, usage(OLDER, 'gen-shared'), archived=True)
        records, _ = self.history.read()
        self.assertEqual(records, [])

    def record(self, n, cost=None, rid=None):
        thread_spend._record(self.home, f'{n:032x}', {'thread_id': CHAT},
                             [(1, 'openrouter', cost, 'test/requested', 'high', None, rid)], Mock())

    def test_reported_duplicate_wins_and_legacy_overlap_is_held_out(self):
        rollout(self.history.home, CHAT, usage(CHAT, 'gen-present'), usage(CHAT, 'gen-overlap'))
        self.record(1, rid='gen-present')
        self.record(2, ('test/served', Decimal('0.02')), 'gen-present')
        self.record(3, ('test/legacy', Decimal('0.04')))
        thread_spend.save_recovered_charge(self.home, 'gen-overlap', 'test/served', Decimal('0.03'))
        result = thread_spend.read_snapshot(self.home, CHAT, self.history)
        self.assertEqual(result['reported_calls'], 2)
        self.assertEqual(result['unavailable_calls'], 0)
        self.assertEqual(result['total_usd'], '0.06')
        self.assertEqual(result['history']['overlap_usd'], '0.03')
        self.assertEqual(result['history']['overlap_calls'], 1)

    def test_recovery_skips_price_known_and_adds_missing_retained_ledger_ids(self):
        rollout(self.history.home, CHAT, usage(CHAT, 'gen-live'), usage(CHAT, 'gen-missing'))
        self.record(1, ('test/served', Decimal('0.02')), 'gen-live')
        self.record(2, rid='gen-ledger')
        lookup = Mock(side_effect=lambda host, key, rid: ('test/served', Decimal('0.04'))
                      if rid == 'gen-ledger' else None)
        with patch.object(spend_recovery.Credentials, 'key_for', return_value='synthetic-key'):
            self.assertEqual(spend_recovery.recover(self.home, self.history, CHAT, 2, lookup), (1, 1, 0))
            self.assertEqual(spend_recovery.recover(self.home, self.history, limit=1, lookup=lookup), (0, 1, 0))
        ids = [call.args[-1] for call in lookup.call_args_list]
        self.assertEqual(ids, ['gen-missing', 'gen-ledger', 'gen-missing'])
        current = thread_spend.read_snapshot(self.home, CHAT, self.history)
        self.assertEqual(current['total_usd'], '0.06')
        self.assertEqual(current['history']['reconciled_calls'], 1)
        self.assertEqual(current['history']['unrecovered_calls'], 1)

    def test_lookup_bounded_and_stops_on_upstream_error(self):
        rollout(self.history.home, CHAT, usage(CHAT, 'gen-last'), usage(CHAT, 'gen-first'))
        with patch.object(spend_recovery.Credentials, 'key_for', return_value='synthetic-key'):
            lookup = Mock(return_value=None)
            self.assertEqual(spend_recovery.recover(self.home, self.history, limit=1, lookup=lookup), (0, 1, 1))
            lookup.side_effect = OSError('OpenRouter returned HTTP 429')
            with self.assertRaisesRegex(RuntimeError, 'HTTP 429'):
                spend_recovery.recover(self.home, self.history, limit=2, lookup=lookup)
            self.assertEqual(lookup.call_count, 2)
        with self.assertRaises(ValueError):
            spend_recovery.recover(self.home, self.history, limit=0)

    def test_recovered_charge_retries_busy_write_until_lock_released(self):
        import threading
        db_path = self.home / 'thread-spend' / 'attempts.sqlite3'
        db_path.parent.mkdir(mode=0o700)
        db_path.touch(mode=0o600)
        with closing(sqlite3.connect(db_path)) as db, db:
            db.execute('CREATE TABLE recovered_charges ('
                       'response_id TEXT PRIMARY KEY, model TEXT NOT NULL, usd TEXT NOT NULL)')
        held = sqlite3.connect(db_path, timeout=5)
        held.execute('BEGIN IMMEDIATE')
        held.execute("INSERT INTO recovered_charges VALUES ('gen-held', 'test/served', '1')")
        done = threading.Event()

        def save():
            thread_spend.save_recovered_charge(self.home, 'gen-test', 'test/served', Decimal('0.05'))
            done.set()

        worker = threading.Thread(target=save)
        worker.start()
        self.assertTrue(worker.is_alive())
        held.rollback()
        held.close()
        self.assertTrue(done.wait(10))
        worker.join(10)
        self.assertEqual(thread_spend.recovered_charges(self.home), {'gen-test': ('test/served', Decimal('0.05'))})


class LookupTests(unittest.TestCase):
    def test_requires_matching_id_model_and_nonnegative_numeric_cost(self):
        with patch.object(spend_recovery.http.client, 'HTTPSConnection') as connection:
            wire = connection.return_value
            reply = wire.getresponse
            for body in ('{"id":"gen-wrong","model":"test/model","total_cost":0.1}',
                         '{"id":"gen-test","model":"test/model","total_cost":true}',
                         '{"id":"gen-test","model":"test/model","total_cost":-0.1}',
                         '{"id":"gen-test","model":null,"total_cost":0.1}'):
                reply.return_value = SimpleNamespace(status=200, read=io.BytesIO(
                    ('{"data":' + body + '}').encode()).read)
                with self.assertRaises(ValueError):
                    spend_recovery.fetch('provider.invalid', 'synthetic-key', 'gen-test')
            reply.return_value = SimpleNamespace(status=200, read=io.BytesIO(
                b'{"data":{"id":"gen-test","model":"test/model","total_cost":0.123456789123456789}}').read)
            self.assertEqual(spend_recovery.fetch('provider.invalid', 'synthetic-key', 'gen-test'),
                             ('test/model', Decimal('0.123456789123456789')))
            self.assertEqual(wire.request.call_args.args[0], 'GET')
            self.assertTrue(wire.request.call_args.args[1].endswith('?id=gen-test'))
            reply.return_value = SimpleNamespace(status=404)
            self.assertIsNone(spend_recovery.fetch('provider.invalid', 'synthetic-key', 'gen-test'))
            reply.return_value = SimpleNamespace(status=302)
            with self.assertRaisesRegex(OSError, '302'):
                spend_recovery.fetch('provider.invalid', 'synthetic-key', 'gen-test')
            with self.assertRaises(ValueError):
                spend_recovery.fetch('provider.invalid', 'synthetic-key', 'invalid')
