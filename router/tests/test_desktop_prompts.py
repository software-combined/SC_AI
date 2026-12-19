"""Desktop presentation must not change credential handling or cancellation."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from ai_router import key_dialog, key_prompt, work_account
from tests.test_native_setup import module


class DesktopPromptTests(unittest.TestCase):
    def setUp(self):
        self.prompt = key_dialog.owner().desktop_prompt()
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {'ROUTER_HOME': str(self.home)}))
        self.run = self.enterContext(patch.object(self.prompt.subprocess, 'run'))

    def test_masked_entry_only_returns_through_captured_output(self):
        self.run.return_value = subprocess.CompletedProcess([], 0, '"synthetic-only"')
        self.assertEqual(key_dialog.collect('native'), {'key': 'synthetic-only'})
        self.run.assert_called_once()
        self.assertNotIn('synthetic-only', str(self.run.call_args))
        kwargs = self.run.call_args.kwargs
        self.assertTrue(kwargs['capture_output'])
        self.assertEqual(kwargs['timeout'], key_dialog.TIMEOUT_S)
        request = json.loads(kwargs['input'])
        self.assertEqual(request['key'], 'OpenRouter')
        self.assertEqual(request['preference'], str(self.home / 'desktop-appearance'))
        self.assertEqual(list(self.home.iterdir()), [])

    def test_cancel_and_invalid_results_never_retry_or_submit(self):
        for reply in [subprocess.CompletedProcess([], 1, ''), subprocess.CompletedProcess([], 0, 'invalid'),
                      subprocess.CompletedProcess([], 0, 'true'), subprocess.CompletedProcess([], 4, '"unknown"'),
                      subprocess.TimeoutExpired('prompt', 900)]:
            self.run.reset_mock()
            self.run.side_effect = [reply]
            post, browser = Mock(), Mock()
            self.assertEqual(key_prompt.run_window('http://127.0.0.1:1/t/setup/n', tool_path='native',
                                                   opener=browser, post=post), 2)
            self.run.assert_called_once()
            post.assert_not_called()
            browser.assert_not_called()

    def test_work_account_choices_are_allowlisted(self):
        for value, expected in [('key', work_account.MANUAL), ('invalid', work_account.CANCELLED)]:
            self.run.return_value = subprocess.CompletedProcess([], 0, json.dumps(value))
            issue = Mock()
            self.assertIs(work_account.collect('native', sys.platform, issue=issue), expected)
            issue.assert_not_called()

    def test_unavailable_before_display_can_fall_back(self):
        self.run.side_effect = [subprocess.CompletedProcess([], self.prompt._UNAVAILABLE, ''),
                                subprocess.CompletedProcess([], 0, 'synthetic-only', '')]
        self.assertEqual(key_dialog.collect('native'), {'key': 'synthetic-only'})
        self.assertEqual(self.run.call_count, 2)

    def test_tk_alone_can_reach_manual_entry(self):
        with patch.object(key_dialog.dialog_tool, 'tool', return_value=None), \
                patch.object(key_dialog.importlib.util, 'find_spec', return_value=object()), \
                patch.dict(os.environ, {'DISPLAY': 'synthetic'}):
            tool = key_dialog.tool()
            self.assertIsNotNone(tool)
            self.run.return_value = subprocess.CompletedProcess([], 0, '"synthetic-only"')
            self.assertEqual(key_dialog.collect(tool), {'key': 'synthetic-only'})

    def test_setup_chooser_and_information_use_theme(self):
        native = module('native_dialog')
        with patch.object(native.dialog, 'desktop_home', self.home):
            self.run.side_effect = [subprocess.CompletedProcess([], 0, '"resume"'),
                                    subprocess.CompletedProcess([], 0, 'true')]
            self.assertEqual(native.choose('Setup?', [('resume', 'Repair')]), 'resume')
            self.assertTrue(native.message('Finished'))
        messages = [json.loads(c.kwargs['input']) for c in self.run.call_args_list]
        self.assertEqual(messages[0]['options'], [['resume', 'Repair']])
        self.assertEqual(messages[1]['labels'], ['OK'])

    def test_progress_requires_startup_before_sign_in(self):
        child = Mock()
        child.stdout.readline.return_value = ''
        child.returncode = 1
        issue = Mock()
        with patch.object(self.prompt.subprocess, 'Popen', return_value=child), \
                self.assertRaises(work_account.SignInFailed):
            work_account._waiting(issue)
        issue.assert_not_called()
        child.communicate.assert_called_once()

    def test_setup_progress_cancel_is_distinct_from_parent_completion(self):
        native = module('native_dialog')
        for exit_code in (None, 1):
            child = Mock()
            child.stdout.readline.return_value = 'ready\n'
            child.poll.return_value = exit_code
            with patch.object(self.prompt.subprocess, 'Popen', return_value=child), \
                    native.Progress(home=self.home, themed=True) as progress:
                self.assertIs(progress.process, child)
            self.assertEqual(progress.cancelled, exit_code is not None)
            self.assertEqual(child.terminate.called, exit_code is None)
