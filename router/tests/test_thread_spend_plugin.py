"""Verify the native Chat spend MCP contract and Router marketplace binding."""
from contextlib import closing
from decimal import Decimal
import importlib.util
import io
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ai_router import thread_spend, winacl
from tests.loading import load

ROUTER = Path(__file__).resolve().parents[1]
PLUGIN = ROUTER.parent / 'plugins/development/scg-chat-spend'
SPEC = importlib.util.spec_from_file_location('chat_spend_server', PLUGIN / 'server.py')
server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(server)
A = '00000000-0000-4000-8000-000000000001'
B = '00000000-0000-4000-8000-000000000002'


def call(method, params=None):
    return {'id': 1, 'jsonrpc': '2.0', 'method': method, 'params': {} if params is None else params}


def snapshot(chat, amount):
    return {'thread_id': chat, 'total_usd': amount, 'models': [{'model': 'Example', 'usd': amount}],
            'reported_calls': 1, 'plan_calls': 0, 'unavailable_calls': 0}


class ChatSpendProtocol(unittest.TestCase):
    def test_catalogue_and_embedded_resource(self):
        for requested, expected in [('2025-06-18', '2025-06-18'), ('2025-11-25', '2025-11-25'),
                                    ('unknown', '2025-11-25'), ([], '2025-11-25')]:
            result = server.reply(call('initialize', {'protocolVersion': requested}), None)['result']
            self.assertEqual(result['protocolVersion'], expected)
        tools = server.reply(call('tools/list'), None)['result']['tools']
        self.assertEqual([tool['name'] for tool in tools], ['open_chat_spend', 'refresh_chat_spend'])
        for tool in tools:
            self.assertEqual(tool['_meta']['ui']['visibility'], ['app'])
            self.assertFalse(tool['inputSchema']['additionalProperties'])
            self.assertTrue(tool['annotations']['readOnlyHint'])
        self.assertEqual(tools[0]['_meta']['openai/ui']['entrypoints'], [{'type': 'thread'}])
        self.assertNotIn('openai/ui', tools[1]['_meta'])
        uri = tools[0]['_meta']['ui']['resourceUri']
        resource = server.reply(call('resources/read', {'uri': uri}), None)['result']['contents'][0]
        self.assertEqual(resource['mimeType'], 'text/html;profile=mcp-app')
        self.assertIn('connect(window, document, makeView(document))', resource['text'])
        self.assertNotIn('snapshot.json', resource['text'])
        self.assertEqual(server.reply(call('resources/list'), None)['result']['resources'][0]['uri'], uri)
        self.assertEqual(server.reply(call('resources/templates/list'), None)['result'], {'resourceTemplates': []})
        self.assertEqual(server.reply(call('ping'), None)['result'], {})

    def test_per_request_scope_and_ui_only_payload(self):
        data = {A: snapshot(A, '0.18'), B: snapshot(B, '0.42')}
        for name, meta, expected in [('open_chat_spend', {'threadId': A}, '0.18'),
                                     ('refresh_chat_spend', {'threadId': B, 'thread_id': B}, '0.42'),
                                     ('refresh_chat_spend', {'thread_id': A}, '0.18')]:
            result = server.reply(call('tools/call', {'name': name, '_meta': meta}), data.__getitem__)['result']
            self.assertEqual(result['content'], [])
            self.assertNotIn('structuredContent', result)
            self.assertEqual(result['_meta']['chatSpend']['snapshot']['total_usd'], expected)
        data[A] = snapshot(A, '0.19')
        self.assertEqual(server.app_result({'_meta': {'threadId': A}}, data.__getitem__)
                         ['_meta']['chatSpend']['snapshot']['total_usd'], '0.19')

    def test_embedded_panel_ends_with_methodology_and_official_sources(self):
        resource = server.reply(call('resources/read', {'uri': server.URI}), None)['result']['contents'][0]
        html = resource['text']
        _, methodology = html.split('<div id="methodology"', 1)
        footer, after = methodology.split('</section>', 1)
        self.assertIn('role="tablist"', html)
        self.assertIn('How totals work', footer)
        self.assertIn('Divide only reported OpenRouter USD', footer)
        self.assertIn('Human prompts cannot be counted from calls', footer)
        for url in ('https://openrouter.ai/docs/api/api-reference/responses/create-responses',
                    'https://openrouter.ai/docs/api/api-reference/generations/get-generation',
                    'https://developers.openai.com/api/docs/pricing',
                    'https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan'):
            self.assertIn(f'href="{url}"', footer)
        self.assertTrue(after.lstrip().startswith('</main>'))

    def test_missing_invalid_and_conflicting_metadata_never_read(self):
        def no_read(chat):
            self.fail('read attempted without a verified chat selector')

        for meta in [None, {}, [], {'threadId': 3}, {'threadId': 'invalid'}, {'threadId': A, 'thread_id': B}]:
            self.assertEqual(server.app_result({'_meta': meta}, no_read)['_meta']['chatSpend'],
                             {'status': 'unavailable'})
        for message, code in [(call('ping', []), -32602), (call('unknown'), -32601),
                              (call('resources/read', {'uri': 'wrong'}), -32601),
                              (call('tools/call', {'name': 'refresh_chat_spend', 'arguments': {'id': B}}), -32602)]:
            self.assertEqual(server.reply(message, no_read)['error']['code'], code)

    def test_reader_failure_or_wrong_chat_returns_no_amount(self):
        def broken(chat):
            raise sqlite3.OperationalError('private detail')

        for reader in (broken, lambda chat: snapshot(B, '0.55')):
            self.assertEqual(server.app_result({'_meta': {'threadId': A}}, reader),
                             {'content': [], '_meta': {'chatSpend': {'status': 'read_failed'}}})

    def test_stdio_ignores_notifications_and_invalid_json(self):
        sent = io.StringIO('\n'.join(['not-json', '[]', '{}', json.dumps(call('ping'))]))
        received = io.StringIO()
        with patch.object(server.sys, 'stdin', sent), patch.object(server.sys, 'stdout', received):
            runpy.run_path(str(PLUGIN / 'server.py'), run_name='__main__')
        self.assertEqual(json.loads(received.getvalue()), {'id': 1, 'jsonrpc': '2.0', 'result': {}})


