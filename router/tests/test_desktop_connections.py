"""Run the allowlisted actions against disposable mixed-client settings."""
import contextlib
import io
import json
import sys
import unittest
from unittest.mock import patch

from tests import test_removal_recovery as fixtures
from tests.test_claude_desktop_config import _profile
from tests.test_native_setup import module


class Connections(unittest.TestCase):
    def setUp(self):
        self.rig = rig = fixtures.RemovalRecoveryTests()
        rig.setUp()
        self.addCleanup(rig.doCleanups)
        self.home = rig.home
        self.control = module('desktop_control')
        self.owner = self.control.load('desktop_connections')
        self.dialog = self.control.load('native_dialog')
        self.confirm = self.enterContext(patch.object(self.dialog, 'confirm_result', return_value=True))
        self.install = self.control.load('install')
        self.enterContext(patch.object(self.install._svc, 'require_live_home'))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.state = self.home / 'mixed-router-state.json'
        self.key = self.home / 'openrouter.key'
        self.key.write_text('synthetic-only')

    def act(self, action, expected='done'):
        result = self.control.execute(self.home, self.rig.root, action)
        self.assertEqual(result['outcome'], expected, result)
        self.assertEqual(self.key.read_text(), 'synthetic-only')
        self.assertTrue((self.home / 'current').exists())

    def test_codex_only_then_last_client_and_manual_rediscovery(self):
        before = self.rig.settings.read_bytes()
        self.act('codex.disconnect')
        self.assertEqual(before, self.rig.settings.read_bytes())
        self.assertNotIn('openai_base_url', self.rig.config.read_text())
        self.assertEqual(json.loads(self.state.read_text())['clients'], 'claude')
        choice = self.install._client_choice
        with patch.object(choice, 'detect', return_value=('codex', 'claude', 'claude-desktop')):
            self.assertEqual(choice.newly_found(self.rig.args, self.home, self.rig.owner, False), ('claude-desktop',))
        self.act('claude.disconnect')
        self.assertEqual(json.loads(self.state.read_text())['clients'], 'none')
        self.assertFalse((self.home / 'activation.json').exists())
        self.assertEqual(json.loads(self.rig.settings.read_text())['env'], {})

    def test_claude_group_survives_interrupted_cleanup_and_retry(self):
        rig = self.rig
        profile = _profile(rig.root)
        rig.install._desktop_config.attach(self.home, rig.state, rig.owner, data_dir_override=profile)
        hook = self.owner.load('claude_profile_hook')
        hook.install(self.home, sys.executable, {'CLAUDE_CONFIG_DIR': str(rig.settings.parent)})
        before = rig.config.read_bytes()
        with patch.object(hook, 'uninstall', side_effect=OSError()):
            self.act('claude.disconnect', 'unavailable')
        self.assertEqual(len(rig.owner.read_receipt(self.home)['clients']), 3)
        with self.assertRaisesRegex(SystemExit, 'Finish removing'):
            self.install._resolve_clients_and_modes(rig.args, self.home, json.loads(self.state.read_text()))
        self.act('claude.disconnect')
        self.assertFalse((self.home / hook.RECEIPT).exists())
        self.assertEqual(set(rig.owner.read_receipt(self.home)['clients']), {'codex'})
        self.assertEqual(before, rig.config.read_bytes())

    def test_cancel_busy_and_conflict_preserve_state(self):
        before = self.state.read_bytes()
        self.confirm.return_value = None
        self.act('codex.disconnect', 'cancelled')
        self.confirm.return_value = True
        with self.install._svc.install_lock(self.home):
            self.act('codex.disconnect', 'unavailable')
        self.rig.config.write_text(self.rig.config.read_text().replace('openai_base_url', 'edited_url'))
        self.act('codex.disconnect', 'unavailable')
        self.assertEqual(before, self.state.read_bytes())
        self.assertIn('edited_url', self.rig.config.read_text())

    def test_service_only_explains_the_restriction_before_confirmation(self):
        self.state.write_text(json.dumps(dict(self.rig.state, client='none')))
        result = self.control.execute(self.home, self.rig.root, 'codex.connect')
        self.assertEqual(result['outcome'], 'unavailable')
        self.assertIn('Service-only', result['feedback'])
        self.confirm.assert_not_called()

    def test_reconnect_only_claude_code(self):
        self.act('claude.disconnect')
        before = self.rig.config.read_bytes()
        with patch.object(self.owner.load('desktop_harnesses'), 'detect', return_value={'claude_cli': True}), \
                patch.object(self.install._svc, 'health', return_value={'status': 'ok'}), \
                patch.object(self.install._operator, 'listing', return_value=None), \
                patch.object(self.install._claude_config, 'settings_path', return_value=self.rig.settings):
            self.act('claude.connect')
        self.assertEqual(before, self.rig.config.read_bytes())
        self.assertEqual(json.loads(self.state.read_text())['clients'], 'both')
        self.assertEqual(json.loads(self.state.read_text())['disconnected'], ['claude-desktop'])
