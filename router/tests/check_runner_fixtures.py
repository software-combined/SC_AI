"""A small repository, test runner and command line for the tests of the check runner."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tests.loading import ROOT, load

PLUGIN = ROOT.parent / 'plugins/development/scg-optimise-ci'
ci_checks = load(PLUGIN / 'scripts/ci_checks.py')

# A small test runner. Each word in a test file is one test: pass, fail, skip, or another state that it reports.
# After = comes what it reports as the place of the test, instead of the file. "hidden" adds no test, "whole" adds
# one with the name of the file, and "silent" is a failure that only the total shows. The program quiet.py is the
# same, but it always exits with success.
RUNNER = '''import pathlib, sys
report, *files = sys.argv[1:]
rows, words = [], []
for name in files:
    for word in pathlib.Path(name).read_text().split():
        word, other, place = word.partition("=")
        words.append(word)
        inside = {"fail": '<failure message="1 is not 2"/>', "skip": '<skipped message="no database"/>'}.get(word, "")
        said = "" if word in ("pass", "fail", "skip", "whole", "silent") else f'status="{word}"'
        title = name if word == "whole" else "t"
        row = f'<testcase classname="{place if other else name}" name="{title}" time="0.5" {said}>{inside}</testcase>'
        rows += [row] if word != "hidden" else []
total = words.count("silent")
pathlib.Path(report).write_text(f"<testsuites failures='{total}'><testsuite>{''.join(rows)}</testsuite></testsuites>")
sys.exit("fail" in words and "quiet" not in sys.argv[0])
'''
# Waits until a second copy of itself runs at the same time.
MEET = '''import os, pathlib, sys, time
room, end = pathlib.Path(os.environ["ROOM"]), time.monotonic() + 30
(room / str(os.getpid())).touch()
while len(list(room.iterdir())) < 2:
    time.sleep(0.01)
    if time.monotonic() > end:
        sys.exit("nobody came")
'''
UNIT = {'name': 'unit', 'files': '**/*_test.txt', 'run': [sys.executable, '-B', 'runner.py', '{report}']}
GREP = {'name': 'grep', 'files': 'b/*_test.txt', 'run': ['grep', '-q', 'pass']}


@unittest.skipUnless(shutil.which('git'), 'requires real Git integration')
class CheckRunnerCase(unittest.TestCase):
    def setUp(self):
        outside = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.results = outside / 'results'
        self.enterContext(mock.patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}))
        (outside / 'repo').mkdir()
        self.enterContext(contextlib.chdir(outside / 'repo'))
        subprocess.run(['git', 'init', '-q'], check=True)

    def commit(self, files, *suites, **settings):
        """Save these files and settings as the code under test."""
        files = {'runner.py': RUNNER, 'quiet.py': RUNNER, **files}
        settings = {'tests': '**/*_test.txt', 'suites': suites or [UNIT], **settings}
        for name, text in {**files, 'ci-checks.json': json.dumps(settings)}.items():
            Path(name).parent.mkdir(parents=True, exist_ok=True)
            Path(name).write_text(text)
        subprocess.run(['git', 'add', '-A'], check=True)
        subprocess.run('git -c user.name=x -c user.email=x@example.invalid commit --allow-empty -qm x'.split(),
                       check=True)

    def tool(self, *args):
        """Run one command. Return whether it succeeded, and what it printed."""
        printed = io.StringIO()
        with mock.patch.object(sys, 'argv', ['ci_checks.py', *map(str, args)]), contextlib.redirect_stdout(printed):
            try:
                ci_checks.main()
            except SystemExit as stop:
                return stop.code == 0, printed.getvalue() + (stop.code if isinstance(stop.code, str) else '')

    def gate(self, *parts, of=1):
        """Run these parts, then ask the gate. Return everything that was printed."""
        printed = [self.tool('run', '--part', part, '--of', of, '--results', self.results)[1] for part in parts]
        good, text = self.tool('gate', '--results', self.results)
        self.assertEqual(good, 'checks passed. Tests counted' in text)
        return ''.join([*printed, text])
