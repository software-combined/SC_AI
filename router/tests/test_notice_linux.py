"""Exercise Linux notice consent and profile ownership without touching desktop apps."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tests.test_native_setup import module


@unittest.skipUnless(sys.platform == 'linux' and hasattr(os, 'pidfd_open'), 'Linux process handles')
class LinuxNoticeTests(unittest.TestCase):
    def setUp(self):
        self.worker = module('notice_linux')
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, XDG_CONFIG_HOME=str(self.home)))
        self.lock = self.home / 'Codex/SingletonLock'
        self.lock.parent.mkdir()
        self.ask = self.enterContext(mock.patch.object(self.worker, 'present', return_value=True))
        self.launch = self.enterContext(mock.patch.object(self.worker.subprocess, 'Popen'))
        self.send = self.enterContext(mock.patch.object(self.worker.signal, 'pidfd_send_signal'))
        self.desktop = self.worker.load('desktop_linux')
        self.enterContext(mock.patch.object(self.desktop, 'app_identity',
                                            return_value=dict(exe='/app/ChatGPT', desktop_id='chatgpt')))
        self.enterContext(mock.patch.object(self.desktop, 'codex_copy', return_value=False))

    def test_retained_worker_carries_title_and_names_as_data(self):
        resources = self.home / 'setup/sample'
        worker = resources / 'router/packaging/notice_linux.py'
        worker.parent.mkdir(parents=True)
        worker.touch()
        (self.home / 'setup-current').write_text('sample')
        notice = module('notice')
        with mock.patch.object(notice._load('notice_linux'), 'metadata', return_value={'runtime_exec': 'python'}):
            cmd = notice.dialog_command('1.0.1', 'linux', home=self.home, names=['Example $name'])
        self.assertEqual(cmd, [str(resources / 'runtime/python'), '-I', '-B', str(worker),
                               str(self.home), 'Softcom Router', 'codex', 'Example $name'])

    def test_closed_foreign_or_wrong_executable_has_no_restart_button(self):
        for owner in (None, 'remote-machine-42', '%s-%d' % (socket.gethostname(), os.getpid())):
            self.lock.unlink(missing_ok=True)
            if owner:
                self.lock.symlink_to(owner)
            self.worker.offer(self.home, 'codex', ['Example'])
            self.assertEqual(len(self.ask.call_args.args), 2)
            self.assertEqual(self.ask.call_args.args[1], 'New models available\n\nExample\n\n'
                             'If your harness is open, restart it to make the new models available '
                             'in the model selector.')
        self.send.assert_not_called()
        self.launch.assert_not_called()

    def test_later_and_changed_owner_do_not_send_a_signal(self):
        target = (os.getpid(), 1, ('unused',))
        self.ask.side_effect = [False, True, True]
        with mock.patch.object(self.worker, 'owner', side_effect=[target, target, None]):
            self.worker.offer(self.home, 'both', ['Example'])
            self.assertEqual(self.ask.call_count, 1)
            self.assertNotIn('separately', self.ask.call_args.args[1])
            self.assertIn('If your harness is open', self.ask.call_args.args[1])
            self.worker.offer(self.home, 'codex', [])
            self.assertNotIn('new models', self.ask.call_args_list[1].args[1])
        self.ask.assert_called_with(self.home, self.worker.MANUAL)
        self.send.assert_not_called()
        self.launch.assert_not_called()

    def test_shutdown_timeout_does_not_force_quit_or_launch(self):
        target = (os.getpid(), 1, ('unused',))
        with mock.patch.object(self.worker, 'owner', return_value=target), \
                mock.patch.object(self.worker.select, 'poll') as poll:
            poll.return_value.poll.return_value = []
            self.worker.offer(self.home, 'codex', ['Example'])
        self.send.assert_called_once()
        self.launch.assert_not_called()
        self.ask.assert_called_with(self.home, self.worker.MANUAL)

    def test_launch_failure_and_missing_new_owner_show_manual_steps(self):
        target = (os.getpid(), 1, ('unused',))
        for error in (OSError(), None):
            self.launch.side_effect = error
            with mock.patch.object(self.worker, 'owner', return_value=target), \
                    mock.patch.object(self.worker.select, 'poll'), \
                    mock.patch.object(self.worker.time, 'monotonic', side_effect=[0, 21]):
                self.worker.offer(self.home, 'codex', [])
            self.ask.assert_called_with(self.home, self.worker.MANUAL)
        self.assertEqual(self.launch.call_count, 2)


@unittest.skipUnless(sys.platform == 'linux' and hasattr(os, 'pidfd_open'), 'Linux process handles')
class ProfileRestartTests(unittest.TestCase):
    def test_accepted_restart_exits_only_profile_owner_then_checks_new_owner(self):
        worker = module('notice_linux')
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, XDG_CONFIG_HOME=str(home)))
        lock = home / 'Codex/SingletonLock'
        lock.parent.mkdir()
        # Ubuntu's multicall coreutils selects the command by executable filename.
        executable = home / 'sleep'
        shutil.copy('/bin/sleep', executable)
        spawn = subprocess.Popen

        def start():
            app = spawn([str(executable), '30'])
            self.addCleanup(app.wait)
            self.addCleanup(app.terminate)
            return app

        def bind(app):
            lock.unlink(missing_ok=True)
            lock.symlink_to('%s-%d' % (socket.gethostname(), app.pid))

        original, other = start(), start()
        bind(original)
        desktop = worker.load('desktop_linux')
        self.enterContext(mock.patch.object(desktop, 'app_identity', return_value={'exe': '/app/ChatGPT'}))
        self.enterContext(mock.patch.object(desktop, 'codex_copy', side_effect=lambda path: path == str(executable)))
        self.enterContext(mock.patch.object(worker, 'EXTRA', home / 'extra'))
        worker.EXTRA.touch(mode=0o700)

        def reopen(command, **options):
            self.assertEqual(command, (str(worker.EXTRA),))
            self.assertIsNotNone(original.poll())
            replacement = start()
            bind(replacement)
            return replacement

        with mock.patch.object(worker.subprocess, 'Popen', side_effect=reopen) as launch, \
                mock.patch.object(worker, 'present', return_value=True) as ask:
            worker.offer(home, 'codex', ['Example'])
        self.assertIsNone(other.poll())
        launch.assert_called_once()
        ask.assert_called_once()
        self.assertEqual(ask.call_args.args[-1], ('Restart Codex', 'Later'))
