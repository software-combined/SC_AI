"""Offline contracts for exact chat attribution and provider-reported costs."""
import json
import sqlite3
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from ai_router import (compaction_summary, provider_defs, providers, request_evidence,
                       router, sse, thread_spend)
from tests.fakes import FakeUpstream, install_fake
from tests.harness import StubCredentials, auth_file, post, start_server, test_state, tmp_home

ROOT, CHILD, NESTED, OTHER = (str(n) * 8 + '-0000-0000-0000-000000000000' for n in range(1, 5))
MODEL = 'deepseek/deepseek-v4.1-flash-1017'
SERVED = 'test/served-model'
CANARY = 'DO NOT PERSIST THIS SYNTHETIC USER CONTENT'


def event(kind, model=SERVED, **body):
    return sse.frame(json.dumps({
        'type': kind, 'response': {'model': model, 'output': [], **body},
    }).encode())


def frame_response(wire):
    return FakeUpstream(200, wire, [('Content-Type', 'text/event-stream')])


def json_response(doc, status=200):
    return FakeUpstream(status, json.dumps(doc).encode(), [('Content-Type', 'application/json')])


class SpendStoreTests(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.log = mock.Mock()
        self.db = self.home / 'thread-spend' / 'attempts.sqlite3'

    def record(self, number, chat=ROOT, parent=None, *attempts):
        thread_spend._record(self.home, f'{number:032x}',
                             {'thread_id': chat, 'parent_thread_id': parent},
                             attempts, self.log)

    def snapshot(self, chat=ROOT):
        return thread_spend.read_snapshot(self.home, chat)

    def test_exact_tree_aggregates_distinct_attempts_and_preserves_zero(self):
        known = (1, 'openrouter', ('test/root', Decimal('0.1')))
        self.record(1, ROOT, ROOT, known, (2, 'openrouter', ('test/root', Decimal('0.2'))))
        self.record(1, ROOT, ROOT, known)
        self.record(2, CHILD, ROOT, (1, 'openrouter', ('test/child', Decimal('0.125'))))
        self.record(3, NESTED, CHILD, (1, 'openrouter', (None, Decimal('0.000000000000001'))),
                    (2, 'openrouter', ('test/free', Decimal(0))))
        self.record(4, NESTED, None, (1, 'bedrock', None), (2, 'openai', None))
        self.record(5, OTHER, None, (1, 'openrouter', ('test/unrelated', Decimal(5))))
        expected = {
            'thread_id': ROOT, 'total_usd': '0.425000000000001',
            'models': [{'model': 'test/root', 'usd': '0.3'},
                       {'model': 'test/child', 'usd': '0.125'},
                       {'model': None, 'usd': '0.000000000000001'},
                       {'model': 'test/free', 'usd': '0'}],
            'reported_calls': 5, 'plan_calls': 1, 'unavailable_calls': 1,
        }
        root = self.snapshot()
        self.assertEqual({key: root[key] for key in expected}, expected)
        self.assertEqual(self.snapshot(CHILD)['reported_calls'], 3)
        self.log.assert_not_called()

    def test_conflicting_parents_exclude_child_from_either_parent(self):
        cost = (1, 'openrouter', ('test/model', Decimal(1)))
        self.record(1, CHILD, ROOT, cost)
        self.record(2, CHILD, OTHER, cost)
        self.assertIsNone(self.snapshot()['total_usd'])
        self.assertIsNone(self.snapshot(OTHER)['total_usd'])
        self.assertEqual(self.snapshot(CHILD)['total_usd'], '2')

    def test_missing_no_charge_and_confirmed_zero_are_distinct(self):
        self.assertIsNone(self.snapshot()['total_usd'])
        with self.assertRaises(ValueError):
            self.snapshot('wrong input')
        self.record(1, ROOT, None)
        thread_spend._record(self.home, 'wrong', {'thread_id': ROOT}, [], self.log)
        thread_spend._record(self.home, None, {'thread_id': ROOT}, [], self.log)
        self.record(2, 'wrong', None, (1, 'openrouter', (None, Decimal(0))))
        self.assertFalse(self.db.exists())
        self.record(3, ROOT, None, (1, 'openai', None))
        self.assertEqual(self.snapshot()['plan_calls'], 1)
        self.assertIsNone(self.snapshot()['total_usd'])
        self.record(4, ROOT, None, (1, 'openrouter', (None, Decimal(0))))
        self.assertEqual(self.snapshot()['total_usd'], '0')

    @mock.patch.object(thread_spend._with_busy_retry, '__defaults__', (200, 0.05))  # the disk can be slow
    def test_concurrent_db_writes_are_durable_and_deduplicated(self):
        def add(n):
            self.record(n, ROOT, None, (1, 'openrouter', ('test/model', Decimal('0.001'))))
        with ThreadPoolExecutor(max_workers=32) as pool:
            list(pool.map(add, range(1, 33)))
        self.assertEqual(self.snapshot()['total_usd'], '0.032')
        self.assertEqual(self.snapshot()['reported_calls'], 32)
        self.log.assert_not_called()

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(add, (1, 2, 3, 4, 1, 2, 3, 4)))
        self.assertEqual(self.snapshot()['reported_calls'], 32)

    def test_record_retries_busy_write_until_lock_released(self):
        self.record(1, ROOT, None, (1, 'openrouter', ('test/model', Decimal('0.01'))))
        held = sqlite3.connect(self.db, timeout=5)
        held.execute('BEGIN IMMEDIATE')
        held.execute(
            "INSERT INTO attempts (request_id, attempt, thread_id, parent_thread_id, model, usd, kind,"
            " route, attempt_model, requested_effort, response_id) VALUES (?, 1, ?, NULL, 'test/model',"
            " '1', 'reported', 'openrouter', NULL, NULL, NULL)",
            ('a' * 32, ROOT))
        done = threading.Event()

        def write():
            self.record(2, ROOT, None, (1, 'openrouter', ('test/model', Decimal('0.02'))))
            done.set()

        worker = threading.Thread(target=write)
        worker.start()
        self.assertTrue(worker.is_alive())
        held.rollback()
        held.close()
        self.assertTrue(done.wait(10))
        worker.join(10)
        self.assertEqual(self.snapshot()['reported_calls'], 2)
        self.log.assert_not_called()

    def test_record_gives_up_after_bounded_busy_retries(self):
        self.record(1, ROOT, None, (1, 'openrouter', ('test/model', Decimal('0.01'))))
        held = sqlite3.connect(self.db, timeout=5)
        held.execute('BEGIN IMMEDIATE')
        held.execute(
            "INSERT INTO attempts (request_id, attempt, thread_id, parent_thread_id, model, usd, kind,"
            " route, attempt_model, requested_effort, response_id) VALUES (?, 1, ?, NULL, 'test/model',"
            " '1', 'reported', 'openrouter', NULL, NULL, NULL)",
            ('b' * 32, ROOT))
        with mock.patch.object(thread_spend.time, 'sleep', lambda _s: None):
            thread_spend._record(self.home, f'{9:032x}', {'thread_id': ROOT},
                                 [(1, 'openrouter', ('test/model', Decimal('0.01')))], self.log)
        held.rollback()
        held.close()
        self.log.assert_called_once_with('thread_spend_write_failed', reason='OperationalError')
        self.assertEqual(self.snapshot()['reported_calls'], 1)

    def test_record_does_not_retry_non_busy_database_errors(self):
        side_effect = sqlite3.OperationalError('no such table: attempts')
        with mock.patch.object(thread_spend, '_database', side_effect=side_effect) as opened:
            self.record(1, ROOT, None, (1, 'openrouter', ('test/model', Decimal('0.01'))))
        self.assertEqual(opened.call_count, 1)
        self.log.assert_called_once_with('thread_spend_write_failed', reason='OperationalError')

    def test_invalid_sqlite_schema_does_not_break_request_and_read_reports_error(self):
        self.db.parent.mkdir(mode=0o700)
        self.db.touch(mode=0o600)
        with sqlite3.connect(self.db) as db:
            db.execute('CREATE TABLE attempts (wrong_column TEXT)')
        db.close()
        self.record(1, ROOT, None, (1, 'openai', None))
        self.log.assert_called_once_with('thread_spend_write_failed', reason='OperationalError')
        with self.assertRaises(sqlite3.OperationalError):
            self.snapshot()

    def test_linked_store_is_refused(self):
        for linked in (self.db.parent, self.db):
            with self.subTest(linked=linked.name), mock.patch.object(
                    Path, 'is_symlink', lambda path: path == linked):
                self.log.reset_mock()
                self.record(1, ROOT, None, (1, 'openai', None))
                self.log.assert_called_once_with('thread_spend_write_failed', reason='PermissionError')
                self.assertFalse(self.db.exists())

    def test_relay_ignores_undispatched_sends_and_untracked_operations(self):
        credentials = SimpleNamespace(home=self.home)
        handler = SimpleNamespace(server=SimpleNamespace(credentials=credentials))
        ledger = SimpleNamespace(operation='/guardian', request_id='a' * 32,
                                 client_threads={'thread_id': ROOT}, evidence=[])
        thread_spend.record_relay(handler, ledger, self.log)
        ledger.operation = '/responses'
        ledger.evidence = [{'phase': 'connect'}]
        thread_spend.record_relay(handler, ledger, self.log)
        thread_spend.record_relay(SimpleNamespace(), ledger, self.log)
        self.assertFalse(self.db.exists())


