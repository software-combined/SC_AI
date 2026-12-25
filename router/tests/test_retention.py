"""Exercise cleanup with isolated, versioned installer trees."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tests.loading import load
from tests.test_native_setup import resources

delivery = load('packaging/install_delivery.py')


class RetentionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.enterContext(patch.dict(os.environ, CODEX_HOME=str(self.home), CLAUDE_CONFIG_DIR=str(self.home)))
        self.inventory = delivery._load('retention').inventory
        self.read_jobs = self.inventory.jobs
        self.read_processes = self.inventory.processes
        self.jobs = self.enterContext(patch.object(self.inventory, 'jobs', return_value=[]))
        self.processes = self.enterContext(patch.object(self.inventory, 'processes', return_value=[]))
        self.backend = Mock()
        self.backend.pinned_release.return_value = ()
        for version in ('1.0.1', '1.0.2', '1.0.3', '1.0.9', '1.0.10'):
            for tree in ('releases', 'control', 'setup'):
                self.make(tree, version)
        for name, tree in [('current', 'releases'), ('control-version', 'control'), ('setup-current', 'setup')]:
            (self.home / name).write_text(self.path(tree, '1.0.10').name)

    def path(self, tree, version):
        digest = hashlib.sha256(b'packaged-router').hexdigest()[:16]
        return self.home / tree / (version + ('-' + digest if tree == 'setup' else ''))

    def make(self, tree, version):
        root = self.path(tree, version)
        if tree == 'setup':
            root = resources(root, version) / 'router'
        else:
            (root / 'packaging').mkdir(parents=True)
            (root / 'packaging/VERSION').write_text(version)
            (root / 'packaging/install.py').write_text("import sys\nprint('ready', flush=True)\nsys.stdin.read()\n")
        files = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in (root / 'packaging').iterdir()}
        (root / 'MANIFEST.json').write_text(json.dumps(dict(version=version, files=files)))

    def install(self, rc=0):
        args = SimpleNamespace(home=self.home, dry_run=False)
        def complete(record):
            record.update(installed_version='1.0.10', backend=self.backend)
            return rc
        with patch.object(delivery, 'finish'), patch.object(delivery, '_record_install'):
            self.assertEqual(delivery.run_install(args, complete, run=None, fetch=None), rc)

    @unittest.skipIf(os.name == 'nt', 'POSIX installer fixture')
    def test_local_package_upgrade_without_native_download_map(self):
        from tests.test_install_lifecycle import _run_install

        rc, *_ = _run_install(self, self.home, self.home, '1.0.11')
        self.assertEqual(rc, 0)
        self.assertEqual((self.home / 'current').read_text().strip(), '1.0.11')
        for tree in ('control', 'setup', 'releases'):
            self.assertFalse(self.path(tree, '1.0.1').exists())
            self.assertTrue(self.path(tree, '1.0.10').exists())

    def test_automatic_cleanup_after_success(self):
        self.install()
        for tree in ('releases', 'control', 'setup'):
            self.assertEqual(set((self.home / tree).iterdir()),
                             {self.path(tree, v) for v in ('1.0.3', '1.0.9', '1.0.10')})

    def test_pins_are_additional_and_rechecked(self):
        old = self.path('setup', '1.0.1')
        self.jobs.return_value = [str(old / 'runtime/python')]
        self.backend.pinned_release.return_value = ('1.0.2',)
        self.install()
        self.assertTrue(old.exists())
        self.assertTrue(self.path('releases', '1.0.2').exists())
        self.assertTrue(self.path('control', '1.0.2').exists())
        self.assertTrue(self.path('setup', '1.0.3').exists())
        self.jobs.return_value = []
        self.backend.pinned_release.return_value = ()
        self.install()
        self.assertFalse(old.exists())
        self.assertFalse(self.path('releases', '1.0.2').exists())

    def test_independent_pointers_and_numeric_order(self):
        (self.home / 'control-version').write_text('1.0.1')
        (self.home / 'setup-current').write_text(self.path('setup', '1.0.2').name)
        self.processes.return_value = [r'C:\Example\releases\1.0.10\run.py']
        self.install()
        self.assertFalse(self.path('releases', '1.0.1').exists())
        for tree, active in [('control', '1.0.1'), ('setup', '1.0.2')]:
            self.assertEqual(set((self.home / tree).iterdir()),
                             {self.path(tree, v) for v in (active, '1.0.9', '1.0.10')})

    def test_windows_process_and_saved_callback(self):
        self.processes.return_value = [r'"C:\Some Folder\CONTROL\1.0.1\packaging\install.py"']
        callback = self.home / 'claude-profile-hook-receipt.json'
        old = self.path('setup', '1.0.2')
        callback.write_text(json.dumps({'command': str(old / 'runtime/python')}))
        self.install()
        self.assertTrue(self.path('control', '1.0.1').exists())
        self.assertTrue(old.exists())
        self.assertFalse(self.path('control', '1.0.2').exists())

    def test_slow_windows_inventory_must_complete_before_cleanup(self):
        busy, obsolete = (self.path('releases', v) for v in ('1.0.1', '1.0.2'))
        shell = delivery._load('windows_shell')

        def inventory(script, *, timeout, **kwargs):
            if delay > timeout:
                raise subprocess.TimeoutExpired('powershell', timeout)
            return SimpleNamespace(stdout=str(busy / 'packaging/install.py'))

        self.processes.side_effect = self.read_processes
        with patch.object(self.inventory, 'sys', SimpleNamespace(platform='win32')), \
                patch.object(self.inventory, 'locked', return_value=False), \
                patch.object(shell, 'run_script', side_effect=inventory):
            delay = 61
            self.install()
            self.assertTrue(busy.exists() and obsolete.exists())
            delay = 20
            self.install()
            self.assertTrue(busy.exists())
            self.assertFalse(obsolete.exists())

    def test_preserve_unrecognised_and_modified_files_in_obsolete_packages(self):
        old = self.path('setup', '1.0.1')
        (old / 'runtime/local.txt').write_text('keep')
        modified = self.path('control', '1.0.1') / 'packaging/install.py'
        modified.write_text('local edit')
        self.install()
        self.assertTrue(old.exists())
        self.assertTrue(modified.exists())
        self.assertFalse(self.path('setup', '1.0.2').exists())
        self.assertFalse(self.path('control', '1.0.2').exists())

    def test_cached_spend_plugin_and_live_callback_pin_their_interpreters(self):
        old, older = (self.path('setup', v) for v in ('1.0.2', '1.0.1'))
        cache = self.home / 'plugins/cache/scg-agent-plugins/scg-chat-spend/1.0.0'
        cache.mkdir(parents=True)
        (cache / 'codex-mcp.json').write_text(json.dumps({'command': str(old / 'runtime/python')}))
        (self.home / 'claude-profile-hook-receipt.json').write_text('{}')
        (self.home / 'settings.json').write_text(json.dumps({'hooks': {'command': str(older / 'runtime/python')}}))
        self.install()
        self.assertTrue(old.exists())
        self.assertTrue(older.exists())
        self.assertFalse(self.path('control', '1.0.1').exists())

    @unittest.skipIf(os.name == 'nt', 'POSIX desktop launchers')
    def test_mac_and_linux_launchers_keep_their_pinned_runtime(self):
        old = self.path('setup', '1.0.1')
        for platform, target in [('darwin', 'Applications/Switch Codex.app/Contents/MacOS/Switch Codex'),
                                 ('darwin', 'Applications/Softcom AI.app/Contents/MacOS/Softcom AI'),
                                 ('darwin', 'Applications/Softcom AI.app/Contents/MacOS/Softcom Router'),
                                 ('linux', 'applications/scg-router-claude-switch.desktop')]:
            file = self.home / target
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(str(old / 'runtime/python'))
            with self.subTest(platform=platform), patch.object(Path, 'home', return_value=self.home), \
                    patch.dict(os.environ, XDG_DATA_HOME=str(self.home), XDG_CONFIG_HOME=str(self.home)), \
                    patch.object(self.inventory, 'sys', SimpleNamespace(platform=platform)), \
                    patch.object(self.inventory, '_output', return_value=''), \
                    patch.object(subprocess, 'run', return_value=SimpleNamespace(returncode=1)):
                self.assertIn(str(old / 'runtime/python'), list(self.read_jobs()))

    def test_native_install_icon_is_optional_after_feed_upgrade(self):
        old = self.path('setup', '1.0.1')
        unknown = self.path('setup', '1.0.2')
        (old / 'router.icns').write_bytes(b'icon')
        (unknown / 'router.icns').mkdir()
        with patch.object(delivery._load('retention'), 'sys', SimpleNamespace(platform='darwin', executable='python')):
            self.install()
        self.assertFalse(old.exists())
        self.assertTrue(unknown.exists())

    def test_repair_copies_do_not_count_as_extra_rollback_versions(self):
        import shutil

        previous = self.path('setup', '1.0.9')
        repair = previous.with_name(previous.name + '-repair-' + 'b'*12)
        shutil.copytree(previous, repair)
        self.install()
        self.assertTrue(self.path('setup', '1.0.3').exists())
        self.assertFalse(self.path('setup', '1.0.2').exists())

    @unittest.skipUnless(sys.platform == 'linux', 'Linux process visibility')
    def test_open_file_in_invisible_process_keeps_whole_tree(self):
        # No process paths were returned. A separate process still holds a file.
        busy = self.path('setup', '1.0.1')
        with (busy / 'installer.json').open() as source, subprocess.Popen(
                [sys.executable, '-c', "import sys; print('ready', flush=True); sys.stdin.read()"],
                pass_fds=(source.fileno(),), stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            try:
                source.close()
                self.assertEqual(child.stdout.readline(), b'ready\n')
                self.install()
                self.assertTrue((busy / 'runtime').is_dir())
                self.assertTrue((busy / 'installer.json').is_file())
            finally:
                child.communicate(timeout=5)
        self.install()
        self.assertFalse(busy.exists())

    def test_locked_directory_is_skipped_as_a_unit(self):
        busy = self.path('setup', '1.0.1')
        with patch.object(self.inventory, 'locked', side_effect=lambda p: p == busy):
            self.install()
        self.assertTrue((busy / 'installer.json').exists())
        self.assertFalse(self.path('setup', '1.0.2').exists())
        self.install()
        self.assertFalse(busy.exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows file sharing')
    def test_windows_open_file_protects_the_whole_setup(self):
        busy = self.path('setup', '1.0.1')
        with (busy / 'installer.json').open():
            self.install()
            self.assertTrue((busy / 'runtime').is_dir())
        self.install()
        self.assertFalse(busy.exists())

    def test_failed_install_pending_recovery_and_unavailable_inventory(self):
        old = self.path('control', '1.0.1')
        self.install(rc=1)
        self.assertTrue(old.exists())
        journal = self.home / 'installation-pending.json'
        journal.touch()
        self.install()
        self.assertTrue(old.exists())
        journal.unlink()
        self.processes.side_effect = OSError('unavailable')
        self.install()
        self.assertTrue(old.exists())

    def test_unknown_folders_damaged_metadata_and_partial_copies_survive(self):
        old = self.path('control', '1.0.1')
        (old / 'MANIFEST.json').write_text('{}')
        partial = self.home / 'releases/1.0.0.partial'
        partial.mkdir()
        other = self.home / 'setup/manual-backup'
        other.mkdir()
        (self.home / 'setup-current').write_text('missing')
        self.install()
        for folder in (old, partial, other, self.path('setup', '1.0.1')):
            self.assertTrue(folder.exists())
        self.assertFalse(self.path('control', '1.0.2').exists())

    @unittest.skipIf(os.name == 'nt', 'Requires unprivileged symlinks')
    def test_linked_parent_and_linked_version_are_never_traversed(self):
        moved = self.home / 'outside'
        (self.home / 'control').rename(moved)
        (self.home / 'control').symlink_to(moved, target_is_directory=True)
        old = self.path('setup', '1.0.1')
        old.rename(self.home / 'saved')
        old.symlink_to(self.home / 'saved', target_is_directory=True)
        self.install()
        self.assertTrue((moved / '1.0.1').is_dir())
        self.assertTrue(old.is_symlink())
        self.assertTrue((self.home / 'saved/installer.json').is_file())

    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux process inventory')
    def test_real_process_pins_script_and_open_file_until_exit(self):
        self.processes.side_effect = self.inventory._linux_processes
        script = self.path('control', '1.0.1') / 'packaging/install.py'
        old = self.path('setup', '1.0.2')
        with (old / 'installer.json').open(), subprocess.Popen(
                [sys.executable, script], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            try:
                self.assertEqual(child.stdout.readline(), b'ready\n')
                self.install()
                self.assertTrue(script.exists())
                self.assertTrue(old.exists())
                self.assertFalse(self.path('control', '1.0.2').exists())
            finally:
                child.communicate(timeout=5)
        self.install()
        self.assertFalse(script.exists())
        self.assertFalse(old.exists())
