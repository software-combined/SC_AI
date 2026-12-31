"""Offline contracts for the app, its tray and its session owner."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tests.test_native_setup import module


def codex(selected='subscription', sign_in=None, subscription=True):
    return dict(id='codex', label='Codex', selected=selected, sign_in_status=sign_in,
                choices=[dict(id='subscription', enabled=subscription), dict(id='openrouter', enabled=True)])


class DesktopTests(unittest.TestCase):
    def test_harness_discovery_uses_desktop_identity_separately_from_terminal_tools(self):
        owner = module('desktop_harnesses')
        platform = Mock()
        platform.app_identity.side_effect = [dict(exe='private'), OSError('not verified')]
        with patch.object(owner, 'load', return_value=platform), patch.object(
                owner.shutil, 'which', side_effect=[None, 'private']):
            self.assertEqual(owner.detect(), dict(codex=True, claude=False, codex_cli=False, claude_cli=True))
        self.assertEqual(platform.app_identity.call_count, 2)

    def test_missing_codex_and_an_unverified_package_have_distinct_states(self):
        owner = module('desktop_harnesses')
        native = owner.load('windows_native')
        platform = Mock()
        with patch.object(owner, 'load', return_value=platform), patch.object(owner.shutil, 'which', return_value=None):
            for reason, expected in [('invalid_identity', None), ('query_failed', None), ('app_unavailable', False)]:
                platform.app_identity.side_effect = native.NativeError('app_identity', reason)
                self.assertIs(owner.detect()['codex'], expected)

    def test_setup_from_disabled_card_requires_confirmation_for_all_detected_apps(self):
        owner = module('desktop_providers')
        setup = Mock()
        with patch.object(owner, 'load', return_value=setup):
            for choice in (False, None):
                setup.confirm_result.return_value = choice
                self.assertEqual(owner.apply(None, None, 'setup.add')['outcome'], 'cancelled')
            setup.onboard.assert_not_called()
            setup.confirm_result.return_value = True
            owner.apply(None, None, 'setup.add')
            setup.onboard.assert_called_once_with(None, None, 'add')

    def test_tray_command_order_and_busy_state(self):
        pages = module('desktop_pages')
        facts = dict(status='Running', clients=[codex(), dict(id='claude', label='Claude')],
                     detected=dict(codex=True, claude=True), version='1.7.0')
        rows = pages.tray(facts)['menu']
        self.assertEqual([(r['label'], r['action']) for r in rows if r['action']], [
            ('Open Softcom AI', 'app.overview'), ('About', 'app.updates'),
            ('Restart', 'router.restart'), ('Quit', 'menu.quit')])
        self.assertFalse(any(r['checked'] or r['children'] for r in rows))
        facts.update(key_status='needed', update=dict(required_action='update', latest_known_version='1.7.2'))
        busy = pages.tray(facts, busy='Updating…')['menu']
        self.assertEqual([r['action'] for r in busy if r['action'] and r['enabled']],
                         ['app.overview', 'app.access', 'app.updates'])
        self.assertEqual([r['action'] for r in busy if r['action'] and not r['enabled']],
                         ['updates.install', 'router.restart', 'menu.quit'])

    def test_tray_and_about_share_update_action_and_eligibility(self):
        pages = module('desktop_pages')
        facts = dict(version='1.7.0', status='Running', running_version='1.6.9',
                     update=dict(channel='stable', source='a' * 64))
        check = dict(installed='1.7.0', latest='1.7.1', channel='stable', source='a' * 64, at='Today')

        owners = {'desktop_theme': Mock(), 'desktop_model': pages.load('desktop_model')}
        self.enterContext(patch.object(pages, 'load', side_effect=owners.__getitem__))

        def check_ui(expected, verified=None):
            rows = pages.tray(facts, checked_update=verified)['menu']
            self.assertEqual([r['label'] for r in rows if r['action'] == 'updates.install'],
                             ['Update to version ' + expected] if expected else [])
            ui = Mock(narrow=False, installing='')
            pages.about(ui, facts, verified)
            self.assertEqual(any('updates.install' in c.args for c in ui.row.call_args_list), bool(expected))

        check_ui(None)
        check_ui('1.7.1', check)
        for bad in (dict(channel='beta'), dict(source='b' * 64), dict(repair=True), dict(latest='1.7.0')):
            check_ui(None, dict(check, **bad))
        facts['update'].update(channel='beta', required_action='update', latest_known_version='1.7.1.5')
        check_ui('1.7.1.5')
        facts['menu_delivery'] = 'failed'
        check_ui(None)
        facts.pop('menu_delivery')
        facts['update']['required_action'] = 'repair'
        check_ui(None)
        facts['update'].update(required_action='update', latest_known_version='1.7.0')
        check_ui(None)

    def test_tray_commands_run_in_the_worker_before_quit(self):
        menu, control = module('desktop_menu'), module('desktop_control')
        for action in ('updates.install', 'router.restart', 'menu.quit'):
            worker = Mock()
            state = dict(desktop=True, busy=None)
            stop = menu._on_event(dict(action=action), None, None, worker, state, control.ACTIONS)
            self.assertFalse(stop)
            self.assertEqual(worker.submit.call_args.args[:4], (menu._control, None, None, action))
            self.assertEqual(len(worker.submit.call_args.args), 5 if action == 'updates.install' else 4)
            self.assertFalse(menu._on_event(dict(action='menu.quit'), None, None, worker, state, control.ACTIONS))
            worker.submit.assert_called_once()
        state['job'].result.return_value = dict(outcome='quit')
        menu._settle(None, None, worker, state)
        self.assertTrue(state['quit'])
        worker.submit.assert_called_once()

    def test_restart_and_quit_confirm_their_distinct_effects(self):
        control = module('desktop_control')
        self.enterContext(patch.object(control.lifecycle, 'open_clients', return_value=['codex']))
        with tempfile.TemporaryDirectory() as folder, patch.object(
                control.load('native_dialog'), 'confirm_result') as confirm, patch.object(
                control, '_installer', return_value=Mock(returncode=0, stdout='')) as installer:
            for action in ('menu.quit', 'router.restart'):
                for answer in (None, False):
                    confirm.return_value = answer
                    self.assertEqual(control.execute(folder, folder, action)['outcome'], 'cancelled')
            confirm.return_value = True
            self.assertEqual(control.execute(folder, folder, 'menu.quit')['outcome'], 'quit')
            installer.assert_not_called()
            self.assertEqual(confirm.call_args.kwargs['labels'], ('Quit app', 'Cancel'))
            self.assertIn('background service will keep running', confirm.call_args.args[0])
            self.assertEqual(control.execute(folder, folder, 'router.restart')['outcome'], 'done')
            self.assertEqual(confirm.call_args.kwargs['labels'], ('Restart', 'Cancel'))
            self.assertIn('may fail', confirm.call_args.args[0])
            installer.assert_called_once()
            self.assertEqual(installer.call_args.args[1], ['--restart'])

    def test_rescan_replaces_missing_installation_with_fresh_status_without_launching_apps(self):
        menu = module('desktop_menu')
        state = dict(busy=None, facts=dict(detected=dict(codex=False)), needs_fallback=False)
        worker = Mock()
        self.assertFalse(menu._on_event(dict(action='harnesses.detect'), None, None, worker, state, ()))
        self.assertTrue(state['busy'])
        worker.submit.return_value.result.return_value = dict(detected=dict(codex=True, claude=False))
        menu._settle(None, None, worker, state)
        self.assertTrue(state['facts']['detected']['codex'])
        self.assertRegex(state['facts']['checked_harnesses'], r'^\d\d:\d\d:\d\d$')
        pages = module('desktop_pages')
        ui = Mock(narrow=False, busy=False)
        pages.harnesses(ui, state['facts'])
        result = ui.text.call_args_list[0].args[1]
        self.assertIn('Codex found', result)
        self.assertIn('Claude desktop not found', result)
        self.assertIsNone(state['busy'])
        worker.submit.assert_called_once_with(menu._control, None, None)

    def test_idle_restart_reopens_window_after_success_and_skips_closed_harnesses(self):
        menu, control = module('desktop_menu'), module('desktop_control')
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        service = control.load('service')
        self.enterContext(patch.object(service._state, 'read', return_value=dict(port=1, token='synthetic')))
        self.enterContext(patch.object(service, 'health', return_value=dict(inflight=0)))
        clients = {'codex': {}, 'claude': {}, 'claude-desktop': {}}
        with patch.object(control.load('codex_config'), 'read_receipt', return_value=dict(clients=clients)), \
                patch.object(control.load('setup_completion'), 'codex_open', return_value=False), \
                patch.object(control.load('claude_desktop_platform'), 'is_running', return_value=False), \
                patch.object(control.load('native_dialog'), 'confirm_result') as confirm, \
                patch.object(control, '_installer', return_value=Mock(returncode=0, stdout='')) as installer:
            answer = control.execute(home, home, 'router.restart')
            confirm.assert_not_called()
            installer.assert_called_once()
            installer.return_value.returncode = 1
            with self.assertRaises(RuntimeError):
                control.execute(home, home, 'router.restart')
        state = dict(job=Mock(), busy='Restart requested…', checked_update=None, facts={}, needs_fallback=False)
        state['job'].result.return_value = answer
        menu._settle(home, home, Mock(), state)
        self.assertEqual(state['show'], 'overview')
        self.assertEqual(state['facts']['service_state'], 'running')
        self.assertIn('restarted', state['feedback'])

    def test_restart_does_not_assume_idle_when_activity_is_unknown(self):
        control = module('desktop_control')
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        service = control.load('service')
        with patch.object(service._state, 'read', return_value=dict(port=1, token='synthetic')), \
                patch.object(service, 'health') as health, \
                patch.object(control.load('native_dialog'), 'confirm_result', return_value=False) as confirm, \
                patch.object(control, '_installer') as installer:
            for response in (None, {}, {'inflight': False}, {'inflight': -1}):
                health.return_value = response
                self.assertEqual(control.execute(home, home, 'router.restart')['outcome'], 'cancelled')
                self.assertIn('couldn’t check', confirm.call_args.args[0])
                self.assertEqual(confirm.call_args.kwargs['labels'], ('Restart', 'Cancel'))
            installer.assert_not_called()

    def test_restart_warns_only_about_open_attached_apps_or_an_active_request(self):
        control = module('desktop_control')
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        clients = {'codex': {}, 'claude-desktop': {}}
        service = control.load('service')
        with patch.object(control.load('codex_config'), 'read_receipt', return_value=dict(clients=clients)), \
                patch.object(control.load('setup_completion'), 'codex_open', return_value=False) as codex_open, \
                patch.object(control.load('claude_desktop_platform'), 'is_running', return_value=True) as claude, \
                patch.object(service._state, 'read', return_value=dict(port=1, token='synthetic')), \
                patch.object(service, 'health', return_value=dict(inflight=1)) as health, \
                patch.object(control.load('native_dialog'), 'confirm_result', return_value=False) as confirm, \
                patch.object(control, '_installer') as installer:
            for opened, running, label in ((False, True, 'Claude'), (True, False, 'Codex'),
                                           (False, False, 'request is in progress')):
                codex_open.return_value, claude.return_value = opened, running
                self.assertEqual(control.execute(home, home, 'router.restart')['outcome'], 'cancelled')
                text = confirm.call_args.args[0]
                self.assertIn(label, text)
                self.assertEqual('Codex' in text, opened)
                self.assertEqual('Claude' in text, running)
            health.assert_called_once()
            installer.assert_not_called()

    def test_confirmation_names_only_attached_harnesses(self):
        service = module('desktop_service')
        for action in ('menu.quit', 'router.restart'):
            for key, label in [('claude', 'Claude Code'), ('claude-desktop', 'Claude'), ('codex', 'Codex')]:
                text, labels = service.question(action, [key, 'private'])
                self.assertIn(label, text)
                self.assertNotIn('Codex' if key != 'codex' else 'Claude', text)
                self.assertNotIn('private', text)
                self.assertEqual(labels[1], 'Cancel')

    def test_inventory_allowlist_and_secret_boundary(self):
        control = module('desktop_control')
        providers = control.providers
        inventory = providers.inventory({'providers': {
            'bedrock': {'key_present': True, 'key_usable': True, 'key': 'hidden-value'},
            'other': {'key_present': True}}}, 'saved')
        self.assertNotIn('hidden-value', str(inventory))
        self.assertEqual([p['label'] for p in inventory if p['state'] == 'saved'],
                         ['OpenRouter', 'AWS Bedrock'])
        self.assertIn('provider.bedrock', control.ACTIONS)
        self.assertNotIn('provider.openai', control.ACTIONS)
        self.assertNotIn('provider.other', control.ACTIONS)
        with self.assertRaises(ValueError):
            control.execute('/unused', '/unused', 'provider.other')

    def test_update_checks_are_bound_to_source_version_and_channel(self):
        model = module('desktop_model')
        facts = dict(version='1.7.0', update=dict(channel='stable', source='a' * 64))
        check = dict(installed='1.7.0', latest='1.7.1', channel='stable', source='a' * 64)
        self.assertEqual(model.release_status(facts, check)[1], '1.7.1')
        for wrong in [dict(installed='1.6.0'), dict(channel='beta'), dict(source='b' * 64)]:
            self.assertIsNone(model.release_status(facts, dict(check, **wrong))[1])
        facts['update']['channel'] = 'beta'
        self.assertEqual(model.release_status(facts, dict(check, channel='beta'))[1], '1.7.1')

    def test_repair_requires_confirmation_before_running_setup(self):
        owner = module('desktop_providers')
        with patch.object(owner.load('native_dialog'), 'confirm_result', return_value=False), \
                patch.object(owner.load('native_setup'), 'onboard') as onboard:
            self.assertEqual(owner.apply(None, None, 'setup.resume')['outcome'], 'cancelled')
            onboard.assert_not_called()

    def test_radio_group_never_uses_the_toggle(self):
        pages = module('desktop_pages')
        for client, target in [(codex(), 'subscription'), (codex('openrouter', 'ChatGPT sign-in required'),
                                'signed_in'), (codex('openrouter', 'ChatGPT sign-in not used'), 'openrouter_fallback')]:
            rows = pages.options(client)
            self.assertEqual([row[0] for row in rows if row[-1]], ['codex.' + target])
            self.assertNotIn('codex.openrouter', [row[0] for row in rows])
        self.assertEqual(pages.options(codex(None)), [])
        external = codex('openrouter', 'ChatGPT sign-in not used', False)
        self.assertEqual(len(pages.options(external)), 1)
        self.assertNotIn('app.codex', [r['action'] for r in pages.tray(dict(clients=[external]))['menu']])

    def test_explicit_sign_in_uses_existing_confirmation_and_switch_owner(self):
        control = module('desktop_control')
        switch = Mock(return_value=None)
        with patch.object(control.load('codex_desktop_switch'), 'switch', switch):
            answer = control.execute('/home', '/resources', 'codex.signed_in')
        switch.assert_called_once_with(Path('/home'), target='openrouter')
        self.assertEqual(answer['outcome'], 'cancelled')

    def test_show_and_reopen_are_not_actions(self):
        menu = module('desktop_menu')
        worker = Mock()
        state = dict(desktop=True, busy='Switching…', window=None, facts={}, checked_update=None)
        self.assertFalse(menu._on_event({'action': 'app.updates'}, None, None, worker, state, ()))
        self.assertEqual(state['show'], 'updates')
        worker.submit.assert_not_called()
        self.assertEqual(state['busy'], 'Switching…')

    def test_reopen_focuses_one_existing_window_without_starting_a_second_job(self):
        import sys
        session = module('desktop_session')
        view = Mock(ROUTES={'updates': 'About', 'overview': 'Harnesses'})
        state = dict(desktop=True, show='updates', busy=None, window=None, facts={}, checked_update=None)
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, tkinter=Mock()), \
                patch.object(session, 'load', return_value=view):
            request = Path(folder) / 'reopen'
            session.tick(state, request, None)
            view.Window.return_value.show.assert_called_once_with('About')
            request.touch()
            session.tick(state, request, None)
            self.assertFalse(request.exists())
            view.Window.assert_called_once()
            view.Window.return_value.show.assert_called_with('Harnesses')
            self.assertIsNone(state['busy'])
