"""Repair must reuse a working key while first setup can still collect one."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from ai_router import key_prompt, work_account
from tests.test_native_setup import module, resources


class NativeKeyPromptTests(unittest.TestCase):
    def test_cancelling_native_replacement_asks_to_close_only_its_link(self):
        url = 'http://127.0.0.1:1/synthetic/setup/nonce'
        for replace in (False, True):
            with self.subTest(replace=replace), \
                    mock.patch.dict(os.environ, {'ROUTER_CANCEL_REPLACEMENT': str(int(replace))}), \
                    mock.patch.object(key_prompt, 'run_window', return_value=2), \
                    mock.patch.object(key_prompt, 'submit') as submit:
                self.assertEqual(key_prompt.main([url]), 2)
            if replace:
                submit.assert_called_once_with(url, {'cancel': '1'},
                                               opener=key_prompt.key_store._open_without_redirects)
            else:
                submit.assert_not_called()

    def test_dialog_timeout_cancels_without_opening_the_browser(self):
        for work in (True, False):
            with self.subTest(work=work):
                run = mock.Mock(side_effect=subprocess.TimeoutExpired('dialog', 900))
                browser, submit = mock.Mock(), mock.Mock()
                result = key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                    tool_path='/dialog', platform_name='win32', work=work,
                    run=run, opener=browser, post=submit)
                self.assertEqual(result, 2)
                run.assert_called_once()
                self.assertEqual(run.call_args.kwargs['timeout'], 900)
                browser.assert_not_called()
                submit.assert_not_called()

    def test_menu_leaves_the_key_deadline_to_the_dialog(self):
        menu = module('desktop_menu')
        result = SimpleNamespace(stdout='{"outcome":"done"}')
        with mock.patch.object(menu.subprocess, 'run', return_value=result) as run:
            for action in ('setup.key', 'setup.status', 'setup.resume', 'setup.add'):
                with self.subTest(action=action):
                    self.assertEqual(menu._control('/home', '/resources', action), {'outcome': 'done'})
                    self.assertIsNone(run.call_args.kwargs['timeout'])
            menu._control('/home', '/resources')
            self.assertEqual(run.call_args.kwargs['timeout'], 15)

    def test_replacement_shows_progress_until_the_key_prompt_opens(self):
        self.check_replacement_preparation(cancelled=False)

    def test_cancelled_replacement_preparation_does_not_open_the_key_prompt(self):
        self.check_replacement_preparation(cancelled=True)

    def check_replacement_preparation(self, cancelled):
        setup = module('native_setup')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = resources(root / 'download')
            home = root / 'home'
            home.mkdir()
            (home / 'current').write_text('1.2.0')
            key = home / 'openrouter.key'
            key.write_bytes(b'synthetic-existing-key')
            key.chmod(0o600)
            state = home / 'mixed-router-state.json'
            state.write_text(json.dumps(dict(clients='codex', port=1, token='synthetic',
                                            setup=dict(nonce='test', expires=2000))))
            before = state.read_bytes()
            dialog = mock.MagicMock()
            context = dialog.Progress.return_value
            progress = context.__enter__.return_value
            progress.cancelled = False
            context.__exit__.side_effect = lambda *args: setattr(progress, 'cancelled', cancelled)

            def prepare(*args):
                self.assertTrue(context.__enter__.called)
                context.__exit__.assert_not_called()
                return SimpleNamespace(returncode=0)

            def prompt(*args, **kwargs):
                self.assertTrue(context.__exit__.called)
                self.assertIn('ai_router.key_prompt', args[0])
                self.assertIsNone(kwargs.get('timeout'))
                self.assertEqual(kwargs['env'].get('ROUTER_CANCEL_REPLACEMENT'), '1')
                finished = json.loads(state.read_text())
                finished.pop('setup')
                state.write_text(json.dumps(finished))
                return SimpleNamespace(returncode=0)

            run = mock.Mock(side_effect=prompt)
            load = setup.load
            with mock.patch.object(setup, 'load', side_effect=lambda name:
                    dialog if name == 'native_dialog' else load(name)), \
                    mock.patch.object(setup, 'run_installer', side_effect=prepare) as installer, \
                    mock.patch.object(setup.time, 'time', return_value=1000):
                self.assertEqual(setup._key(source, home, replace=True, run=run),
                                 2 if cancelled else 0)
            installer.assert_called_once_with(source, home, ['--setup'])
            self.assertEqual(dialog.Progress.call_args.kwargs['home'], home)
            self.assertIn('Opening key setup', dialog.Progress.call_args.args[0])
            self.assertEqual(run.call_count, 0 if cancelled else 1)
            self.assertEqual(key.read_bytes(), b'synthetic-existing-key')
            expected = json.loads(before)
            if not cancelled:
                expected.pop('setup')
            self.assertEqual(json.loads(state.read_text()), expected)

    def test_repair_skips_the_key_window_when_the_saved_key_is_usable(self):
        self.check_prompt(usable=True)

    def test_setup_still_opens_the_key_window_without_a_usable_key(self):
        self.check_prompt(usable=False)

    def test_already_reported_failure_retains_a_failure_outcome(self):
        self.check_prompt(usable=False, code=1)

    def check_prompt(self, usable, code=2):
        setup = module('native_setup')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = resources(root / 'download')
            home = root / 'home'
            home.mkdir()
            (home / 'current').write_text('1.2.0\n')
            key = home / 'openrouter.key'
            key.write_text('synthetic-saved-key' if usable else '')
            key.chmod(0o600)
            state = home / 'mixed-router-state.json'
            saved = dict(clients='both', port=1, token='synthetic')
            if not usable:
                saved['setup'] = dict(nonce='test', expires=2000)
            state.write_text(json.dumps(saved))
            before = state.read_bytes()
            run = mock.Mock(return_value=SimpleNamespace(returncode=code))
            with mock.patch.dict(os.environ, {'OPENROUTER_API_KEY': 'synthetic-shell-key'}), \
                    mock.patch.object(setup.time, 'time', return_value=1000):
                result = setup._key(source, home, run=run)
            if usable:
                self.assertEqual(result, 0)
                self.assertFalse(run.called, 'A usable saved key must skip the key window.')
            else:
                self.assertEqual(result, code)
                run.assert_called_once()
                self.assertIn('ai_router.key_prompt', run.call_args.args[0])
                self.assertEqual(run.call_args.kwargs['env']['ROUTER_HOME'], str(home))
            self.assertEqual(state.read_bytes(), before)
            self.assertEqual(key.read_text(), 'synthetic-saved-key' if usable else '')

    def test_cancelled_key_setup_does_not_continue_to_finish_setup_prompts(self):
        setup = module('native_setup')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = resources(root / 'download')
            home = root / 'home'
            home.mkdir()
            (home / 'current').write_text('1.2.0')
            dialog = mock.MagicMock()
            dialog.Progress.return_value.__enter__.return_value.cancelled = False
            owners = {name: mock.Mock() for name in ('desktop_menu', 'native_resources', 'atomic_write',
                                                    'native_controller', 'native_shortcuts')}
            owners['native_dialog'] = dialog
            owners['native_resources'].current.return_value = source
            original = setup.load
            with mock.patch.object(setup, 'load', side_effect=lambda name: owners.get(name) or original(name)), \
                    mock.patch.object(setup, 'retained', return_value=source), \
                    mock.patch.object(setup, 'run_installer', return_value=SimpleNamespace(returncode=0)), \
                    mock.patch.object(setup, '_key', return_value=2), \
                    mock.patch.object(setup, '_check') as check:
                self.assertEqual(setup.onboard(source, home, 'resume'), 0)
            check.assert_not_called()

    def test_handled_child_error_reaches_parent_without_a_second_message(self):
        setup = module('native_setup')
        messages = []
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            (home / 'current').write_text('synthetic-release')
            state = dict(setup=dict(nonce='synthetic', expires=99999999999),
                         port=1, token='synthetic', clients='codex')
            owners = dict(client_dialog=SimpleNamespace(desktop_home=None),
                native_dialog=SimpleNamespace(message=messages.append),
                diagnostics=SimpleNamespace(_provider_defs=lambda: SimpleNamespace(unhandled=lambda *a: True),
                                            _key_private=None),
                codex_config=SimpleNamespace(read_receipt=lambda *a: {'clients': {}}))
            def child(*args, **kwargs):
                with mock.patch.object(work_account, 'collect', side_effect=work_account.SignInFailed('Contact IT.')), \
                        mock.patch.object(work_account, 'offer_manual', return_value=None), \
                        mock.patch.object(key_prompt.key_dialog, 'message',
                                          side_effect=lambda tool, text, **kw: messages.append(text)):
                    code = key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                        tool_path='/dialog', platform_name='win32', work=True)
                return SimpleNamespace(returncode=code)
            with mock.patch.object(setup, 'load', side_effect=lambda name: owners[name]), \
                    mock.patch.object(setup, 'metadata', return_value={'runtime_exec': 'synthetic-python'}), \
                    mock.patch.object(setup, 'environment', return_value={}), \
                    mock.patch.object(setup, 'read_json', return_value=state), \
                    mock.patch.object(setup, 'onboard', side_effect=lambda *a: setup._key(home, home, run=child)):
                self.assertEqual(setup.main(['--resources', str(home), '--home', str(home)]), 1)
        self.assertEqual(messages, ['Contact IT.'])
