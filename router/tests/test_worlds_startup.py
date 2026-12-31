"""Sign-in start-up, the private copy and what a release carries for Worlds."""
import hashlib
import io
import json
import os
import plistlib
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tests import loading
from tests.test_native_setup import module

ROOT = Path(__file__).resolve().parents[1]


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.startup = loading.load(ROOT / 'packaging/platforms/worlds.py', 'test_worlds_startup')
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home, self.user = self.base / 'router', self.base / 'user'
        self.home.mkdir()
        self.enterContext(mock.patch.dict(os.environ, {
            'XDG_CONFIG_HOME': str(self.user / '.config'), 'APPDATA': str(self.user / 'AppData')}))
        self.enterContext(mock.patch.object(Path, 'home', return_value=self.user))
        self.run = mock.Mock(return_value=mock.Mock(returncode=0, stdout=''))

    def programs(self):
        return self.home / 'my copy/node', self.home / 'my copy/cli.ts', self.home / 'python'

    def test_linux_restarts_only_after_a_failure(self):
        unit = self.user / '.config/systemd/user/softcom-worlds.service'
        programs = ('/my copy/node', '/my copy/cli.ts', '/python')
        self.startup.turn_on(self.home, *programs, self.run, 'linux')
        text = unit.read_text()
        self.assertIn('ExecStart="/my copy/node" "/my copy/cli.ts" run\n', text)
        self.assertIn('Restart=on-failure\n', text)
        self.run.assert_any_call(['systemctl', '--user', 'enable', '--now', unit.name], **self.run.call_args.kwargs)
        self.startup.turn_off(self.home, self.run, 'linux')
        self.assertFalse(unit.exists())
        self.run.reset_mock()
        self.startup.turn_off(self.home, self.run, 'linux')
        self.run.assert_not_called()

    @unittest.skipIf(os.name == 'nt', 'launchd needs a POSIX user id')
    def test_mac_restarts_only_after_a_failure(self):
        launchd = self.startup._load('launchd')
        path = self.user / 'Library/LaunchAgents/com.softwarecombined.worlds.plist'
        with mock.patch.object(launchd, 'reload_job', return_value=True) as reload_job, \
                mock.patch.object(launchd, 'unload', side_effect=[False, True]):
            self.startup.turn_on(self.home, *self.programs(), self.run, 'darwin')
            doc = plistlib.loads(path.read_bytes())
            self.assertEqual(doc['ProgramArguments'], [*map(str, self.programs()[:2]), 'run'])
            self.assertEqual(doc['KeepAlive'], {'SuccessfulExit': False})
            reload_job.assert_called_once()
            with self.assertRaises(OSError):
                self.startup.turn_off(self.home, self.run, 'darwin')
            self.assertTrue(path.exists())  # Still running, so its entry stays.
            self.startup.turn_off(self.home, self.run, 'darwin')
            self.assertFalse(path.exists())
            reload_job.return_value = False
            with self.assertRaises(OSError):
                self.startup.turn_on(self.home, *self.programs(), self.run, 'darwin')

    def test_windows_starts_without_a_console_and_follows_app_updates(self):
        (self.home / 'pythonw.exe').touch()
        shell = mock.patch.object(self.startup._load('windows_shell'), 'executable', return_value='powershell.exe')
        with mock.patch.object(self.startup.subprocess, 'Popen') as popen, shell:
            self.startup.turn_on(self.home, *self.programs(), self.run, 'win32')
            started = [str(self.home / name) for name in ('pythonw.exe', 'worlds_launch.py')]
            self.assertEqual(popen.call_args.args[0], started)
            script = self.run.call_args.args[0][-1]
            self.assertIn('Softcom AI Worlds.lnk', script)
            self.assertIn('ownership', script)
            self.assertTrue((self.home / 'worlds_launch.py').is_file())
            newer = self.base / 'newer'
            newer.mkdir()
            (newer / 'pythonw.exe').touch()
            self.startup.refresh(self.home, newer / 'python.exe', self.run, 'win32')
            self.assertIn(str(newer / 'pythonw.exe'), self.run.call_args.args[0][-1])
            popen.assert_called_once()  # An app update never restarts agents.
            self.startup.turn_off(self.home, self.run, 'win32')
            self.assertIn('Remove-Item', self.run.call_args.args[0][-1])

    def run_launcher(self):
        launcher = loading.load(self.home / 'worlds_launch.py', 'test_worlds_launch')
        # The real launcher exits here. Importing it keeps its process lock open.
        os.close(launcher.lock)

    def launch(self, codes, enabled=True):
        (self.home / 'worlds').mkdir(exist_ok=True)
        (self.home / 'worlds/installed.json').write_text(json.dumps(dict(id='copy', enabled=enabled)))
        (self.home / 'worlds_launch.py').write_bytes((ROOT / 'packaging/worlds_launch.py').read_bytes())
        with mock.patch('subprocess.Popen', side_effect=[
                mock.Mock(returncode=code, poll=mock.Mock(return_value=code)) for code in codes]) as start, \
                mock.patch('time.sleep') as sleep:
            self.run_launcher()
        return start.call_count, sleep.call_count

    def test_windows_launcher_restarts_after_a_failure_and_ends_with_the_service(self):
        self.user.mkdir()
        self.assertEqual(self.launch([1, 3, 0]), (3, 2))
        self.assertEqual(self.launch([], enabled=False), (0, 0))

    def test_windows_launcher_ends_a_connector_that_ignores_being_turned_off(self):
        self.user.mkdir()
        self.launch([], enabled=False)
        state = self.home / 'worlds/installed.json'
        state.write_text(json.dumps(dict(id='copy', enabled=True)))
        child, seconds = mock.Mock(pid=42, returncode=1, poll=mock.Mock(return_value=None)), []

        def tick(_):
            seconds.append(1)
            self.assertLess(len(seconds), 100)
            if len(seconds) == 5:
                state.write_text(json.dumps(dict(id='copy', enabled=False)))
        with mock.patch('subprocess.Popen', return_value=child), mock.patch('time.sleep', side_effect=tick), \
                mock.patch('subprocess.run', side_effect=lambda *a, **k: setattr(child.poll, 'return_value', 1)) as end:
            self.run_launcher()
        self.assertEqual(end.call_args.args[0], ['taskkill', '/PID', '42', '/T', '/F'])
        self.assertGreater(len(seconds), 30)

    def test_windows_is_not_off_until_the_launcher_has_ended(self):
        with self.startup._load('service').install_lock(self.home, self.startup.RUNNING) as held, \
                mock.patch.object(self.startup, 'STOP_SECONDS', -20), mock.patch.object(self.startup, '_shortcut'):
            self.assertTrue(held)
            with self.assertRaises(OSError):
                self.startup.turn_off(self.home, self.run, 'win32')


