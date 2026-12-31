"""Worlds is optional: off until a person turns it on, and gone when they remove it."""
import http.server
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from tests.test_native_setup import module


class Connector(http.server.BaseHTTPRequestHandler):
    """Answers like the real connector's local address."""
    status = dict(connected=True, refused=False, devices=1)
    calls, running, stops = [], True, True

    def do_POST(self):
        cls = type(self)
        allowed = self.headers['Authorization'] == 'Bearer local' and cls.running
        reply = {'/status': cls.status, '/devices': [dict(id='a/b', name='Phone', pairedAt=0)],
                 '/pair': dict(link='https://worlds.example/#pair=x', code=['1'])}.get(self.path, dict(removed=True))
        cls.calls.append(self.path)
        if self.path == '/shutdown' and cls.stops:
            cls.running = False
        if allowed:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(reply).encode())
        else:
            self.wfile.write(b'another program')

    def log_message(self, *_):
        pass


class WorldsTests(unittest.TestCase):
    def setUp(self):
        self.worlds = worlds = module('worlds_service')
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.home, self.settings, self.root = base / 'router', base / 'settings', base / 'router/worlds'
        self.settings.mkdir()
        self.dialog, self.prompt, self.startup = mock.Mock(), mock.Mock(), mock.Mock(STOP_SECONDS=1)
        self.dialog.confirm_result.return_value = True
        self.dialog.Progress.return_value = mock.MagicMock()
        real = worlds.load
        owners = dict(native_dialog=self.dialog, desktop_prompt=self.prompt)
        self.enterContext(mock.patch.object(worlds, 'load', side_effect=lambda name: owners.get(name) or real(name)))
        self.enterContext(mock.patch.object(worlds, 'startup', self.startup))
        self.enterContext(mock.patch.object(worlds, 'settings', return_value=self.settings))
        self.enterContext(mock.patch.object(worlds.time, 'sleep'))

        def install(root, cancelled):
            (root / worlds.runtime.identity()).mkdir(exist_ok=True)
            return root / worlds.runtime.identity()
        self.install = self.enterContext(mock.patch.object(worlds.runtime, 'install', side_effect=install))
        self.connector = type('Fake', (Connector,), dict(calls=[], running=False))
        self.startup.turn_on.side_effect = lambda *a: setattr(self.connector, 'running', True)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), self.connector)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        (self.settings / 'control.json').write_text(json.dumps(dict(port=server.server_port, token='local', pid=1)))

    def apply(self, name):
        return self.worlds.apply(self.home, 'worlds.' + name)

    def state(self):
        return self.worlds.facts(self.home)['state']

    def configure(self):
        (self.settings / 'config.json').write_text(json.dumps(dict(
            server='https://worlds.example', token='secret-token', agents=[dict(cwd='/projects/sample')])))

    def ready(self):
        self.apply('install')
        self.configure()

    def test_it_stays_off_until_turned_on_and_removal_keeps_the_settings(self):
        self.assertEqual(self.state(), 'absent')
        self.apply('install')
        self.assertEqual(self.state(), 'setup')
        self.configure()
        self.assertEqual(self.state(), 'off')
        self.startup.turn_on.assert_not_called()
        self.apply('enable')
        self.assertEqual(self.worlds.facts(self.home), dict(
            state='connected', server='worlds.example', project='sample', update=False, devices=1))
        self.assertNotIn('secret-token', json.dumps(self.worlds.facts(self.home)))
        self.apply('disable')
        self.assertEqual(self.state(), 'off')
        self.apply('enable')
        self.apply('remove')
        self.assertEqual(self.state(), 'absent')
        self.assertFalse(self.root.exists())
        self.assertFalse(self.connector.running)
        self.assertTrue((self.settings / 'config.json').exists())
        self.assertEqual(self.startup.turn_off.call_count, 2)

    def test_every_change_can_be_declined(self):
        self.ready()
        self.apply('enable')
        before = self.worlds.facts(self.home)
        for answer in (False, None):  # Cancelled, or no window to ask in.
            self.dialog.confirm_result.return_value = answer
            for name in ('install', 'enable', 'disable', 'update', 'remove'):
                self.assertEqual(self.apply(name)['outcome'], 'cancelled')
        self.assertEqual(self.worlds.facts(self.home), before)
        self.startup.turn_on.assert_called_once()
        self.startup.turn_off.assert_not_called()

    def test_turning_on_names_the_access_and_the_server(self):
        self.ready()
        self.apply('enable')
        text = self.dialog.confirm_result.call_args.args[0]
        self.assertRegex(text, r'(?s)full access to your files, apps and accounts.*worlds\.example')

    def test_a_failed_start_leaves_it_off(self):
        self.ready()
        self.startup.turn_on.side_effect = SystemExit('no user manager')
        with self.assertRaisesRegex(self.worlds.Notice, 'could not start'):
            self.apply('enable')
        self.startup.turn_off.assert_called_once()
        self.assertEqual(self.state(), 'off')

    def test_a_connector_that_will_not_stop_is_reported(self):
        self.ready()
        self.apply('enable')
        self.connector.stops = False
        with mock.patch.object(self.worlds, '_wait', return_value=False), \
                self.assertRaisesRegex(self.worlds.Notice, 'did not stop'):
            self.apply('disable')
        with mock.patch.object(self.worlds, '_wait', return_value=False), \
                self.assertRaisesRegex(SystemExit, 'Worlds did not stop'):
            self.worlds.uninstall(self.home)

    def test_status_explains_what_to_do_next(self):
        self.ready()
        self.apply('enable')
        for status, expected in ((dict(connected=False, refused=True), 'refused'),
                                 (dict(connected=False, refused=False), 'waiting')):
            self.connector.status = status
            self.assertEqual(self.state(), expected)
        self.connector.running = False
        self.assertEqual(self.state(), 'offline')
        self.connector.running = True
        (self.settings / 'config.json').write_text('damaged')
        self.assertEqual(self.state(), 'offline')  # Still on, so it can be turned off.
        self.apply('disable')
        self.assertEqual(self.state(), 'setup')
        (self.settings / 'config.json').write_text(json.dumps(dict(
            server='https://worlds.example', agents=[dict(cwd='/Ásta')]), ensure_ascii=False), encoding='utf-8')
        self.assertEqual(self.worlds.facts(self.home)['project'], 'Ásta')

    def test_a_full_disk_does_not_keep_agents_running(self):
        self.ready()
        self.apply('enable')
        with mock.patch.object(self.worlds, '_save', side_effect=OSError('full')), \
                self.assertRaisesRegex(self.worlds.Notice, 'stopped, but'):
            self.apply('disable')
        self.assertFalse(self.connector.running)
        self.startup.turn_off.assert_called_once()
        with mock.patch.object(self.worlds, '_save', side_effect=OSError('full')):
            self.apply('remove')  # This is what frees the space.
        self.assertEqual(self.state(), 'absent')

    def test_an_unconfirmed_stop_is_never_reported_as_off(self):
        self.ready()
        self.apply('enable')
        self.connector.running = False  # Still starting, so it cannot answer yet.
        self.startup.turn_off.side_effect = OSError('still running')
        for name in ('disable', 'remove'):
            with self.assertRaisesRegex(self.worlds.Notice, 'did not stop'):
                self.apply(name)
        self.assertNotEqual(self.state(), 'absent')

    def test_an_assistant_switch_asks_for_worlds_to_be_turned_off(self):
        control = module('desktop_control')
        with mock.patch.object(control.worlds, 'turned_on', return_value=True):
            for action in ('claude.openrouter', 'codex.subscription', 'claude.disconnect'):
                with self.assertRaisesRegex(control.Notice, 'Turn off Worlds'):
                    control.execute(self.home, self.home, action)
        on = mock.Mock(turned_on=lambda home: True)
        claude, offer = module('claude_desktop_switch'), module('codex_switch_offer')  # Also run outside the app.
        with mock.patch.object(claude, '_load', return_value=on), \
                self.assertRaisesRegex(claude.SwitchError, 'Turn off Worlds'):
            claude.switch(self.home)
        with mock.patch.object(offer._codex, 'codex_attachment', return_value=dict(inserted_block='x')), \
                mock.patch.multiple(offer, episode=lambda home: {}, _load=lambda *a: on):
            self.assertIsNone(offer.due(self.home, platform_name='linux'))

    def test_an_update_waits_for_the_person_and_keeps_the_running_choice(self):
        self.ready()
        for on in (False, True):
            if on:
                self.apply('enable')
            self.worlds._save(self.home, id='older')
            (self.root / 'older').mkdir()
            self.assertTrue(self.worlds.facts(self.home)['update'])
            starts = self.startup.turn_on.call_count
            self.apply('update')
            self.assertEqual(self.startup.turn_on.call_count, starts + on)
            self.assertEqual(self.state(), 'connected' if on else 'off')
            self.assertFalse((self.root / 'older').exists())

    def test_a_failed_or_cancelled_update_leaves_the_running_copy_alone(self):
        self.ready()
        self.apply('enable')
        before = (self.root / 'installed.json').read_text()
        self.install.side_effect = self.worlds.runtime.Cancelled
        self.assertEqual(self.apply('update')['outcome'], 'cancelled')
        self.install.side_effect = OSError('offline')
        with self.assertRaisesRegex(self.worlds.Notice, 'could not be downloaded'):
            self.apply('update')
        self.assertEqual((self.root / 'installed.json').read_text(), before)
        self.assertNotIn('/shutdown', self.connector.calls)

    def test_setup_sends_the_token_through_standard_input_only(self):
        self.apply('install')
        self.prompt.show.side_effect = ['worlds.example', 'secret-token', True, '/projects/sample']
        with mock.patch.object(self.worlds.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            self.assertEqual(self.apply('setup')['outcome'], 'done')
        self.assertEqual(run.call_args.args[0][2:], [
            'setup', '--server', 'https://worlds.example', '--token-stdin', '--project', '/projects/sample'])
        self.assertEqual(run.call_args.kwargs['input'], 'secret-token')
        self.assertTrue(self.prompt.show.call_args_list[1].kwargs['masked'])
        self.startup.turn_on.assert_not_called()

    def test_setup_can_be_cancelled_at_each_step_and_shows_the_connectors_reason(self):
        self.apply('install')
        with mock.patch.object(self.worlds.subprocess, 'run') as run:
            for answers in ([False], ['worlds.example', False], ['worlds.example', 'token', False],
                            ['worlds.example', 'token', True, False]):
                self.prompt.show.side_effect = answers
                self.assertEqual(self.apply('setup')['outcome'], 'cancelled')
            run.assert_not_called()
            for error, shown in (('The access token must have at least 20 characters.\n', 'at least 20'),
                                 ('Error: x\n    at file.ts:1\n', 'could not be saved')):
                self.prompt.show.side_effect = ['worlds.example', 'token', True, '/projects/sample']
                run.return_value = mock.Mock(returncode=1, stderr=error)
                with self.assertRaisesRegex(self.worlds.Notice, shown):
                    self.apply('setup')

    def test_changing_the_folder_of_a_running_service_restarts_it_and_keeps_the_token(self):
        self.ready()
        self.apply('enable')
        self.dialog.choose.return_value = 'project'
        self.prompt.show.side_effect = [True, '/projects/other']
        with mock.patch.object(self.worlds.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            self.apply('setup')
        self.assertEqual(run.call_args.args[0][2:], ['setup', '--project', '/projects/other'])
        self.assertEqual((self.startup.turn_off.call_count, self.startup.turn_on.call_count), (1, 2))

    def test_a_device_can_be_paired_and_removed(self):
        self.ready()
        with self.assertRaisesRegex(self.worlds.Notice, 'not running'):
            self.apply('pair')
        self.apply('enable')
        self.apply('pair')
        self.assertEqual(self.prompt.show.call_args.kwargs['code'], ['1'])
        self.dialog.choose.return_value = 'a/b'
        self.assertIn('no longer', self.apply('devices')['feedback'])
        self.assertEqual(self.connector.calls[-1], '/devices/remove/a%2Fb')

    def test_the_installer_offers_it_once_and_never_depends_on_it(self):
        self.home.mkdir()
        for answer, expected in ((True, True), (False, False), (None, False)):
            self.prompt.show.return_value = answer
            self.assertIs(self.worlds.offer(self.home), expected)
        self.assertIn('toggle', self.prompt.show.call_args.kwargs)
        self.worlds.after_setup(self.home)
        self.install.assert_not_called()  # Softcom AI itself was not installed.
        (self.home / 'current').write_text('1.0.0')
        self.prompt.show.reset_mock()
        self.assertFalse(self.worlds.offer(self.home))
        self.prompt.show.assert_not_called()
        self.install.side_effect = OSError('offline')
        self.worlds.after_setup(self.home)
        self.assertIn('Softcom AI is ready to use', self.dialog.message.call_args.args[0])
        self.install.side_effect = lambda root, cancelled: (root / 'copy').mkdir() or root / 'copy'
        self.worlds.after_setup(self.home)
        self.assertEqual(self.state(), 'setup')
        self.startup.turn_on.assert_not_called()

    def test_removing_or_updating_softcom_ai_ignores_an_absent_service(self):
        self.worlds.uninstall(self.home)
        self.worlds.refresh(self.home, 'python')
        self.startup.turn_off.assert_not_called()
        self.startup.refresh.assert_not_called()
        self.ready()
        self.worlds.refresh(self.home, 'python')
        self.startup.refresh.assert_not_called()
        self.apply('enable')
        self.startup.refresh.side_effect = OSError('blocked')
        self.worlds.refresh(self.home, 'python')  # An app update still finishes.
        self.startup.refresh.assert_called_once()


if __name__ == '__main__':
    unittest.main()
