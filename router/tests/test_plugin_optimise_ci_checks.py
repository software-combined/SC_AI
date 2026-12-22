"""The gate accepts nothing but a real pass of each check, from this exact commit."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest import mock

from tests.check_runner_fixtures import ci_checks, CheckRunnerCase, GREP, PLUGIN, UNIT


class GateTests(CheckRunnerCase):
    def test_a_file_needs_a_test_of_its_own_that_ran_and_passed(self):
        quiet = {**UNIT, 'run': [sys.executable, '-B', 'quiet.py', '{report}']}
        for text, reason in (
                ('pass fail', 'unit:b/x_test.txt: a test failed (t: 1 is not 2)'),
                ('skip', 'unit:b/x_test.txt: none of its tests ran (no database)'),
                ('hidden', 'unit:b/x_test.txt: none of its tests ran (it has none)'),
                ('whole', 'unit:b/x_test.txt: none of its tests ran (it has none)'),
                ('pass=a.x_test.Case', 'unit:b/x_test.txt: none of its tests ran'),
                ('pass silent', 'unit:b/x_test.txt: its report has a test of no known file'),
                ('pass pass=', 'unit:b/x_test.txt: its report has a test of no known file'),
                ('pass skip=runner.py', 'unit:b/x_test.txt: its report has a test of runner.py'),
                ('pass <', 'unit:b/x_test.txt: its command cannot start, or its report is damaged'),
                ('pass blocked', 'unit skipped 1 tests. Its settings allow 0'),
                ('pass skip', 'unit skipped 1 tests. Its settings allow 0')):
            with self.subTest(text):
                self.commit({'a/x_test.txt': 'pass', 'b/x_test.txt': text}, quiet)
                self.assertIn(reason, self.gate(0))
        self.commit({'b/x_test.txt': 'fail'})
        self.assertNotIn('a/x_test.txt', self.gate(0), 'a failure must not blame its neighbours')
        self.commit({'b/x_test.txt': 'pass skip'}, {**UNIT, 'skips': 1})
        self.assertIn('unit: 2 checks, 2 tests passed, 1 skipped\nAll 2 checks passed. Tests counted: 2 passed, 1',
                      self.gate(0))
        each = {**UNIT, 'each': True}
        self.commit({'b/x_test.txt': 'pass= pass=runner.py'}, each)
        self.assertIn('Tests counted: 3 passed', self.gate(0), 'one command for each file needs no names')
        self.commit({'b/x_test.txt': 'pass=a/x_test.txt'}, each)
        self.assertIn('unit:b/x_test.txt: its report has a test of a/x_test.txt', self.gate(0))
        self.commit({'b/x_test.txt': 'silent'}, each)
        self.assertIn('unit:b/x_test.txt: a test failed', self.gate(0))
        self.commit({'b/x_test.txt': 'pass=b.x_test.y_test.Case', 'b/x_test/y_test.txt': 'pass'})
        self.assertIn('its report has a test of no known file', self.gate(0), 'one name for two files proves neither')

    def test_a_result_counts_only_for_the_same_code_and_settings(self):
        once = [sys.executable, '-c', 'import os; os.environ["LUCK"]']
        self.commit({'a/x_test.txt': 'pass'}, UNIT, {'name': 'once', 'run': once})
        self.assertIn('once:: its command ended with 1', self.gate(0))
        with mock.patch.dict(os.environ, {'LUCK': 'yes'}):
            text = self.gate(0)
            self.assertRegex(text, r'2 of 2 checks passed\n(.*\n)*NOT PROVEN\nonce:: its command ended .* It passed in')
            self.commit({}, UNIT, {'name': 'once', 'run': once})
            self.assertIn('2 checks have no result', self.gate(), 'another commit needs its own results')
            (self.results / 'tsconfig.json').write_text('// not a result')
            (self.results / '0-other.json').write_text('["another file"]')
            self.assertIn('All 2 checks passed', self.gate(0))
        self.commit({}, {'name': 'once', 'run': once}, UNIT)
        with mock.patch.object(ci_checks, 'lacks', side_effect=[None, KeyboardInterrupt]):  # stops in the second suite
            self.assertRaises(KeyboardInterrupt, self.tool, 'run', '--part', 0, '--of', 1, '--results', self.results)
        with mock.patch.dict(os.environ, {'LUCK': 'yes'}):
            self.assertIn('It passed in another run of this commit', self.gate(0), 'a stopped run keeps its failures')
            printed = self.tool('run', '--part', 0, '--of', 1, '--results', 'results')[1]
            self.assertIn('2 of 2 checks passed', printed, 'its own results do not count as a change')
        (self.results / '0-half.json').write_text('{"id": "')
        self.assertIn('not a complete result', self.gate())

    def test_files_that_differ_from_the_commit_prove_nothing(self):
        writes = {'name': 'writes', 'run': [sys.executable, '-c', 'open("a/x_test.txt", "w").write("pass")']}
        self.commit({'a/x_test.txt': 'fail', 'b.txt': ''}, writes, UNIT)
        text = self.gate(0)
        self.assertIn('Part 0: 0 of 2 checks passed', text, 'what follows a change does not run')
        self.assertRegex(text, r'NOT PROVEN\nwrites:: the commit, or .* changed .* a/x_test.txt.*\n1 checks have no')
        moves = {'name': 'moves', 'run': ['git', 'checkout', '-q', 'HEAD~1']}
        self.commit({'a/x_test.txt': 'fail', 'b.txt': ''}, moves, UNIT)
        self.assertIn('moves:: the commit, or a file that Git does not ignore, changed while', self.gate(0))
        subprocess.run(['git', 'checkout', '-q', '-'], check=True)
        other = json.dumps({'tests': [], 'suites': [{**UNIT, 'run': ['false', '{report}']}]})
        self.commit({'a/x_test.txt': 'pass', 'b.txt': '', 'other.json': other})
        for config in ('./ci-checks.json', str(Path('ci-checks.json').resolve())):
            self.assertTrue(self.tool('run', '--part', 0, '--of', 1, '--results', self.results, '--config', config)[0])
            self.assertTrue(self.tool('gate', '--results', self.results, '--config', config)[0])
            self.assertIn('no result', self.tool('gate', '--results', self.results, '--config', 'other.json')[1])
            shutil.rmtree(self.results)
        outside = shutil.copy('ci-checks.json', self.results.parent)
        self.assertIn('The gate will not accept this run', self.tool(
            'run', '--part', 0, '--of', 1, '--results', self.results, '--config', outside)[1])
        self.assertIn('no result', self.tool('gate', '--results', self.results, '--config', outside, '--learn')[1])
        self.assertFalse((self.results.parent / 'ci-times.json').exists(), 'nothing passed, so nothing is learned')
        for flag in (None, '--assume-unchanged', '--skip-worktree'):
            with self.subTest(flag):
                self.commit({'b.txt': f'before {flag}'})
                if flag:
                    subprocess.run(['git', 'update-index', flag, 'b.txt'], check=True)
                Path('b.txt').write_text('not committed')
                text = self.gate(0)
                self.assertRegex(text, r'will not accept.*b.txt(.*\n)*Part 0: 1 of 1 checks passed\nThe gate will not')
                self.assertIn('not committed. Commit them, and run again', text)
                if flag:
                    subprocess.run(['git', 'update-index', flag.replace('--', '--no-'), 'b.txt'], check=True)

    def test_nothing_is_left_out_in_silence(self):
        only_a = {**UNIT, 'files': ['**/*_test.txt', '!b/**']}
        files = {'a/x_test.txt': 'pass', 'b/x_test.txt': 'fail'}
        for suites, settings, reason in (
                ([only_a], {}, 'Test files in no suite: 1\nb/x_test.txt'),
                ([only_a, GREP], {}, 'grep:b/x_test.txt: its command ended with 1'),
                ([UNIT, {**GREP, 'files': 'c/*'}], {}, "Suites without a file: ['grep']"),
                ([UNIT, {**GREP, 'skip': 1}], {}, "correct settings: ['skip']"),
                ([UNIT, UNIT], {}, 'give each suite its own name'), ([UNIT], {'tset': {}}, "['tset']"),
                ([{**UNIT, 'name': 'a:b'}], {}, 'its own name (no : or ,)'),
                ([UNIT], {'notes': 'b needs a live account'}, 'unit:b/x_test.txt: a test failed'),
                ([{**UNIT, 'needs': {'': ['no-such-program']}}], {}, 'checks have no result')):
            with self.subTest(reason):
                self.commit(files, *suites, **settings)
                self.assertIn(reason, self.gate(0))
        self.commit({'b/x_test.txt': 'pass'}, only_a, GREP)
        self.assertIn('All 2 checks passed', self.gate(0))
        self.assertIn('left out on request: grep', self.tool('gate', '--results', self.results, '--suites', 'unit')[1])
        self.assertIn('no such suite', self.tool('gate', '--results', self.results, '--suites', '')[1])

    @unittest.skipIf(os.name == 'nt', 'Windows allows no such names, and links need special rights')
    def test_an_odd_place_or_name_hides_no_file(self):
        """A folder that is a link, a name that looks like an option, and a name with a new line."""
        Path('up/deep').mkdir(parents=True)
        Path('link').symlink_to('up/deep')
        files = {'up/deep/keep': 'pass', 'up/y_test.txt': 'pass', 'y_test.txt': 'fail', '-x_test.txt': 'fail',
                 'odd\n/x_test.txt': 'fail'}
        Path('up/z_test.txt').symlink_to('deep/keep')
        run = [sys.executable, '-B', '../../runner.py', '{report}']
        self.commit(files, {**UNIT, 'in': 'link', 'files': 'y_test.txt', 'run': run}, {**GREP, 'files': '-x_test.txt'},
                    {**GREP, 'name': 'odd', 'files': 'odd**'}, {**UNIT, 'name': 'links', 'files': 'up/z_test.txt'},
                    tests=[])
        text = self.gate(0)
        for reason in ('unit:y_test.txt: a test failed', 'grep:-x_test.txt: its command ended with 1',
                       'odd:odd\n/x_test.txt: its command ended with 1', '1 of 4 checks passed'):
            self.assertIn(reason, text)
        run = [sys.executable, '-B', '../runner.py', '{report}']
        self.commit({'up/y_test.txt': 'pass=y_test.Case pass=up.y_test.Case'},
                    {**UNIT, 'in': 'up', 'files': 'up/y_test.txt', 'run': run}, tests=[])
        self.assertIn('Tests counted: 2 passed', self.gate(0), 'a runner can name a module from either folder')

    @unittest.skipUnless(os.name == 'nt', 'how Windows writes a place and finds a program')
    def test_windows_programs_and_places_lead_to_the_same_files(self):
        """Git writes b/x.txt and a Windows program may write b\\x.txt. The program npx is a file called npx.cmd."""
        same = [sys.executable, '-c', 'import sys; sys.exit(sys.argv[1] != "b/x_test.txt")']
        self.commit({'bin/npx.cmd': '@exit /b %1\n', 'own.cmd': '@exit /b 5\n', 'b/own.cmd': '@exit /b 4\n',
                     'b/x_test.txt': r'pass=b\x_test.txt', 'c/x_test.txt': 'fail=z:x'},
                    {**UNIT, 'files': 'b/*.txt'}, {**GREP, 'name': 'same', 'run': same, 'needs': {'npx': ['npx', '0']}},
                    {'name': 'npx', 'in': 'b', 'run': ['npx', '3']}, {'name': 'own', 'in': 'b', 'run': ['./own']},
                    {**UNIT, 'name': 'drive', 'files': 'c/*'},
                    set={'PATH': os.path.abspath('bin') + os.pathsep + os.environ['PATH']})
        text = self.gate(0)
        self.assertIn('Part 0: 2 of 5 checks passed', text)
        self.assertIn('npx:: its command ended with 3', text)
        self.assertIn('own:: its command ended with 4', text, 'the program of this folder, not the one above it')
        self.assertIn('drive:c/x_test.txt: its command ended with 1', text, 'a name can look like another drive')

    def test_pythons_own_unittest_gets_a_report(self):
        start = 'import unittest\nclass Case(unittest.TestCase):\n    def test_a(self): '
        run = [sys.executable, '-B', str(PLUGIN / 'scripts/ci_unittest.py'), '{report}']
        unit = {'name': 'py', 'files': '**/test_*.py', 'run': run}
        good = {'tests/helper.py': 'ANSWER = 42\n',
                'tests/test_good.py': f'from tests.helper import ANSWER\n{start}self.assertEqual(ANSWER, 42)\n',
                'tests/test_known.py': start.replace('  def', '  @unittest.expectedFailure\n    def') + 'self.fail()'}
        self.commit(good, unit, tests='**/test_*.py')
        self.assertIn('All 2 checks passed. Tests counted: 2 passed, 0 skipped', self.gate(0))
        for folder in ('a/test', 'b/test'):  # no package, the same names, and "test" is also a package of Python itself
            helped = f'from helper import ANSWER\n{start}self.assertEqual(ANSWER, "{folder}")\n'
            good.update({f'{folder}/helper.py': f'ANSWER = "{folder}"\n', f'{folder}/test_same.py': helped})
        self.commit(good, unit, tests='**/test_*.py')
        self.assertIn('All 4 checks passed. Tests counted: 4 passed, 0 skipped', self.gate(0))
        once = 'import os, sys\nsys.path.append(os.path.abspath(".venv/site-packages"))\nimport once\n'
        kept = 'self.assertLessEqual({"__main__", "once"}, set(sys.modules))\n'
        self.commit({'ci_unittest.py': (PLUGIN / 'scripts/ci_unittest.py').read_text(), 'a/__init__.py': '',
                     '.venv/site-packages/once.py': '', 'a/test_first.py': f'{once}{start}pass\n',
                     'b/test_second.py': f'import sys\n{start}{kept}'},
                    {**unit, 'files': ['a/*.py', 'b/*.py', '!**/__init__.py'],
                     'run': [sys.executable, '-B', 'ci_unittest.py', '{report}']}, tests=[])
        self.assertIn('All 2 checks passed', self.gate(0), 'the script and installed packages load only once')
        for text, reason in (
                (start + 'self.fail("x\\n\\x1b y")', 'a test failed (test_other.Case.test_a: AssertionError: x)'),
                (start + 'self.skipTest("\\x1bx")', 'none of its tests ran (x)'),
                ('import unittest', 'none of its tests ran'),
                ('import nothing', 'a test failed (unittest.loader._FailedTest.test_other: ModuleNotFoundError: No'),
                ('import unittest\nraise unittest.SkipTest("x")', 'none of its tests ran (x)'),
                ('raise RuntimeError("x")', 'a test failed'), ('import sys\nsys.exit(0)', 'a test failed'),
                (start + 'pass\n    def test_b(self): self.skipTest("x")', 'skipped 1 tests. Its settings allow 0'),
                (start.replace('    def', '    @unittest.expectedFailure\n    def') + 'pass',
                 'a test failed (test_other.Case.test_a: passed, but it should fail)')):
            with self.subTest(text=text):
                self.commit({'tests/test_other.py': text + '\n'}, unit, tests='**/test_*.py')
                result = self.gate(0)
                self.assertIn(reason if 'skipped' in reason else f'py:tests/test_other.py: {reason}', result)
                self.assertNotIn('test_good.py: ', result)
        self.commit({'tests/test_good/__init__.py': '', 'tests/test_other.py': f'{start}pass\n'}, unit, tests=[])
        self.assertIn('test_good.py: a test failed (load: ImportError: Python loads', self.gate(0))

    def test_a_log_that_cannot_hold_a_character_stops_nothing(self):
        """Windows logs use an old character table, and many test programs print signs that it does not have."""
        say = [sys.executable, '-c', 'import sys; sys.stdout.buffer.write("\u2713 passed".encode())']
        self.commit({'a/x_test.txt': ''}, {'name': 'say', 'files': '**/*_test.txt', 'jobs': 2, 'run': say})
        done = subprocess.run([sys.executable, '-B', PLUGIN / 'scripts/ci_checks.py', 'run', '--part', '1', '--of', '1',
                               '--results', self.results], env={**os.environ, 'PYTHONIOENCODING': 'cp1252'},
                              capture_output=True, encoding='cp1252')
        self.assertIn('? passed', done.stdout, done.stderr)
        self.assertIn('Part 1: 1 of 1 checks passed', done.stdout, done.stderr)


if __name__ == '__main__':
    unittest.main()
