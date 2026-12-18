"""Stop and start only a verified installation. Never touch real service managers."""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

from tests.test_native_setup import module


class PowerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.marker = self.home / 'service-paused'
        self.owner = module('desktop_service')
        self.service, self.backend = Mock(), Mock()
        self.service.install_lock.side_effect = lambda *args: nullcontext(True)
        self.service._atomic_write = module('atomic_write')
        self.service.wait_version.return_value = {'version': '1.7.0'}

    def change(self, action):
        return self.owner.change(self.home, 'router.' + action, self.service, self.backend)

    def test_stop_question_and_cancel_when_dialog_is_unavailable(self):
        control = module('desktop_control')
        with patch.object(control.load('native_dialog'), 'confirm_result') as confirm, patch.object(
                control.lifecycle, 'change') as change:
            for answer in (None, False):
                confirm.return_value = answer
                result = control.execute(self.home, self.home, 'router.stop')
                self.assertEqual(result['outcome'], 'cancelled')
            change.assert_not_called()
            self.assertEqual(confirm.call_args.kwargs['labels'], ('Stop service', 'Cancel'))
            confirm.return_value = True
            for action in ('router.stop', 'router.start'):
                result = control.execute(self.home, self.home, action)
                self.assertEqual(result['outcome'], 'done')
            self.assertEqual(confirm.call_count, 3)
        text, _ = self.owner.question('router.stop', ['codex', 'claude-desktop'])
        for phrase in ('Codex and Claude', 'will stay open', 'tasks may fail', 'Start in Settings'):
            self.assertIn(phrase, text)

    def test_desktop_questions_notices_and_harness_switches_share_theme_and_cancel(self):
        dialog = module('native_dialog')
        client = dialog.dialog
        with patch.object(client, 'desktop_home', self.home), patch.object(
                dialog._load('desktop_prompt'), 'show', return_value=False) as show:
            self.assertFalse(dialog.confirm_result('Stop?', labels=('Stop', 'Cancel')))
            self.assertFalse(dialog.message('Ready'))
            self.assertFalse(dialog.platform.confirm('Switch?', 'linux'))
            self.assertEqual(show.call_args_list, [call(self.home, 'Stop?', ('Stop', 'Cancel')),
                                                  call(self.home, 'Ready', ('OK',)),
                                                  call(self.home, 'Switch?', ('Continue', 'Cancel'))])
        with patch.object(client, 'desktop_home', None):
            self.assertIsNone(client.desktop_answer('Switch?', ('Switch', 'Cancel')))

    def test_pause_persists_until_healthy_start(self):
        self.service.health.side_effect = [{'status': 'ok'}, None]
        self.assertEqual(self.change('stop'), 'done')
        self.backend.pause.assert_called_once_with(self.home)
        self.assertEqual(self.service.install_lock.call_args_list, [call(self.home, 'update.lock'), call(self.home)])
        self.assertEqual(self.owner.status(self.home, dict(routing_healthy=False)), 'stopped')
        self.assertEqual(self.owner.status(self.home, dict(routing_healthy=True)), 'interrupted')
        with self.assertRaises(SystemExit):
            self.owner.restart(Mock(home=self.home, dry_run=False), self.service, self.backend)
        for health in (None, {'draining': True}):
            self.service.wait_version.return_value = health
            with self.assertRaises(RuntimeError):
                self.change('start')
            self.assertEqual(self.owner.status(self.home, dict(routing_healthy=False)), 'interrupted')
        self.service.wait_version.return_value = {'version': '1.7.0'}
        self.assertEqual(self.change('start'), 'done')
        self.assertFalse(self.marker.exists())
        self.backend.install.assert_not_called()

    def test_unknown_stop_does_not_claim_success(self):
        self.service.health.return_value = {'status': 'ok'}
        with self.assertRaises(RuntimeError):
            self.change('stop')
        self.assertEqual(self.marker.read_text(), 'pending')
        self.assertNotIn('keep running', self.owner.question('menu.quit', [], True)[0])

    def test_refuse_busy_or_incomplete_installation(self):
        self.service.install_lock.side_effect = [nullcontext(False), nullcontext(True), nullcontext(False),
                                                 nullcontext(True), nullcontext(True)]
        self.assertEqual(self.change('stop'), 'busy')
        self.assertEqual(self.change('start'), 'busy')
        self.backend.installation_ready.return_value = False
        with self.assertRaises(RuntimeError):
            self.change('start')
        self.backend.pause.assert_not_called()
        self.backend.resume.assert_not_called()
        self.assertFalse(self.marker.exists())

    def test_scratch_home_refused_before_manager(self):
        with patch.dict('os.environ', {'ROUTER_LIVE_RUN': '0'}), self.assertRaises(SystemExit):
            self.owner.change(self.home, 'router.stop', module('service'), self.backend)
        self.backend.check.assert_not_called()

    def test_scheduled_update_does_not_reconcile_or_wake_service(self):
        updater = module('updater')
        with patch.object(updater, '_apply_update') as apply, patch.object(updater, '_reconcile') as reconcile:
            for status in ('stopped', 'pending'):
                self.marker.write_text(status)
                args = Mock(home=self.home, express_only=False)
                self.assertEqual(updater.do_update(args, _sleep=Mock()), 0)
                args.express_only = True
                self.assertEqual(updater.do_update(args, _sleep=Mock()), 0)
            apply.assert_not_called()
            reconcile.run.assert_not_called()

    def test_tray_has_same_start_action_and_no_install_while_stopped(self):
        pages = module('desktop_pages')
        facts = dict(status='Service stopped', service_state='stopped', version='1.7.0',
                     update=dict(required_action='update', latest_known_version='1.7.1'))
        actions = [row.get('action') for row in pages.tray(facts)['menu']]
        self.assertIn('router.start', actions)
        self.assertNotIn('router.restart', actions)
        self.assertNotIn('updates.install', actions)
        model = module('desktop_model')
        _, options = model.chooser(model.menu(facts)['menu'])
        self.assertIn('router.start', dict(options))
        self.assertNotIn('router.restart', dict(options))
        self.assertNotIn('updates.install', dict(options))

    def platform(self, system):
        service = module('service')
        owner = service.load('router_platforms', Path(service.__file__).with_name('platforms') / '__init__.py')
        return owner.select(system, service, Mock())

    def test_systemd_requires_inactive_and_disabled(self):
        backend = self.platform('linux')
        backend._run.side_effect = [None, Mock(stdout='active'), Mock(stdout='disabled'),
                                    None, Mock(stdout='inactive'), Mock(stdout='disabled'), None]
        with self.assertRaises(RuntimeError):
            backend.pause(self.home)
        backend.pause(self.home)
        backend.resume(self.home)
        self.assertEqual(backend._run.call_args.args[0][2:4], ['enable', '--now'])

    def test_mac_disables_then_unloads_only_router_and_enables_before_loading(self):
        backend = self.platform('darwin')
        backend._uid = lambda: 10
        backend._agents = lambda: self.home
        backend._run.side_effect = [Mock(returncode=n) for n in [0, 0, 1, 0, 0, 1, 0, 0]]
        backend.pause(self.home)
        backend.resume(self.home)
        commands = [c.args[0][1] for c in backend._run.call_args_list]
        self.assertEqual(commands, ['disable', 'bootout', 'print', 'print', 'enable', 'print', 'bootstrap', 'print'])

    def test_windows_uses_owned_task_for_resume(self):
        backend = self.platform('win32')
        backend._router = Mock(return_value=(True, {}))
        backend._run_task = Mock()
        backend.resume(self.home)
        self.assertTrue(backend._run_task.call_args.kwargs['legacy'])
        backend._router.return_value = (False, None)
        with self.assertRaises(RuntimeError):
            backend.resume(self.home)
        backend._task_state = Mock(side_effect=[{}, None, None])
        backend._end_router = Mock()
        backend.pause(self.home)
        backend._end_router.assert_called_once()
