"""The check runner splits work evenly, and every machine runs its share."""
import itertools
import json
import os
from pathlib import Path
import shutil
import sys
import unittest
from unittest import mock

from tests.check_runner_fixtures import ci_checks, CheckRunnerCase, MEET, PLUGIN, UNIT


class SplitTests(CheckRunnerCase):
    def test_every_check_runs_once_when_parts_count_from_zero_or_from_one(self):
        self.commit({f'{folder}/x_test.txt': 'pass' for folder in 'abcdefg'})
        for parts in ((0, 1, 2), (1, 2, 3)):
            with self.subTest(parts=parts):
                shutil.rmtree(self.results, ignore_errors=True)
                self.assertIn('All 7 checks passed. Tests counted: 7 passed, 0 skipped', self.gate(*parts, of=3))
                ran = [name for path in self.results.glob('*.json') for name in json.loads(path.read_text())['checks']]
                self.assertEqual(sorted(ran), [f'unit:{folder}/x_test.txt' for folder in 'abcdefg'])
        next(self.results.glob('*.json')).unlink()
        self.assertIn('checks have no result, such as unit:', self.gate())
        self.assertIn('larger than the number of parts', self.gate(0, of=0))
        self.commit({f'many/{number}_test.txt': 'pass' for number in range(260)})
        self.assertRegex(self.gate(0), r'Started unit: 250 files\n(.*\n)*Started unit: 17 files\n(.*\n)*All 267 checks')

    def test_parts_are_as_even_as_the_longest_check_allows(self):
        times = dict(zip('abcdef', (9, 1, 1, 1, 6, 6)))
        self.commit({f'{name}/x_test.txt': 'pass' for name in times})
        self.assertIn('Save the times first', self.tool('plan', '--setup', 5)[1])
        seconds = {f'unit:{name}/x_test.txt': cost for name, cost in times.items()}
        self.commit({'ci-times.json': json.dumps({'seconds': seconds})})
        checks = ci_checks.Checks(mock.Mock(config='ci-checks.json', suites=None))
        self.assertEqual([part['time'] for part in checks.split(3, checks.cost)], [9000, 8000, 7000])
        plan = self.tool('plan', '--setup', 5)[1]
        self.assertRegex(plan, r'\n +1 +24 +29 +29\n +2 +12 +22 +39\n +3 +9 +19 +44\nUse 3 parts, .* 66% of the wait')
        self.assertIn('Keep one part', self.tool('plan', '--setup', 60)[1])
        # The report says 0.5 s per file. Keep command time below it on slow hosts too.
        with mock.patch.object(ci_checks, 'time', wraps=ci_checks.time) as clock:
            clock.monotonic.side_effect = itertools.count(step=0.1)
            self.gate(0, 1, 2, of=3)
        self.assertIn('Saved the times of 6 checks', self.tool('gate', '--results', self.results, '--learn')[1])
        learned = json.loads(Path('ci-times.json').read_text())
        self.assertEqual(learned['seconds'], dict.fromkeys(seconds, 0.5))
        self.assertGreater(learned['speed']['unit'], 1, 'reports of more seconds than have passed show several workers')
        self.commit({'ci-times.json': json.dumps({'seconds': seconds, 'speed': {'unit': 4}})})
        plan = self.tool('plan', '--setup', 0)[1]
        self.assertRegex(plan, r'\n +1 +9 +9 +9\nKeep one part.*\nNo part .* 6 checks, 9 s')
        more = {f'more/{number}_test.txt': 'pass' for number in range(10, 90)}
        self.commit({**more, 'ci-times.json': json.dumps({'seconds': {'unit:more/10_test.txt': 1}})},
                    {**UNIT, 'files': 'more/*'}, tests=[])
        self.assertIn('79 checks have no measured time yet', self.tool('plan', '--setup', 5)[1])
        checks = ci_checks.Checks(mock.Mock(config='ci-checks.json', suites=None))
        part = checks.split(4, checks.cost)[1]
        self.assertEqual(part['checks'], list(checks.all)[20:40], 'short neighbours stay together')

    def test_time_outside_the_report_is_shared_between_files(self):
        files = ['a/x_test.txt', 'b/x_test.txt']
        self.commit(dict.fromkeys(files, 'pass'))
        checks = ci_checks.Checks(mock.Mock(config='ci-checks.json', suites=None))
        with mock.patch.object(ci_checks, 'time', wraps=ci_checks.time) as clock:
            clock.monotonic.side_effect = (0, 1.204)
            results = ci_checks.execute(checks, UNIT, files)
        self.assertEqual(results, {f'unit:{file}': ['', 0, 1, 0.602] for file in files})

    def test_a_part_needs_at_least_the_time_of_its_longest_check(self):
        """Four files at once take 80 seconds of work to 20, but a file of 40 seconds still needs its 40."""
        files = {f'{folder}/{number}_test.txt': 'pass' for folder in 'ab' for number in range(9)}
        seconds = {f'many:{name}': 5 for name in files if 'a/' in name} | {'many:a/0_test.txt': 40}
        seconds |= {f'one:{name}': 40 / 9 for name in files if 'b/' in name}
        self.commit({**files, 'ci-times.json': json.dumps({'seconds': seconds})},
                    {**UNIT, 'name': 'many', 'files': 'a/*', 'jobs': 4}, {**UNIT, 'name': 'one', 'files': 'b/*'})
        checks = ci_checks.Checks(mock.Mock(config='ci-checks.json', suites=None))
        self.assertEqual([part['time'] // 1000 for part in checks.split(2, checks.cost)], [40, 39])
        self.assertRegex(self.tool('plan', '--setup', 0)[1], r'\n +1 +80 +80 +80\n +2 +40 +40 +80\nUse 2 parts')

    def test_a_machine_says_plainly_what_it_does_not_have(self):
        docker = [sys.executable, '-c', 'import os; os.environ["DOCKER"]']
        image = {**UNIT, 'name': 'image', 'files': 'b/*_test.txt', 'needs': {'Docker': docker}}
        self.commit({'a/x_test.txt': 'pass', 'b/x_test.txt': 'pass'}, {**UNIT, 'files': 'a/*_test.txt'}, image)
        text = self.gate(0)
        self.assertIn('DID NOT RUN image:b/x_test.txt: this machine does not have Docker\nPart 0: 1 of 2 checks', text)
        self.assertIn('1 checks need Docker, which no machine had, such as image:b/x_test.txt', text)
        with mock.patch.dict(os.environ, {'DOCKER': 'yes'}):
            other = ('--suites', 'image', '--part', 1, '--of', 1, '--results', self.results / 'other-machine')
            self.assertTrue(self.tool('run', *other)[0])
        self.assertIn('All 2 checks passed', self.gate(), 'another kind of machine can run the rest')
        self.commit({}, UNIT, needs={'Python 2': ['no-such-program']})
        self.assertIn('this machine does not have Python 2', self.gate(0), 'needs of all suites')
        self.commit({}, {**UNIT, 'run': ['no-such-program']})
        self.assertIn('unit:a/x_test.txt: its command cannot start', self.gate(0))

    def test_the_example_in_the_guide_works(self):
        guide = PLUGIN / 'skills/optimise-ci/references/split.md'
        settings = json.loads(guide.read_text(encoding='utf-8').split('```json')[1].split('```')[0])
        node = "import {test} from 'node:test';\ntest('works', () => {});\n"
        files = {'web/a.test.ts': '', 'service/tests/test_a.py': '', 'service/tests/conftest.py': '',
                 'images/tests/test_a.py': '', 'scripts/a.test.mjs': node, 'scripts/[ab].test.mjs': 'throw 1;\n',
                 'scripts/empty.test.mjs': '// no test\n', 'ci-times.json': '{"seconds": {"types:": 1}}'}
        self.commit(files, *settings.pop('suites'), **settings)
        self.assertIn('longest of the 7 checks', self.tool('plan', '--setup', 5)[1])
        if shutil.which('node'):  # with --test, Node would run a.test.mjs twice, and pass the empty file
            part = self.tool('run', '--suites', 'scripts', '--part', 1, '--of', 1, '--results', self.results)[1]
            self.assertRegex(part, r'FAILED scripts:scripts/\[ab].test.mjs: .*\nFAILED scripts:scripts/empty.test.mjs')
            self.assertIn('Part 1: 1 of 3 checks passed', part)

    def test_commands_can_run_side_by_side(self):
        files = {f'{folder}/x_test.txt': 'pass' for folder in 'abcd'}
        room = self.results.parent / 'room'
        room.mkdir()
        with mock.patch.dict(os.environ, {'ROOM': str(room)}):
            self.commit({**files, 'meet.py': MEET}, {**UNIT, 'run': [sys.executable, 'meet.py'], 'jobs': 2})
            self.assertIn('All 4 checks passed', self.gate(0))
        self.commit({'d/x_test.txt': 'fail'}, {**UNIT, 'jobs': 3})
        text = self.gate(0)
        self.assertIn('Part 0: 3 of 4 checks passed', text)
        self.assertIn('NOT PROVEN\nunit:d/x_test.txt: a test failed', text)


if __name__ == '__main__':
    unittest.main()