class CopyTests(unittest.TestCase):
    def setUp(self):
        self.runtime = module('worlds_runtime')
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def pin(self, name, blob, sha256=None):
        (self.root / 'web').mkdir(exist_ok=True)
        (self.root / 'web' / name).write_bytes(blob)
        lock = self.root / 'lock.json'
        lock.write_text(json.dumps(dict(source=(self.root / 'web').as_uri() + '/', targets={
            self.runtime.target(): dict(archive=name, sha256=sha256 or hashlib.sha256(blob).hexdigest())})))
        self.enterContext(mock.patch.object(self.runtime, 'RUNTIME', lock))

    def node(self, name='node.tar.gz'):
        blob, member = io.BytesIO(), 'node-v1/' + ('node.exe' if name.endswith('.zip') else 'bin/node')
        if name.endswith('.zip'):
            with zipfile.ZipFile(blob, 'w') as stream:
                stream.writestr(member, 'node')
        else:
            with tarfile.open(fileobj=blob, mode='w:gz') as stream:
                info = tarfile.TarInfo(member)
                info.size = 4
                stream.addfile(info, io.BytesIO(b'node'))
        return blob.getvalue()

    def test_both_archive_layouts_install_without_package_scripts(self):
        for name in ('node.tar.gz', 'node.zip'):
            with self.subTest(name):
                copies = self.root / name.replace('.', '-')
                copies.mkdir()
                self.pin(name, self.node(name))
                run = mock.Mock(return_value=mock.Mock(returncode=0))
                folder = self.runtime.install(copies, run=run)
                node, _, connector = self.runtime.programs(folder)
                self.assertTrue(node.is_file() and connector.is_file())
                self.assertIn('--ignore-scripts', run.call_args.args[0])
                self.assertEqual([path.name for path in copies.iterdir()], [folder.name])
                self.assertEqual(self.runtime.install(copies, run=None), folder)

    def test_a_wrong_download_failed_packages_or_a_cancel_leaves_nothing(self):
        copies = self.root / 'copies'
        copies.mkdir()
        good = mock.Mock(return_value=mock.Mock(returncode=0))
        for sha256, run, cancelled, error in (
                ('0' * 64, good, lambda: False, ValueError),
                (None, mock.Mock(return_value=mock.Mock(returncode=1)), lambda: False, ValueError),
                (None, good, lambda: True, self.runtime.Cancelled)):
            self.pin('node.tar.gz', self.node(), sha256)
            with self.assertRaises(error):
                self.runtime.install(copies, cancelled, run)
            self.assertEqual(list(copies.iterdir()), [])
        good.assert_not_called()

    def test_a_locked_copy_stays_whole(self):
        for name in ('new', 'older', 'old-older'):
            (self.root / name).mkdir()
            (self.root / name / 'file').touch()
        with mock.patch.object(Path, 'rename', side_effect=PermissionError):
            self.runtime.prune(self.root, self.root / 'new')
        self.assertTrue((self.root / 'older/file').is_file())
        self.runtime.prune(self.root, self.root / 'new')
        self.assertEqual([path.name for path in self.root.iterdir()], ['new'])

    def test_a_cancelled_setup_does_not_go_on_to_install_worlds(self):
        setup, worlds = module('native_setup'), mock.Mock()
        real = setup.load
        with mock.patch.object(setup, 'metadata'), mock.patch.object(setup, 'environment', return_value={}), \
                mock.patch.object(setup, 'load', side_effect=lambda name: worlds if name == 'worlds_service'
                                  else real(name)), mock.patch.object(setup, 'onboard') as onboard:
            for result, calls in ((None, 0), (1, 0), (0, 1)):
                onboard.return_value = result
                self.assertEqual(setup.main(['--resources', str(self.root), '--home', str(self.root),
                                             '--action', 'install', '--worlds', 'add']), result or 0)
                self.assertEqual(worlds.after_setup.call_count, calls)

    def test_a_changed_file_or_runtime_is_a_new_version(self):
        before = self.runtime.identity()
        self.assertEqual(before, self.runtime.identity())
        self.pin('node.tar.gz', b'other')
        self.assertNotEqual(before, self.runtime.identity())

    def test_every_platform_is_pinned_and_the_release_carries_the_connector(self):
        lock = json.loads((ROOT / 'packaging/worlds-runtime.json').read_text())
        stage = loading.load(ROOT / 'packaging/native/native_stage.py', 'test_worlds_stage')
        self.assertEqual(set(lock['targets']), set(stage.TARGETS))
        for row in lock['targets'].values():
            self.assertRegex(row['archive'], r'^node-v%s-.*\.(zip|tar\.gz)$' % lock['node'])
            self.assertRegex(row['sha256'], '^[0-9a-f]{64}$')
        release = loading.load(ROOT / 'packaging/release.py', 'test_worlds_release')
        bundled = {name for name in release.bundle_files(ROOT) if name.startswith('worlds/')}
        self.assertEqual(bundled, {'worlds/' + name for name in self.runtime.files(self.runtime.source())})
        for name in bundled | {'packaging/worlds_service.py', 'packaging/platforms/worlds.py'}:
            self.assertTrue(release.source_file(ROOT, name).is_file())


if __name__ == '__main__':
    unittest.main()
