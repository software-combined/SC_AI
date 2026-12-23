"""Offline regression checks for desktop refresh, package plans and plugin work."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import Mock, patch

from tests.test_native_setup import module


class DesktopUpdateTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, CODEX_HOME=str(self.home)))

    def test_tray_tracks_service_even_during_updates_and_key_setup(self):
        for build in (module('desktop_pages').tray, module('desktop_model').menu):
            facts = dict(service_state='running', status='Key needed', clients=[])
            self.assertTrue(build(facts, busy='Updating…')['running'])
            facts.update(service_state='stopped', status='Running')
            self.assertFalse(build(facts)['running'])

    def test_visiting_harnesses_schedules_one_background_check_each_time(self):
        session = module('desktop_session')
        window = Mock(refresh_harnesses=False)
        with patch.dict(sys.modules, tkinter=Mock()):
            navigate = session.load('desktop_window').Window.navigate
        state = dict(show=None, window=window, facts={}, checked_update=None, busy=None, job=None)
        for page, due in [('Harnesses', 0), ('Providers', 30), ('Harnesses', 0)]:
            state['next_check'] = 30
            navigate(window, page)
            session.tick(state, self.home / 'request', None)
            self.assertEqual(state['next_check'], due)
            state['next_check'] = 30
            session.tick(state, self.home / 'request', None)
            self.assertEqual(state['next_check'], 30)
        state['job'] = Mock()
        navigate(window, 'Harnesses')
        session.tick(state, self.home / 'request', None)
        self.assertEqual(state['next_check'], 30)
        window.send.assert_not_called()

    def test_manual_desktop_update_drops_inherited_scheduler_origin(self):
        control = module('desktop_control')
        run = Mock(return_value=subprocess.CompletedProcess([], 0, stdout='updated'))
        with patch.dict(os.environ, ROUTER_UPDATE_ORIGIN='control'):
            control._installer(self.home, ['--update'], run)
            self.assertNotIn('ROUTER_UPDATE_ORIGIN', run.call_args.kwargs['env'])
            self.assertEqual(os.environ['ROUTER_UPDATE_ORIGIN'], 'control')

    def test_package_versions_health_and_cancelled_repair(self):
        setup = module('native_setup')
        service = setup.load('service')
        (self.home / 'releases/1.7.4').mkdir(parents=True)
        (self.home / 'current').write_text('1.7.4')
        state = dict(port=1234, token='synthetic')
        dialog = Mock()

        def plan(target):
            return setup._completion.package_plan(self.home, state, target, dialog)

        with patch.object(service, 'health', return_value=dict(version='1.7.4')) as health:
            self.assertIsNone(plan('1.7.3'))
            health.assert_not_called()
            flags, progress = plan('1.7.5')
            self.assertEqual(flags, ['--install-package'])
            self.assertIn('from 1.7.4 to 1.7.5', progress['text'])
            self.assertIn('running', progress['text'])
            self.assertIn('Checking', plan('1.7.4')[1]['text'])
            health.return_value = None
            dialog.confirm_result.return_value = False
            self.assertIsNone(plan('1.7.4'))
            dialog.confirm_result.return_value = True
            self.assertIn('--repair', plan('1.7.4')[0])

    def test_local_codex_registration_updates_only_changed_enabled_plugins(self):
        skills = module('agent_skills')
        root = self.home / 'marketplace'
        names = ['unchanged', 'changed', 'disabled']
        config = ['[marketplaces.local]', 'source_type = "local"', 'source = ' + json.dumps(str(root))]
        for name in names:
            source = root / 'plugins' / name
            (source / '.codex-plugin').mkdir(parents=True)
            (source / '.codex-plugin/plugin.json').write_text('{"version":"1.2.3"}')
            (source / 'binding').write_text('old')
            shutil.copytree(source, self.home / 'plugins/cache/local' / name / '1.2.3')
            config.extend([f'[plugins."{name}@local"]', 'enabled = ' + str(name != 'disabled').lower()])
        (self.home / 'config.toml').write_text('\n'.join(config), encoding='utf-8')
        run = Mock(return_value=Mock(returncode=0))
        def register():
            return skills.register('codex', root, names, run, which=Mock(return_value='codex'), marketplace='local')
        self.assertEqual(register()[1], 0)
        run.assert_not_called()
        for name in names[1:]:
            (root / 'plugins' / name / 'binding').write_text('new')
        self.assertEqual(register()[1], 0)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0], ['codex', 'plugin', 'add', 'changed@local'])

    def test_chat_spend_runtime_refresh_preserves_the_running_plugin(self):
        skills = module('agent_skills')
        name, market = 'scg-chat-spend', skills.MARKETPLACE
        root = self.home / 'marketplace'
        src = root / 'plugins' / name
        cache = self.home / 'plugins/cache' / market / name / '0.1.4'
        (src / '.codex-plugin').mkdir(parents=True)
        (src / '.codex-plugin/plugin.json').write_text('{"version":"0.1.4"}')
        (src / 'codex-mcp.json').write_text('{"mcpServers":{"scg_chat_spend":{}}}')
        (src / 'server.py').write_bytes(b'original\r\n')
        (self.home / 'old-python').touch()
        skills.chat_spend_binding.bind(src, self.home, str(self.home / 'old-python'))
        shutil.copytree(src, cache)
        (cache / 'server.py').write_bytes(b'original\n')
        (self.home / 'config.toml').write_text(
            f'[marketplaces."{market}"]\nsource_type="local"\nsource={json.dumps(str(root))}\n'
            f'[plugins."{name}@{market}"]\nenabled=true\n')
        self.assertEqual(skills.plugin_refresh.pending(root, [name], market), [])
        skills.chat_spend_binding.bind(src, self.home, sys.executable)
        run = Mock(return_value=Mock(returncode=0))
        with (cache / 'server.py').open() as active:
            skills.register('codex', root, [name], run, marketplace=market)
            self.assertEqual(run.call_count, 0)
            self.assertEqual(active.read(), 'original\n')
        self.assertEqual((cache / 'codex-mcp.json').read_bytes(), (src / 'codex-mcp.json').read_bytes())
        # An unknown sibling triggers CLI discovery without reinstalling the live server.
        listing = {'installed': [{'pluginId': f'{name}@{market}', 'enabled': True}]}
        run.return_value = subprocess.CompletedProcess([], 0, stdout=json.dumps(listing))
        skills.register('codex', root, [name, 'new'], run, which=Mock(return_value='codex'), marketplace=market)
        added = [call.args[0][-1] for call in run.call_args_list if call.args[0][1:3] == ['plugin', 'add']]
        self.assertEqual(added, [f'new@{market}'])
        # Unrelated edits must go through the normal client-owned installation path.
        binding = cache / 'codex-mcp.json'
        custom = json.loads(binding.read_text())
        custom['mcpServers']['scg_chat_spend']['args'] = ['custom']
        binding.write_text(json.dumps(custom))
        self.assertEqual(skills.plugin_refresh.pending(root, [name], market), [name])
        self.assertEqual(json.loads(binding.read_text()), custom)
        shutil.copyfile(src / binding.name, binding)
        (src / 'server.py').write_text('new release')
        self.assertEqual(skills.plugin_refresh.pending(root, [name], market), [name])

    def test_slow_plugin_defers_only_its_own_marketplace(self):
        skills = module('agent_skills')
        ok = subprocess.CompletedProcess([], 0, stdout='[]')
        runner = Mock(side_effect=[ok, ok, subprocess.TimeoutExpired('claude', 20), ok, ok])
        run = skills.plugin_refresh.bounded(runner)
        def register(market, names):
            return skills.register('claude', self.home, names, run,
                                   which=Mock(return_value='claude'), marketplace=market)
        line, refused = register('shared', ['slow', 'later'])
        self.assertEqual(refused, 1)
        self.assertIn('deferred', line)
        self.assertEqual(register('management', ['router'])[1], 0)
        self.assertEqual(runner.call_args.args[0][-1], 'router@management')
        self.assertEqual(runner.call_count, 5)

    def test_stalled_codex_listing_runs_once_and_never_enables_unknown_plugins(self):
        skills = module('agent_skills')
        runner = Mock(side_effect=subprocess.TimeoutExpired('codex', 8))
        run = skills.plugin_refresh.bounded(runner)
        for market in ('shared', 'management'):
            line, refused = skills.register('codex', self.home, ['example'], run,
                                            which=Mock(return_value='codex'), marketplace=market)
            self.assertEqual(refused, 1)
            self.assertIn('deferred', line)
        self.assertEqual(runner.call_count, 1)
        self.assertEqual(runner.call_args.kwargs['timeout'], 8)