class RouterBridge(unittest.TestCase):
    def test_legacy_spend_remains_visible_before_and_after_the_next_write(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            path = home / 'thread-spend' / 'attempts.sqlite3'
            path.parent.mkdir(mode=0o700)
            path.touch(mode=0o600)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("""
                    CREATE TABLE attempts (
                        request_id TEXT NOT NULL, attempt INTEGER NOT NULL, thread_id TEXT NOT NULL,
                        parent_thread_id TEXT, model TEXT, usd TEXT,
                        kind TEXT NOT NULL CHECK (kind IN ('reported', 'plan', 'unavailable')),
                        PRIMARY KEY (request_id, attempt)
                    )
                """)
                db.executemany('INSERT INTO attempts VALUES (?, 1, ?, NULL, ?, ?, ?)', [
                    ('a' * 32, A, 'test/legacy', '0.01', 'reported'),
                    ('b' * 32, A, None, None, 'unavailable'),
                ])

            def read():
                result = server.app_result({'_meta': {'threadId': A}},
                                           lambda chat: thread_spend.read_snapshot(home, chat))
                return result['_meta']['chatSpend']['snapshot']

            old = read()
            self.assertEqual(old['total_usd'], '0.01')
            self.assertEqual(old['efforts'], [dict(model='test/legacy', effort=None, usd='0.01', calls=1)])
            self.assertEqual([row['route'] for row in old['routed_attempts']], [None, 'openrouter'])
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(len(db.execute('PRAGMA table_info(attempts)').fetchall()), 7)
            log = Mock()
            thread_spend._record(home, 'c' * 32, {'thread_id': A},
                                 [(1, 'openrouter', ('test/current', Decimal('0.02')), 'test/requested', 'high')],
                                 log)
            log.assert_not_called()
            current = read()
            self.assertEqual(current['total_usd'], '0.03')
            self.assertEqual(current['unavailable_calls'], 1)
            self.assertEqual(current['efforts'], [
                dict(model='test/current', effort='high', usd='0.02', calls=1), *old['efforts'],
            ])
            self.assertEqual(current['routed_attempts'][:-1], old['routed_attempts'])
            self.assertEqual(current['routed_attempts'][-1]['model'], 'test/requested')

    def test_active_release_is_validated_and_reader_is_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            release = home / 'releases/1.5.0.2'
            package = release / 'ai_router'
            package.mkdir(parents=True)
            pointer = home / 'current'
            pointer.write_text('../outside', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Invalid Router version'):
                server.router_reader(home)
            pointer.write_text('1.5.0.2', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'compatible Router'):
                server.router_reader(home)
            (package / 'thread_spend.py').touch()
            with patch.object(winacl, 'require_owner_only') as private:
                read = server.reader_for(home)
                self.assertEqual(read(A)['thread_id'], A)
                self.assertEqual(read(B)['thread_id'], B)
                private.assert_called_once_with(home)
            outside = home / 'outside'
            outside.mkdir()
            pointer.unlink()
            try:
                pointer.symlink_to(outside, target_is_directory=True)
            except OSError:
                # Normal Windows accounts may not have permission to create a symlink.
                original = Path.resolve
                with patch.object(Path, 'is_symlink', lambda self: self == pointer), patch.object(
                    Path, 'resolve', lambda self, **kwargs: outside if self == pointer else original(self, **kwargs),
                ):
                    with self.assertRaisesRegex(ValueError, 'compatible Router'):
                        server.router_reader(home)
            else:
                with self.assertRaisesRegex(ValueError, 'compatible Router'):
                    server.router_reader(home)

    def test_marketplace_binds_absolute_runtime_only_in_delivery_copy(self):
        skills = load(ROUTER / 'packaging/agent_skills.py', 'spend_agent_skills')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'runtime-w').mkdir()
            (root / 'runtime-w/pythonw.exe').touch()
            (root / 'runtime-w/python.exe').touch()
            (root / 'runtime-ex').mkdir()
            (root / 'Example Python').mkdir()
            (root / 'Example Python/python3.14').touch()
            for runtime in (root / 'runtime-w/pythonw.exe', root / 'Example Python/python3.14'):
                target = root / runtime.name / 'marketplace'
                router_home = Path('Example Router')
                skills.write_marketplace(target, PLUGIN.parent, router_home=router_home, python=runtime)
                installed = target / 'plugins/scg-chat-spend/codex-mcp.json'
                value = json.loads(installed.read_text())['mcpServers']['scg_chat_spend']
                expected = runtime.with_name('python.exe') if runtime.name == 'pythonw.exe' else runtime
                self.assertEqual(value['command'], str(expected))
                self.assertEqual(value['env'], {'ROUTER_HOME': str(Path.cwd() / router_home)})
                self.assertEqual(value['cwd'], '.')
            self.assertNotIn('ROUTER_HOME', (PLUGIN / 'codex-mcp.json').read_text())
    def test_bind_refuses_bare_or_missing_interpreter(self):
        skills = load(ROUTER / 'packaging/agent_skills.py', 'spend_agent_skills')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for bad in ('python3.14', root / 'missing/python.exe', None, ''):
                with self.assertRaisesRegex(ValueError, 'absolute existing Python'):
                    skills.write_marketplace(root / 'marketplace', PLUGIN.parent, router_home=root, python=bad)


    def test_codex_manifest_declares_tab_interface(self):
        import json as _json
        manifest = _json.loads((PLUGIN / '.codex-plugin/plugin.json').read_text())
        iface = manifest.get('interface') or {}
        self.assertEqual(iface.get('displayName'), 'Chat spend')
        self.assertIn('observed model spend', iface.get('shortDescription', ''))
        self.assertIn('requested effort', iface.get('longDescription', ''))
        self.assertIn('linked subagents', iface.get('longDescription', ''))
        self.assertIn('methodology and sources', iface.get('longDescription', ''))
        self.assertEqual(iface.get('category'), 'Productivity')
        self.assertEqual(iface.get('developerName'), 'Software Combined')
        self.assertTrue(iface.get('defaultPrompt'))

    def test_generated_config_launches_the_stdio_server(self):
        skills = load(ROUTER / 'packaging/agent_skills.py', 'spend_agent_skills')
        with tempfile.TemporaryDirectory(prefix='chat spend ') as temp:
            root = Path(temp)
            marketplace = root / 'marketplace'
            skills.write_marketplace(marketplace, PLUGIN.parent, router_home=root, python=sys.executable)
            installed = marketplace / 'plugins/scg-chat-spend'
            config = installed / 'codex-mcp.json'
            value = json.loads(config.read_text())['mcpServers']['scg_chat_spend']
            request = call('initialize', {'protocolVersion': '2025-06-18'})
            result = subprocess.run([value['command'], *value['args']],
                                    cwd=installed / value['cwd'], env={**os.environ, **value['env']},
                                    input=json.dumps(request) + '\n', capture_output=True, text=True, timeout=8)
            self.assertEqual(result.returncode, 0, result.stderr)
            reply = json.loads(result.stdout)['result']
            self.assertEqual(reply['serverInfo']['name'], 'scg-chat-spend')
            self.assertEqual(reply['protocolVersion'], '2025-06-18')


NODE = shutil.which('node')


@unittest.skipUnless(NODE, 'native Chat spend UI tests require Node')
class ChatSpendUiTests(unittest.TestCase):
    def test_native_panel_and_bridge_cover_all_branches(self):
        args = [NODE, '--test', '--experimental-test-coverage',
                '--test-coverage-include=../plugins/development/scg-chat-spend/panel.mjs',
                '--test-coverage-lines=100', '--test-coverage-branches=100', '--test-coverage-functions=100',
                str(Path(__file__).with_name('thread_spend_plugin.test.mjs'))]
        result = subprocess.run(args, cwd=ROUTER, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r'\bpanel\.mjs\s+\|', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