class SpendObservationTests(unittest.TestCase):
    def test_accepts_only_valid_numeric_responses_cost(self):
        self.assertEqual(request_evidence.response_charge({'usage': {'cost': -0.0},
                                                           'model': CANARY}), (None, Decimal(0)))
        self.assertIsNone(request_evidence.response_charge(None))
        self.assertIsNone(request_evidence.response_charge({'usage': []}))
        self.assertIsNone(request_evidence.response_charge({'status': 'queued', 'usage': {'cost': 1}}))
        for bad in (None, True, '0.02', -1, float('nan'), float('inf'), 10 ** 309):
            with self.subTest(bad=bad):
                self.assertIsNone(request_evidence.response_charge({'usage': {'cost': bad}}))

    def test_only_authoritative_terminal_observations_can_set_charge(self):
        attempt = request_evidence.Attempt(1, 'initial', SimpleNamespace(provider='openrouter'),
                                           {'protocol': provider_defs.RESPONSES}, 1)
        notes = {'attempt_evidence': attempt}
        payload = {'usage': {'cost': 0.1}, 'model': SERVED}
        request_evidence.response_event(notes, {'type': 'response.created', 'response': payload})
        self.assertIsNone(attempt.charge)
        request_evidence.observe(notes, payload, 'response.completed.response')
        request_evidence.observe(notes, payload, 'response.completed.response')
        self.assertEqual(attempt.charge, (SERVED, Decimal('0.1')))
        request_evidence.observe(notes, {'usage': {'cost': 0.2}}, 'response.completed.response')
        request_evidence.observe(notes, payload, 'response.completed.response')
        self.assertIsNone(attempt.charge)
        self.assertNotIn('charge', attempt)
        messages = request_evidence.Attempt(1, 'initial', SimpleNamespace(provider='openrouter'),
                                            {'protocol': provider_defs.MESSAGES}, 1)
        request_evidence.observe({'attempt_evidence': messages}, payload, 'response')
        self.assertIsNone(messages.charge)


