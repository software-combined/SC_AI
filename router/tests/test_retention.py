"""Exercise cleanup with isolated, versioned installer trees."""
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

delivery = load('packaging/install_delivery.py')


class RetentionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.inventory = delivery._load('retention').inventory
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
        return self.home / tree / (version + ('-' + 'a'*16 if tree == 'setup' else ''))

    def make(self, tree, version):
        root = self.path(tree, version)
        root.mkdir(parents=True)
        if tree == 'setup':
            (root / 'installer.json').write_text(json.dumps(dict(version=version, sha256='a'*64)))
            (root / 'runtime').mkdir()
        else:
            (root / 'packaging').mkdir()
            (root / 'packaging/VERSION').write_text(version)
            (root / 'MANIFEST.json').write_text(json.dumps(dict(version=version)))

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
        script = self.path('control', '1.0.1') / 'running.py'
        script.write_text("import sys\nprint('ready', flush=True)\nsys.stdin.read()\n")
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
