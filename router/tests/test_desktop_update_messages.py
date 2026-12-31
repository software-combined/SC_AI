"""An update started from the app says what it is doing, what it waits for and what comes next."""
import contextlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_native_setup import module


class Notice(RuntimeError):
    pass


class UpdateMessageTests(unittest.TestCase):
    def setUp(self):
        self.update = module('desktop_update')
        self.versions, self.said, self.free = ['1.0.0'], [], [True]
        self.service = SimpleNamespace(current_version=lambda _: self.versions[-1], install_lock=self.lock)
        self.status = dict(update={})
        diagnostics = SimpleNamespace(_status_document=lambda _: self.status)
        self.enterContext(mock.patch.object(self.update, 'load', side_effect=dict(
            service=self.service, diagnostics=diagnostics).__getitem__))

    @contextlib.contextmanager
    def lock(self, home, name='install.lock', wait=0):
        self.waited = (name, wait)
        yield self.free[0]

    def run_update(self, *results):
        def start(rows=iter(results)):
            code, output, version = next(rows)
            if version:
                self.versions.append(version)
            return SimpleNamespace(returncode=code, stdout=output)
        return self.update.install(Path('/unused'), start, self.said.append, Notice)

    def refused(self, *results):
        with self.assertRaises(Notice) as caught:
            self.run_update(*results)
        text = str(caught.exception)
        self.assertNotRegex(text, r'busy|deferred|lock|\bexit\b')
        return text

    def test_a_finished_update_names_the_version(self):
        self.assertEqual(self.run_update((0, 'updated', '1.1.0')), 'Update finished. You now have version 1.1.0.')
        self.assertIn('opens again', self.said[0])

    def test_nothing_newer_is_not_called_an_update(self):
        self.assertIn('nothing newer', self.run_update((0, 'up to date', None)))

    def test_a_background_update_is_waited_for_and_then_retried(self):
        text = self.run_update((0, 'deferred: another update check is in progress\n', None), (0, 'updated', '1.1.0'))
        self.assertIn('1.1.0', text)
        self.assertEqual(self.waited, ('update.lock', 600))
        self.assertIn('Waiting for that to finish', self.said[1])

    def test_another_change_is_waited_for(self):
        self.run_update((0, 'deferred: another router operation is in progress\n', None), (0, 'updated', '1.1.0'))
        self.assertEqual(self.waited[0], 'install.lock')
        self.assertIn('starts straight after it', self.said[1])

    def test_a_wait_that_never_ends_says_what_to_do(self):
        self.free = [False]
        self.assertIn('choose Repair', self.refused((0, 'deferred: another update check is in progress\n', None)))

    def test_each_reason_has_its_own_next_step(self):
        for words, expected in self.update.DEFERRED:
            with self.subTest(words=words):
                self.assertIn(expected, self.refused((0, 'deferred: ' + words + '\n', None)))
        self.assertIn('within 4 hours', self.refused((0, 'deferred: something new\n', None)))
        self.assertIn('three times', self.refused((0, 'skipping 1.1.0: it failed three times\n', None)))

    def test_an_installer_error_uses_its_saved_reason(self):
        self.status = dict(update=dict(last_error='feed_unreachable'))
        self.assertIn('internet connection', self.refused((1, '', None)))
        self.status = dict(update=dict(last_error='feed_signature'))
        self.assertIn('safety check', self.refused((1, '', None)))
        self.status = dict(update=dict(required_action='repair'))
        self.assertIn('choose Repair', self.refused((1, '', None)))

    def test_every_deferral_of_the_installer_has_a_plain_reason(self):
        text = ''.join(path.read_text(encoding='utf-8')
                       for path in Path(self.update.__file__).parent.glob('*.py') if path.name != 'desktop_update.py')
        for words in [row[0] for row in self.update.DEFERRED] + [row[1] for row in self.update.LOCKS]:
            self.assertIn(words, text, 'the installer no longer prints this')


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.session = module('desktop_session')

    def follow(self, code, notes):
        return self.session.follow([sys.executable, '-c', code], notes.append)

    def test_progress_reaches_the_page_before_the_answer(self):
        notes = []
        answer = self.follow('import json\nfor row in (dict(progress="one"), dict(progress="two"), '
                             'dict(outcome="done")): print(json.dumps(row), flush=True)', notes)
        self.assertEqual((notes, answer), (['one', 'two'], dict(outcome='done')))
        for code in ('pass', 'print(\'{"progress": "one"}\')', 'print("[]")', 'print("text")'):
            with self.assertRaises(ValueError):
                self.follow(code, [])

    def test_only_an_update_reopens_the_window_late(self):
        with tempfile.TemporaryDirectory() as temporary:
            request = Path(temporary) / 'show'
            for text, age, kept in (('', 2, True), ('', 5, False), ('updates', 60, True), ('updates', 130, False)):
                request.write_text(text)
                os.utime(request, (1000, 1000))
                self.session.expire(request, 1000 + age)
                self.assertEqual(request.exists(), kept, (text, age))

    def test_a_reopened_window_shows_about_and_the_new_version(self):
        window, module_ = mock.Mock(refresh_harnesses=False), mock.Mock(ROUTES={'updates': 'About'})
        service = SimpleNamespace(current_version=lambda _: '1.1.0')
        state = dict(show=None, window=window, facts={}, busy=None, checked_update=None)
        with tempfile.TemporaryDirectory() as temporary, mock.patch.dict(sys.modules, tkinter=mock.Mock()), \
                mock.patch.object(self.session, 'load', side_effect=dict(
                    service=service, desktop_window=module_).__getitem__):
            request = Path(temporary) / 'show'
            request.write_text('updates')
            self.session.tick(state, request, None)
            self.assertFalse(request.exists())
        window.show.assert_called_once_with('About')
        self.assertIn('Update finished. You now have version 1.1.0.', window.pump.call_args.args)


if __name__ == '__main__':
    unittest.main()