class SpendRouterTests(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        credentials = StubCredentials()
        credentials.home = self.home
        self.finished = threading.Event()
        finished = self.finished

        class CompletionHandler(router.Handler):
            def do_POST(self):
                try:
                    super().do_POST()
                finally:
                    finished.set()

        state = test_state(auth_file(self))
        state['openai_models'].append('gpt-6-luna')
        self.server = start_server(state, credentials)
        self.server.RequestHandlerClass = CompletionHandler
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def turn(self, path='/responses', *, model=MODEL, chat=ROOT, parent=None, stream=True, tail=(), effort=None):
        self.finished.clear()
        headers = {'thread-id': chat}
        if parent is not None:
            headers['x-codex-parent-thread-id'] = parent
        payload = {'model': model, 'stream': stream, 'tools': [],
                   'input': [{'type': 'message', 'role': 'user', 'content': CANARY}, *tail]}
        if effort is not None:
            payload['reasoning'] = {'effort': effort}
        response = post(self.server.server_port, '/test-token' + path, payload, headers)
        wire = response.read()
        response.close()
        self.assertTrue(self.finished.wait(3))
        return response.status, wire

    def snapshot(self, chat=ROOT):
        return thread_spend.read_snapshot(self.home, chat)

    def test_stream_retry_keeps_original_and_served_model_spend(self):
        first = event('response.created', 'test/first') + event(
            'response.failed', 'test/first', status='failed', error={'code': 'server_error'},
            usage={'cost': 0.01})
        second = event('response.created') + event(
            'response.completed', status='completed', usage={'cost': 0.03})
        replies = iter((frame_response(first), frame_response(second)))
        sends = install_fake(self, lambda: next(replies))
        self.assertEqual(self.turn(chat=CHILD, parent=ROOT)[0], 200)
        self.assertEqual(len(sends), 2)
        self.assertEqual(self.snapshot()['models'], [
            {'model': SERVED, 'usd': '0.03'}, {'model': 'test/first', 'usd': '0.01'},
        ])
        self.assertEqual(self.snapshot()['reported_calls'], 2)
        db = self.home / 'thread-spend' / 'attempts.sqlite3'
        self.assertNotIn(CANARY.encode(), db.read_bytes())

    def test_mixed_routes_models_and_efforts_follow_reported_charges(self):
        reasoner, second = 'xiaomi/mimo-v2.6-flash', 'test/second-model'
        replies = [
            json_response({'model': SERVED, 'output': [], 'usage': {'cost': 0}}),
            json_response({'model': 'gpt-6-luna', 'output': [],
                           'usage': {'cost': 124, 'input_tokens': 100_000, 'output_tokens': 20_000}}),
            json_response({'model': reasoner, 'output': [], 'usage': {'input_tokens': 10}}),
        ]
        replies += [json_response({'model': served, 'output': [], 'reasoning': {'effort': 'low'},
                                   'usage': {'input_tokens': 10, 'cost': cost}})
                    for served, cost in ((SERVED, 0.01), (SERVED, 0.02), (SERVED, 0.04), (second, 0.03))]
        responses = iter(replies)
        install_fake(self, lambda: next(responses))
        self.assertEqual(self.turn(model=MODEL, stream=False)[0], 200)
        self.assertEqual(self.snapshot()['total_usd'], '0')
        for thread, parent, model, effort in (
                (OTHER, ROOT, 'gpt-6-luna', None), (CHILD, ROOT, reasoner, None),
                (ROOT, None, reasoner, 'medium'), (CHILD, ROOT, reasoner, 'high'),
                (NESTED, CHILD, reasoner, 'xhigh'), (ROOT, None, MODEL, None)):
            self.assertEqual(self.turn(chat=thread, parent=parent, model=model, effort=effort, stream=False)[0], 200)
        root = self.snapshot()
        self.assertEqual(root['total_usd'], '0.1')
        self.assertEqual(root['models'], [{'model': SERVED, 'usd': '0.07'}, {'model': second, 'usd': '0.03'}])
        self.assertEqual([root[key] for key in ('reported_calls', 'plan_calls', 'unavailable_calls')], [5, 1, 1])
        self.assertIsNone(root['human_prompt_count'])
        for effort, usd in (('medium', '0.01'), ('high', '0.02'), ('xhigh', '0.04')):
            self.assertIn({'model': SERVED, 'effort': effort, 'usd': usd, 'calls': 1}, root['efforts'])

        def routed(route, model, reported, plan, missing, usd):
            return dict(route=route, model=model, calls=reported + plan + missing, reported_calls=reported,
                        plan_calls=plan, unavailable_calls=missing, usd=usd)

        self.assertEqual((root['subscription_usd'], root['full_usd']), ('0.02', '0.12'))
        plan = dict(routed('openai', 'gpt-6-luna', 0, 1, 0, None), subscription_usd='0.02')
        self.assertEqual(root['routed_attempts'], [plan, routed('openrouter', MODEL, 2, 0, 0, '0.03'),
                                                  routed('openrouter', reasoner, 3, 0, 1, '0.07')])
        self.assertEqual(self.snapshot(CHILD)['total_usd'], '0.06')
        self.assertEqual(self.snapshot(NESTED)['total_usd'], '0.04')
        child, nested, plan_agent = root['subagents']
        for direct, chat, usd, effort, missing in (
                (child, CHILD, '0.02', 'high', 1), (nested, NESTED, '0.04', 'xhigh', 0)):
            self.assertEqual(direct, dict(thread_id=chat, total_usd=usd, models=[dict(model=SERVED, usd=usd)],
                                          efforts=[dict(model=SERVED, effort=effort, usd=usd, calls=1)],
                                          reported_calls=1, plan_calls=0, unavailable_calls=missing,
                                          routed_attempts=[routed('openrouter', reasoner, 1, 0, missing, usd)]))
        self.assertEqual(plan_agent, dict(thread_id=OTHER, total_usd=None, models=[], efforts=[], reported_calls=0,
                                          plan_calls=1, unavailable_calls=0, routed_attempts=[plan],
                                          subscription_usd='0.02', full_usd='0.02'))

    def test_both_compaction_entry_points_report_paid_summary_retries(self):
        summary_model = compaction_summary.SUMMARY_MODEL_SLUGS[0]
        truncated = {'model': summary_model, 'status': 'incomplete',
                     'incomplete_details': {'reason': 'max_output_tokens'},
                     'output': [], 'usage': {'cost': 0.01}}
        completed = {'model': summary_model, 'status': 'completed',
                     'output': [{'type': 'output_text', 'text': 'summary'}], 'usage': {'cost': 0.02}}
        replies = iter(json_response(doc) for _ in range(2) for doc in (truncated, completed))
        sends = install_fake(self, lambda: next(replies))
        with mock.patch.object(providers.ExternalResponsesProvider, '_summary_snapshot', return_value={}), \
                mock.patch.object(providers.ExternalResponsesProvider, '_jev_enabled', return_value=False):
            self.assertEqual(self.turn('/responses/compact', stream=False)[0], 200)
            self.assertEqual(self.turn(tail=({'type': 'compaction_trigger'},))[0], 200)
        self.assertEqual(len(sends), 4)
        self.assertEqual(self.snapshot()['reported_calls'], 4)
        self.assertEqual(self.snapshot()['models'], [{'model': summary_model, 'usd': '0.06'}])

    def test_write_failure_does_not_change_upstream_response(self):
        doc = {'model': SERVED, 'output': [], 'usage': {'cost': 1}}
        install_fake(self, lambda: json_response(doc))
        with mock.patch.object(thread_spend, '_database', side_effect=OSError(CANARY)), \
                mock.patch.object(router, 'log_event') as log:
            status, wire = self.turn(stream=False)
        self.assertEqual((status, json.loads(wire)), (200, doc))
        log.assert_any_call('thread_spend_write_failed', reason='OSError')
        self.assertNotIn(CANARY, str(log.call_args_list))
