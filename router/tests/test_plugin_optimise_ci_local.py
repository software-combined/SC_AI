"""A local run gives GitHub a pass only for the reviewed commit, on the newest target branch, while the tool is on."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import unittest
from unittest import mock

from tests.loading import load
from tests.local_run_fixtures import PULL, SCRIPT, LocalRunCase


class PlatformTests(unittest.TestCase):
    def test_windows_is_refused_clearly(self):
        tool, said = load(SCRIPT), io.StringIO()
        with mock.patch.object(tool, 'fcntl', None), contextlib.redirect_stderr(said):
            self.assertEqual(tool.main(['status']), 2)
        self.assertIn('does not support Windows: use macOS', said.getvalue())


@unittest.skipIf(os.name == 'nt', 'the tool refuses Windows')
@unittest.skipUnless(shutil.which('git'), 'requires real Git integration')
class LocalRunTests(LocalRunCase):
    def test_a_pass_belongs_to_the_reviewed_commit_and_is_not_repeated(self):
        self.act('import json, subprocess, sys\n'
                 'git = lambda *a: subprocess.run(["git", *a], capture_output=True, encoding="utf-8").stdout.strip()\n'
                 '(hub / "seen").write_text(json.dumps([os.getcwd(), sys.stdin.read(), git("rev-parse", "HEAD"),'
                 ' git("rev-parse", "origin/main"), dict(os.environ)]))')
        code, text = self.tool('plan', 7)
        self.assertEqual((code, self.ran(), self.sent()), (0, 0, []), text)
        self.assertIn(f'use `ci_local.py run 7 {self.head}`', text)
        self.assertIn(f'7 {self.head} A change [ready to review]', self.tool('list')[1])
        code, text = self.tool('run', 7, self.head)
        self.assertEqual((code, self.sent()), (0, [(self.head, 'success')]), text)
        self.assertIn(f'PASSED: pull request 7 of o/n at {self.head}', text)
        place, typed, head, main, env = json.loads((self.hub / 'seen').read_text())
        self.assertEqual((typed, head, main), ('', self.head, self.git('rev-parse', 'main')))
        self.assertTrue(Path(place).is_relative_to(self.hub / 'tmp'), 'a copy of its own')
        self.assertFalse(Path(place).exists())
        temp, = {env[name] for name in ('TMPDIR', 'TMP', 'TEMP')}
        self.assertTrue(Path(temp).is_relative_to(self.hub / 'tmp'), 'a temporary folder of its own')
        self.assertLess(len(temp) - len(self.env['TMPDIR']), 15, 'sockets go here, and macOS limits their path to 104')
        self.assertNotIn('made-up', env.values())
        self.assertNotIn('GIT_DIR', env)
        for words in (('run', 7, self.head), ('wait', 7, self.head)):
            self.assertEqual(self.tool(*words)[0], 0)
        self.assertEqual((self.ran(), len(self.sent())), (1, 1), 'the same commit and target do not run twice')
        rows = json.loads((self.hub / 'sent.json').read_text())
        (self.hub / 'sent.json').write_text(json.dumps([*rows, {**rows[0], 'state': 'failure'}]))
        self.refused('This pass is old, or GitHub does not show it', 'wait', 7, self.head)
        self.save('main', {'other.txt': ''})
        self.refused('does not contain the newest commit of main', 'wait', 7, self.head)

    def test_what_may_not_run_does_not_start(self):
        for change, reason in (({'state': 'MERGED'}, 'is already merged'), ({'state': 'CLOSED'}, 'is not open'),
                               ({'isDraft': True}, 'is a draft'),
                               ({'isCrossRepository': True}, 'comes from a fork'),
                               ({'baseRefName': 'other'}, 'goes into other, not into main'),
                               ({'mergeable': 'CONFLICTING'}, 'conflicts with main')):
            with self.subTest(reason):
                self.pull(**change)
                self.refused(reason)
        self.pull()
        self.refused('Give the full commit', 'run', 7, self.head[:12])
        self.refused('no run of pull request 7', 'wait', 7, 'a' * 40)
        self.refused('invalid int value', 'run', 'seven', self.head)
        old, self.head = self.head, self.save('work', {'code.txt': 'newer'})
        self.refused(f'is now at commit {self.head}', 'run', 7, old)
        for settings, reason in (({'run': []}, 'is not valid'), ({'chekc': 'x'}, 'is not valid'),
                                 ({'keep': ['AWS_PROFILE']}, 'is not valid'),
                                 ({'branch': 'release'}, 'goes into main, not into release')):
            with self.subTest(settings):
                self.save('main', {'ci-local.json': json.dumps({**self.settings, **settings})})
                self.head = self.save('work', {})
                self.refused(reason)
        self.git('rm', '-q', 'ci-local.json')
        self.save('main', {})
        self.head = self.save('work', {})
        self.refused('There is no ci-local.json on main')
        self.tool('off')
        self.refused('The tool is off')
        self.assertIn('Only the owner', self.tool('status')[1])
        self.assertEqual((self.ran(), self.sent()), (0, []))

    def test_a_change_during_the_run_reports_nothing(self):
        script = f'subprocess.run([{sys.executable!r}, "-B", {str(SCRIPT)!r}, %r], check=True, env={self.env!r})\n'
        code = str(self.hub / 'code.git')
        move = f'subprocess.run(["git", "--git-dir", {code!r}, "update-ref", "refs/heads/%s", %r])'
        later = self.save('later', {'later.txt': ''})
        draft = json.dumps({'7': {**PULL, 'isDraft': True}})
        for text, reason in ((move % ('work', later), f'is now at commit {later}'),
                             (move % ('work', later) + '\nraise SystemExit(1)', f'is now at commit {later}'),
                             (move % ('main', self.head), 'main moved during the run'),
                             (f'(hub / "pulls.json").write_text({draft!r})', 'is a draft'),
                             (script % 'off', 'switched off during the run'),
                             (script % 'off' + script % 'on', 'switched off during the run')):
            with self.subTest(text):
                self.act(f'import subprocess\n{text}')
                self.refused(reason)
                self.assertEqual(self.sent(), [])
                self.refused(reason, 'wait', 7, self.head)
                self.tool('on')
                self.pull()
                self.git('push', '-qf', str(self.hub / 'code.git'), 'main', 'work')
        self.assertEqual(self.ran(), 6)

    def test_off_waits_for_a_report_that_is_on_its_way(self):
        """After "off" returns, nothing may reach GitHub."""
        (self.hub / 'posting.py').write_text(
            f'off = subprocess.Popen([{sys.executable!r}, "-B", {str(SCRIPT)!r}, "off"], env={self.env!r},\n'
            '                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n'
            'try:\n    off.wait(1)\nexcept subprocess.TimeoutExpired:\n    (hub / "waited").touch()\n')
        self.assertEqual(self.tool('run', 7, self.head)[0], 0)
        self.assertTrue((self.hub / 'waited').exists())
        self.assertIn('The tool is off', self.tool('off')[1])

    def test_a_pull_request_cannot_weaken_its_own_check(self):
        self.act('raise SystemExit(3)')
        self.head = self.save('work', {'ci-local.json': json.dumps({**self.settings, 'run': ['true']})})
        self.assertIn('Log: ', self.refused('failed, it ended with code 3'))
        self.assertEqual((self.ran(), self.sent()), (1, [(self.head, 'failure')]))
        self.refused('failed, it ended with code 3', 'wait', 7, self.head)

    def test_only_the_default_branch_can_name_another_protected_branch(self):
        self.pull(baseRefName='release')
        self.save('release', {'ci-local.json': json.dumps({**self.settings, 'branch': 'release'})})
        self.head = self.save('work', {})
        self.refused('goes into release, not into main')
        self.save('main', {})
        self.assertEqual(self.tool('run', 7, self.head)[0], 0)
        self.save('release', {'ci-local.json': json.dumps(self.settings)})
        self.head = self.save('work', {})
        self.refused('ci-local.json on release names main')

    def test_a_command_that_hangs_or_cannot_start_is_no_pass(self):
        self.act('import subprocess, time\nsubprocess.Popen(["sleep", "60"])\ntime.sleep(60)')
        for change, reason in (({'minutes': 0.01}, 'needed too long'), ({'run': ['no-such']}, 'cannot start')):
            self.save('main', {'ci-local.json': json.dumps({**self.settings, **change})})
            self.head = self.save('work', {})
            self.refused(reason)
            self.assertEqual([state for _, state in self.sent()], ['failure'], 'only the first one ran')

    def test_an_uncertain_report_is_looked_up_and_never_sent_twice(self):
        (self.hub / 'mode').write_text('lost')
        self.refused('uncertain if GitHub has the report')
        self.assertEqual((self.sent(), len((self.hub / 'tries').read_text())), ([], 1))
        self.refused('uncertain', 'wait', 7, self.head)
        (self.hub / 'mode').write_text('arrived, but its answer was lost')
        self.assertEqual(self.tool('run', 7, self.head)[0], 0)
        self.assertEqual((self.sent(), len((self.hub / 'tries').read_text())), ([(self.head, 'success')], 2))

    def test_one_run_at_a_time_and_it_outlives_its_terminal(self):
        self.act('import signal, time\nassert signal.getsignal(signal.SIGINT) != signal.SIG_IGN\n'
                 '(hub / "busy").touch()\nwhile hub.exists() and not (hub / "go").exists():\n    time.sleep(0.02)')
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.SIG_IGN))
        terminal = self.start('run', 7, self.head)  # as a background shell starts it, with interrupts ignored
        self.until('busy')
        self.refused('Another run is active')
        self.assertIn('RUNNING', self.tool('status')[1])
        below = subprocess.run(['pgrep', '-P', str(terminal.pid)], capture_output=True, encoding='utf-8').stdout
        self.assertEqual(below, '', 'a tool that ends every program below its own would find the run')
        os.killpg(terminal.pid, signal.SIGKILL)  # a terminal that closes takes all its programs with it
        terminal.communicate()
        waiting = self.start('wait', 7, self.head)
        (self.hub / 'go').touch()
        self.assertEqual((waiting.communicate(timeout=60)[1], waiting.returncode), (None, 0))
        self.assertEqual((self.ran(), self.sent()), (1, [(self.head, 'success')]))
        (self.hub / 'go').unlink()
        (self.hub / 'busy').unlink()
        self.head = self.save('work', {'code.txt': 'newer'})
        alike = self.hub / 'tmp/ci-abcd1234'  # somebody else's
        alike.mkdir()
        terminal = self.start('run', 7, self.head)
        self.until('busy')
        os.kill(self.worker(), signal.SIGKILL)
        self.assertIn('stopped before it had a result', terminal.communicate(timeout=60)[0])
        self.refused('stopped before it had a result', 'wait', 7, self.head)
        self.assertEqual(len(self.left()), 2, 'nobody could remove the folder of the killed run')
        self.act('')  # the tests of the killed run still go on
        self.assertEqual(self.tool('run', 7, self.head)[0], 0, 'the lock ended with its process')
        self.assertEqual(self.left(), [alike], 'the next run removed it, and nothing else')
        alike.rmdir()

    def test_a_run_that_is_ended_takes_its_tests_with_it(self):
        self.act('import time\n(hub / "busy").write_text(str(os.getpid()))\ntime.sleep(60)')
        first, terminal = self.head, self.start('run', 7, self.head)
        self.until('busy')
        os.kill(self.worker(), signal.SIGTERM)
        self.assertIn('stopped before it had a result', terminal.communicate(timeout=30)[0])
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.hub / 'busy').read_text()), 0)
        self.assertEqual(self.left(), [])
        (self.hub / 'busy').unlink()
        self.head = self.save('work', {'code.txt': 'newer'})
        terminal = self.start('run', 7, self.head)
        self.until('busy')
        self.refused('stopped before it had a result', 'wait', 7, first)  # and it does not wait for the newer run
        self.tool('off')
        self.assertIn('switched off during the run', terminal.communicate(timeout=30)[0])
        self.assertEqual(self.sent(), [])

    def test_what_the_tests_leave_is_gone_after_a_pass_and_after_a_failure(self):
        mine = self.hub / 'mine'
        mine.mkdir(0o555)
        for end, state in (('', 'success'), ('raise SystemExit(1)', 'failure')):
            with self.subTest(state):  # a read-only folder cannot be emptied as it is
                self.act('folder = pathlib.Path(tempfile.mkdtemp())\n(folder / "link").symlink_to(hub / "mine")\n'
                         f'folder.chmod(0o555)\n{end}')
                self.head = self.save('work', {'code.txt': state})
                self.tool('run', 7, self.head)
                self.assertEqual((self.sent()[-1], self.left()), ((self.head, state), []))
                self.assertEqual(mine.stat().st_mode & 0o777, 0o555, 'nothing behind a link changes')

    @unittest.skipIf(os.name == 'nt' or os.geteuid() == 0, 'POSIX directory permissions')
    def test_a_failed_removal_is_in_the_log_and_changes_no_result(self):
        self.act('folder = pathlib.Path(tempfile.mkdtemp())\n(folder / "file").touch()\nfolder.chmod(0)\n'
                 '(hub / "locked").write_text(str(folder))')
        code, text = self.tool('run', 7, self.head)
        self.assertEqual((code, self.sent()), (0, [(self.head, 'success')]), text)
        box, = self.left()
        log = Path(self.tool('status')[1].split('Log: ')[1].strip())
        self.assertRegex(log.read_text(), f'Could not remove .*{box.name}')
        Path((self.hub / 'locked').read_text()).chmod(0o700)
        self.act('')
        self.head = self.save('work', {'code.txt': 'newer'})
        self.assertEqual((self.tool('run', 7, self.head)[0], self.left()), (0, []), 'the next run tries again')

    def test_off_during_the_fetch_starts_no_test(self):
        git = self.hub / 'bin/git'
        off = f'"{sys.executable}" -B "{SCRIPT}" off >/dev/null'
        git.write_text(f'#!/bin/sh\ncase " $* " in *" fetch "*) {off} ;; esac\nexec "{shutil.which("git")}" "$@"\n')
        git.chmod(0o755)
        self.assertNotIn('Started: ', self.refused('switched off during the run'))
        self.assertEqual((self.ran(), self.sent()), (0, []))
