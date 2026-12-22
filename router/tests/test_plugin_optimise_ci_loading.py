"""The loading check compares the time inside the tests with all the work of the command."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


class LoadingTests(unittest.TestCase):
    SCRIPT = Path(__file__).parents[2] / 'plugins/development/scg-optimise-ci/scripts/ci_loading.py'
    RUNNER = """if True:
        import sys, time
        load, test = float(sys.argv[2]), float(sys.argv[3])
        end = time.process_time() + load
        while time.process_time() < end:
            pass
        time.sleep(test)
        with open(sys.argv[1], 'w') as report:
            report.write(f'<testsuites><testsuite><testcase time="{test}"/><testcase/></testsuite></testsuites>')
        sys.exit(int(sys.argv[4]))"""

    def measure(self, *words):
        result = subprocess.run([sys.executable, '-I', str(self.SCRIPT), *words], capture_output=True, encoding='utf-8')
        return result.returncode, result.stdout + result.stderr

    def test_it_tells_loading_from_testing_and_keeps_the_exit_code(self):
        code, text = self.measure(sys.executable, '-c', self.RUNNER, '{report}', '0.6', '0', '0')
        self.assertEqual(code, 0)
        self.assertRegex(text, r'0\.0 s inside 2 tests\.\n100% of the work is not testing\. Load less code')
        code, text = self.measure(sys.executable, '-c', self.RUNNER, '{report}', '0', '1.5', '3')
        self.assertEqual(code, 3)
        self.assertRegex(text, r'1\.5 s inside 2 tests\.\n\d+% of the work is not testing\. The tests themselves')

    def test_it_finds_a_program_by_its_name_on_every_system(self):
        name, text = (('runner.cmd', '@echo ^<testsuites/^> > %1\n') if os.name == 'nt'
                      else ('runner', '#!/bin/sh\necho "<testsuites/>" > "$1"\n'))
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, name).write_text(text)
            Path(folder, name).chmod(0o755)
            with mock.patch.dict(os.environ, {'PATH': folder + os.pathsep + os.environ['PATH']}):
                code, text = self.measure('runner', '{report}')
        self.assertEqual((code, 'inside 0 tests' in text), (0, True), text)

    def test_it_reads_a_folder_of_reports_and_a_time_with_a_comma(self):
        runner = """if True:
            import pathlib, sys
            folder = pathlib.Path(sys.argv[1])
            folder.mkdir()
            for name in sys.argv[2:]:
                (folder / name).write_text('<testsuite><testcase time="1,000.5"/></testsuite>')"""
        code, text = self.measure(sys.executable, '-c', runner, '{report}', 'a.xml', 'b.xml')
        self.assertEqual((code, '2,001.0 s inside 2 tests' in text), (0, True), text)
        code, text = self.measure(sys.executable, '-c', runner, '{report}')
        self.assertEqual((code, 'left no readable report' in text), (1, True), text)

    def test_it_never_reports_a_share_without_a_report(self):
        code, text = self.measure(sys.executable, '-c', 'raise SystemExit(4)', '{report}')
        self.assertEqual((code, 'ended with code 4 and left no readable report' in text, '%' in text), (1, True, False))
        self.assertIn('--junitxml={report}', self.measure('pytest')[1], 'a command without a place for the report')


if __name__ == '__main__':
    unittest.main()
