"""Offline HTTP and CLI contracts for the Codex thread spend viewer."""
from contextlib import closing, redirect_stderr, redirect_stdout
import http.client
import io
import json
import os
from pathlib import Path
import runpy
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from ai_router import thread_spend_view as view

THREAD = '00000000-0000-4000-8000-000000000001'
OTHER_THREAD = '00000000-0000-4000-8000-000000000002'


class ViewHttpTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.assets = Path(directory)
        for name, _ in view.ASSETS.values():
            (self.assets / name).write_bytes(name.encode())
        self.data = {
            'thread_id': THREAD,
            'total_usd': '0.03',
            'models': [{'model': 'example/model', 'usd': '0.03', 'identity': 'private-id'}],
            'reported_calls': 1,
            'plan_calls': 0,
            'unavailable_calls': 0,
            'prompt': 'private text',
        }
        self.server = self.enterContext(view.SpendViewServer(lambda: self.data, asset_root=self.assets))
        self.worker = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.01})
        self.worker.start()
        self.addCleanup(self.worker.join, 3)
        self.addCleanup(self.server.shutdown)
        self.path = urlsplit(self.server.url).path

    def _request(self, target, *, hosts=None, method='GET'):
        with closing(http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)) as conn:
            conn.putrequest(method, target, skip_host=True)
            for host in [self.server.host] if hosts is None else hosts:
                conn.putheader('Host', host)
            conn.endheaders()
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()

    def _assert_private_headers(self, headers):
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(headers['Referrer-Policy'], 'no-referrer')
        self.assertEqual(headers['Cross-Origin-Resource-Policy'], 'same-origin')
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        self.assertIn("frame-ancestors 'none'", headers['Content-Security-Policy'])
        self.assertNotIn('Access-Control-Allow-Origin', headers)

    def test_serves_only_public_assets(self):
        self.assertEqual(self.server.server_address, ('127.0.0.1', self.server.server_port))
        self.assertRegex(self.path, r'^/[A-Za-z0-9_-]{32}/$')
        self.assertNotIn(THREAD, self.server.url)
        for suffix, (name, mime) in view.ASSETS.items():
            with self.subTest(asset=name):
                status, headers, body = self._request(self.path + suffix)
                self.assertEqual((status, body), (200, name.encode()))
                self.assertEqual(headers['Content-Type'], mime)
                self._assert_private_headers(headers)

    def test_snapshot_refresh_and_redaction(self):
        target = self.path + 'snapshot.json'
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            status, headers, body = self._request(target)
        self.assertEqual(stderr.getvalue(), '')
        self.assertEqual(status, 200)
        self.assertEqual(headers['Content-Type'], 'application/json; charset=utf-8')
        self._assert_private_headers(headers)
        self.assertEqual(json.loads(body), {
            'thread_id': THREAD,
            'total_usd': '0.03',
            'models': [{'model': 'example/model', 'usd': '0.03'}],
            'reported_calls': 1,
            'plan_calls': 0,
            'unavailable_calls': 0,
        })
        self.data['total_usd'] = None
        self.assertIsNone(json.loads(self._request(target)[2])['total_usd'])

    def test_demo_is_explicit(self):
        self.server.demo = True
        self.server.snapshot = view._demo_snapshot
        data = json.loads(self._request(self.path + 'snapshot.json')[2])
        self.assertTrue(data['demo'])
        self.assertEqual(len(data['models']), 2)
        self.assertNotEqual(data['thread_id'], THREAD)

    def test_rejects_other_hosts_and_request_paths(self):
        for hosts in ([], ['example.invalid'], ['localhost'], [self.server.host, self.server.host]):
            with self.subTest(hosts=hosts):
                status, headers, body = self._request(self.path, hosts=hosts)
                self.assertEqual((status, body), (404, b'Not found.\n'))
                self._assert_private_headers(headers)
        targets = ('/', '/unrelated/snapshot.json', '/' + self.path, self.server.url,
                   self.path + 'index.html', self.path + '../snapshot.json', self.path + '%61pp.mjs',
                   self.path + 'snapshot.json?thread=' + OTHER_THREAD)
        for target in targets:
            with self.subTest(target=target):
                self.assertEqual(self._request(target)[0], 404)
        self.assertEqual(self._request(self.path + 'snapshot.json', method='POST')[0], 501)

    def test_unavailable_assets_and_snapshot_do_not_disclose_details(self):
        (self.assets / 'style.css').unlink()
        style = self._request(self.path + 'style.css')
        self.assertEqual(style[0], 503)
        self._assert_private_headers(style[1])
        with patch.object(self.server, 'snapshot', side_effect=sqlite3.OperationalError('private error')):
            status, headers, body = self._request(self.path + 'snapshot.json')
        self.assertEqual((status, body), (503, b'Spend data unavailable.\n'))
        self._assert_private_headers(headers)

    def test_unhandled_request_exception_is_not_logged(self):
        stderr = io.StringIO()
        with patch.object(self.server, 'snapshot', side_effect=RuntimeError(self.server.url)):
            with redirect_stderr(stderr), self.assertRaises(http.client.RemoteDisconnected):
                self._request(self.path + 'snapshot.json')
        self.assertEqual(stderr.getvalue(), '')


