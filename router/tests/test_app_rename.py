"""An installed app takes its current name without breaking updates, recovery or removal."""
import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.test_native_setup import module


class RenameTests(unittest.TestCase):
    """The app was SCG Router, then Softcom Router; an update gives it the current name."""

    def test_windows_shortcuts_take_the_current_name_and_removal_covers_every_name(self):
        shortcuts = module('native_shortcuts')
        for old in shortcuts.OLD_NAMES:
            with self.subTest(old=old), tempfile.TemporaryDirectory() as temporary:
                menu = Path(temporary)
                for name in (old, 'Uninstall ' + old):
                    (menu / (name + '.lnk')).write_text(name)
                with mock.patch.object(shortcuts, '_start_menu', return_value=menu):
                    # During an update every step still uses the existing paths.
                    self.assertEqual(shortcuts._launcher(menu, 'Softcom AI.lnk'), menu / (old + '.lnk'))
                    with mock.patch.object(Path, 'rename', side_effect=PermissionError):
                        shortcuts.rename_windows()
                    self.assertEqual(shortcuts._launcher(menu, 'Softcom AI.lnk'), menu / (old + '.lnk'))
                    shortcuts.rename_windows()
                    shortcuts.rename_windows()
                    self.assertEqual({path.name: path.read_text() for path in menu.iterdir()},
                                     {'Softcom AI.lnk': old, 'Uninstall Softcom AI.lnk': 'Uninstall ' + old})
                    run = mock.Mock()
                    shortcuts._windows_remove(menu / 'home', run)
                    for name in ('SCG Router', 'Softcom Router', 'Softcom AI'):
                        for prefix in ('', 'Uninstall '):
                            self.assertIn(shortcuts._quote(menu / (prefix + name + '.lnk')),
                                          run.call_args.args[0][-1])

    def mac(self, shortcuts, root, run):
        with mock.patch.object(shortcuts.Path, 'home', return_value=root):
            shortcuts._mac_app(root / 'router-home', root / 'python3', run)

    def test_mac_app_is_renamed_in_place_without_its_old_executable(self):
        shortcuts = module('native_shortcuts')
        for old in (None, *shortcuts.OLD_NAMES):
            with self.subTest(old=old), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / 'router-home').mkdir()
                if old:
                    contents = root / 'Applications' / (old + '.app') / 'Contents'
                    (contents / 'MacOS').mkdir(parents=True)
                    (contents / 'MacOS' / old).write_text('old')
                    (contents / 'Info.plist').write_bytes(plistlib.dumps(
                        dict(CFBundleIdentifier=shortcuts.BUNDLE_ID, CFBundleExecutable=old)))
                for _ in range(2):
                    self.mac(shortcuts, root, mock.Mock())
                app, = (root / 'Applications').iterdir()
                self.assertEqual(app.name, 'Softcom AI.app')
                self.assertEqual([path.name for path in (app / 'Contents/MacOS').iterdir()], ['Softcom AI'])
                plist = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
                self.assertEqual([plist[key] for key in ('CFBundleName', 'CFBundleDisplayName',
                                                         'CFBundleExecutable', 'CFBundleIdentifier')],
                                 ['Softcom AI'] * 3 + [shortcuts.BUNDLE_ID])

    def test_mac_app_of_another_product_or_a_blocked_rename_is_left_in_place(self):
        shortcuts = module('native_shortcuts')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'router-home').mkdir()
            contents = root / 'Applications/Softcom Router.app/Contents'
            contents.mkdir(parents=True)
            (contents / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier='com.example')))
            with self.assertRaisesRegex(Exception, 'Softcom Router.app'):
                self.mac(shortcuts, root, mock.Mock())
            self.assertEqual([path.name for path in contents.iterdir()], ['Info.plist'])
            (contents / 'Info.plist').write_bytes(plistlib.dumps(
                dict(CFBundleIdentifier=shortcuts.BUNDLE_ID)))
            with mock.patch.object(Path, 'rename', side_effect=PermissionError):
                self.mac(shortcuts, root, mock.Mock())
            self.assertTrue((contents / 'MacOS/Softcom Router').is_file())
            self.assertFalse((root / 'Applications/Softcom AI.app').exists())

    def test_windows_startup_keeps_an_existing_entry(self):
        startup = module('desktop_startup')
        for name in ('SCG Router', 'Softcom Router', 'Softcom AI'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary, \
                    mock.patch.dict(os.environ, {'APPDATA': temporary}):
                directory = Path(temporary) / 'Microsoft/Windows/Start Menu/Programs/Startup'
                directory.mkdir(parents=True)
                self.assertEqual(startup.windows_target(), directory / 'Softcom AI.lnk')
                (directory / (name + '.lnk')).touch()
                self.assertEqual(startup.windows_target(), directory / (name + '.lnk'))

    def test_a_failed_mac_refresh_gives_the_app_its_older_name_back(self):
        shortcuts = module('native_shortcuts')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'router-home').mkdir()
            contents = root / 'Applications/Softcom Router.app/Contents'
            contents.mkdir(parents=True)
            (contents / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier=shortcuts.BUNDLE_ID)))
            with self.assertRaises(subprocess.CalledProcessError):
                self.mac(shortcuts, root, mock.Mock(side_effect=subprocess.CalledProcessError(1, 'sips')))
            self.assertEqual([path.name for path in (root / 'Applications').iterdir()], ['Softcom Router.app'])

    def test_windows_rename_waits_for_maintenance_by_the_installed_version(self):
        """The updater that installs this version checks the older names before it exits."""
        owner, service = module('windows_installation'), module('service')
        with tempfile.TemporaryDirectory() as temporary, \
                mock.patch.dict(os.environ, {'APPDATA': temporary}):
            home = Path(temporary) / 'home'
            home.mkdir()
            menu = owner.load('native_shortcuts')._start_menu()
            menu.mkdir(parents=True)
            old = {'Softcom Router.lnk': b'open', 'Uninstall Softcom Router.lnk': b'remove'}
            for name, content in old.items():
                (menu / name).write_bytes(content)
            found = lambda: {path.name: path.read_bytes() for path in menu.iterdir()}
            for marker in ('.router-removed', owner.JOURNAL):
                (home / marker).touch()
                with mock.patch.object(owner, 'restore', return_value='restored'):
                    owner.reconcile(home, service, None)
                self.assertEqual(found(), old)
                (home / marker).unlink()
            with service.install_lock(home):
                self.assertEqual(owner.reconcile(home, service, None), 'inactive')
            self.assertEqual(found(), old)
            self.assertEqual(owner.reconcile(home, service, None), 'inactive')
            self.assertEqual(found(), {'Softcom AI.lnk': b'open', 'Uninstall Softcom AI.lnk': b'remove'})

    def test_an_update_from_before_the_rename_creates_missing_shortcuts_under_an_older_name(self):
        shortcuts = module('native_shortcuts')
        names = ('Softcom Router.lnk', 'Uninstall Softcom Router.lnk')
        with tempfile.TemporaryDirectory() as temporary:
            menu = Path(temporary)
            def write(previous):
                return [shortcuts._new_link(menu, name, previous).name for name in shortcuts.WINDOWS_LINKS]
            old = ['SCG Router.lnk', 'Uninstall SCG Router.lnk']
            for previous in ('1.3.21.215', '1.7.32', '1.7.32.900'):
                self.assertEqual(write(previous), old)
            for previous in (None, '0.0.0', '1.7.33', '1.7.33.1', '1.8.0'):
                self.assertEqual(write(previous), list(shortcuts.WINDOWS_LINKS))
            (menu / names[0]).touch()  # One present, one deleted by the user.
            self.assertEqual(write('1.7.32'), [names[0], old[1]])
            (menu / old[1]).touch()
            # Every version up to 1.7.32 looks for SCG Router first, then Softcom Router.
            with mock.patch.object(shortcuts, '_start_menu', return_value=menu):
                shortcuts.rename_windows()
            self.assertEqual({path.name for path in menu.iterdir()}, set(shortcuts.WINDOWS_LINKS))