class CliTests(unittest.TestCase):
    def test_uuid_deep_link_and_environment(self):
        home = Path('synthetic-router-home')
        cases = ((['--thread', THREAD], THREAD), (['--thread', 'codex://threads/' + THREAD], THREAD),
                 ([], OTHER_THREAD))
        for args, expected in cases:
            with self.subTest(args=args), patch.dict(os.environ, {'CODEX_THREAD_ID': OTHER_THREAD}):
                self._assert_startup(args, home, expected)

    def _assert_startup(self, args, home, expected):
        stdout = io.StringIO()
        with (patch.object(view, 'read_snapshot', side_effect=lambda directory, thread: (directory, thread)),
              patch.object(view, 'default_home', return_value=home),
              patch.object(view.SpendViewServer, 'serve_forever', autospec=True) as serve,
              redirect_stdout(stdout)):
            view.main(args)
        server = serve.call_args.args[0]
        self.assertEqual(server.snapshot(), (home, expected))
        self.assertEqual(stdout.getvalue(), server.url + '\n')

    def test_bad_explicit_selection_and_missing_or_invalid_env_fail_closed(self):
        bad_links = ('https://threads/' + THREAD, 'codex://threads/' + THREAD + '?x=1',
                     'codex://threads/' + THREAD + '#frag', 'codex://threads@other/' + THREAD,
                     'codex://threads/new', 'codex://threads/' + THREAD + '/')
        with patch.dict(os.environ, {'CODEX_THREAD_ID': THREAD}):
            for link in bad_links:
                with self.subTest(link=link):
                    self._assert_bad_args(['--thread', link], 'pass --thread')
            self._assert_bad_args(['--thread', THREAD, '--demo'], 'not allowed')
        with patch.dict(os.environ, {}, clear=True):
            self._assert_bad_args([], 'pass --thread')
        with patch.dict(os.environ, {'CODEX_THREAD_ID': 'codex://threads/' + THREAD}):
            self._assert_bad_args([], 'pass --thread')

    def _assert_bad_args(self, args, expected):
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as exit_context:
            view.main(args)
        self.assertEqual(exit_context.exception.code, 2)
        self.assertIn(expected, stderr.getvalue())

    def test_demo_module_launch_and_keyboard_interrupt(self):
        stdout = io.StringIO()
        with patch.dict(sys.modules), patch.object(sys, 'argv', ['thread-spend-view', '--demo']):
            del sys.modules['ai_router.thread_spend_view']
            with patch.object(view.ThreadingHTTPServer, 'serve_forever', autospec=True,
                              side_effect=KeyboardInterrupt) as serve:
                with redirect_stdout(stdout):
                    runpy.run_module('ai_router.thread_spend_view', run_name='__main__')
        server = serve.call_args.args[0]
        self.assertTrue(server.demo)
        self.assertEqual(server.snapshot(), view._demo_snapshot())
        self.assertEqual(stdout.getvalue(), server.url + '\n')

    def test_bind_failure_has_generic_diagnostic(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(view, 'SpendViewServer', side_effect=OSError('private path')):
            with redirect_stdout(stdout), redirect_stderr(stderr), self.assertRaises(SystemExit) as exit_context:
                view.main(['--demo'])
        self.assertEqual(exit_context.exception.code, 1)
        self.assertEqual(stdout.getvalue(), '')
        self.assertEqual(stderr.getvalue(), 'Could not start the local spend viewer.\n')
