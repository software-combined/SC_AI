"""The cloud runner starts each part, fetches its results and names the parts that another provider must run."""
import contextlib
from datetime import datetime, timezone
import importlib.util
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock
from urllib import error

PLUGIN = Path(__file__).parents[2] / 'plugins/development/scg-optimise-ci'
READY = PLUGIN / 'skills/optimise-ci/assets/cloud'
SPEC = importlib.util.spec_from_file_location('ci_cloud', PLUGIN / 'scripts/ci_cloud.py')
ci_cloud = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ci_cloud)
FULL = ci_cloud.Full('the account is at its limit')


class Cloud:
    """A cloud in memory. "ends" lists what each start of a part gives: the log it sends, nothing, or a limit."""

    def __init__(self, ends, finished_counts=False):
        self.ends, self.finished_counts = ends, finished_counts
        self.store, self.stopped, self.forgotten, self.offline = {}, [], [], False

    def link(self, method, key):
        return key

    def ask(self, method, key, data=None):
        return method, key, data

    def start(self, run, part, settings):
        end = self.ends[part].pop(0)
        if end is FULL:
            raise FULL
        if end is not None:
            with tempfile.TemporaryDirectory() as folder:
                Path(folder, 'log.txt').write_text(end)
                packed = io.BytesIO()
                with tarfile.open(fileobj=packed, mode='w:gz') as archive:
                    archive.add(folder, '.')
            self.store[settings['RESULT_URL']] = packed.getvalue()
        return part

    def ended(self, machine):
        return True

    def stop(self, machine):
        self.stopped.append(machine)

    def left(self, run):
        return self.forgotten

    def urlopen(self, asked, timeout):
        method, key, data = asked
        if self.offline and method == 'PUT':
            raise error.URLError('no network')
        if method == 'PUT':
            self.store[key] = data
        elif key not in self.store:
            raise error.HTTPError(key, 404, 'Not Found', {}, None)
        return io.BytesIO(self.store[key])


class CloudTests(unittest.TestCase):
    config = ('a.b', 'c')  # one Git setting of the checkout

    def run_script(self, cloud, *words):
        """Run the script in a new checkout. Gives the output for the CI, the text and the names of the results."""
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as text:
            here, results, output = os.getcwd(), Path(folder, 'results'), Path(folder, 'output')
            job = {'GITHUB_RUN_ID': '7', 'GITHUB_RUN_ATTEMPT': '2', 'GITHUB_OUTPUT': str(output)}
            code = Path(folder, 'code')
            subprocess.run(['git', 'init', '-q', str(code)], check=True)
            subprocess.run(['git', '-C', str(code), 'config', *self.config], check=True)
            command = ['ci_cloud.py', *words, '--cloud', 'aws', '--results', str(results), '--pause', '0.01']
            try:
                os.chdir(code)
                with mock.patch.object(ci_cloud, 'Aws', lambda name: cloud), \
                        mock.patch.object(ci_cloud.request, 'urlopen', cloud.urlopen), \
                        mock.patch.dict(os.environ, job), mock.patch('sys.argv', command):
                    ci_cloud.main()
            finally:
                os.chdir(here)
            names = sorted(path.name for path in results.glob('*'))
            return output.read_text() if output.exists() else '', text.getvalue(), names

    def test_only_a_part_without_results_is_missing_and_a_failed_test_is_shown(self):
        ends = {1: ['fine'], 2: [None], 3: [FULL, 'one test failed\nexit 1']}
        cloud = Cloud(ends)
        output, text, results = self.run_script(cloud, 'run', '--parts', '3')
        self.assertEqual((output, results), ('missing=[2]\n', ['part-1', 'part-3']))
        self.assertIn('one test failed', text)
        self.assertNotIn('fine', text)
        self.assertEqual(cloud.stopped, [2])
        self.assertTrue(cloud.store['run-7-2/code.tgz'])

    def test_the_first_failure_stops_the_other_parts_only_when_asked(self):
        for words, missing in ((['--stop-at-failure'], []), ([], [2])):
            with self.subTest(words):
                cloud = Cloud({1: ['one test failed\nexit 1'], 2: [None]})
                cloud.ended = lambda machine: not words  # with the option, only the failure can end part 2
                output, text, results = self.run_script(cloud, 'run', '--parts', '2', *words)
                self.assertEqual((output, results, cloud.stopped), (f'missing={missing}\n', ['part-1'], [2]))
                self.assertIn('one test failed', text)

    def test_every_machine_is_removed_where_a_finished_one_counts_against_the_limit(self):
        cloud = Cloud({1: ['fine'], 2: ['fine']}, finished_counts=True)
        output, _, _ = self.run_script(cloud, 'run', '--parts', '2')
        self.assertEqual((output, sorted(cloud.stopped)), ('missing=[]\n', [1, 2]))

    def test_no_machine_stays_behind_when_the_code_cannot_be_stored(self):
        cloud = Cloud({1: [None], 2: [None]})
        cloud.offline, cloud.ended = True, lambda machine: False
        output, text, _ = self.run_script(cloud, 'run', '--parts', '2')
        self.assertEqual((output, sorted(cloud.stopped)), ('missing=[1, 2]\n', [1, 2]))
        self.assertIn('no network', text)

    def test_no_machine_stays_behind_when_the_cloud_gives_no_answer(self):
        cloud = Cloud({1: [None]})
        cloud.ended = mock.Mock(side_effect=ci_cloud.Failed('no answer'))
        output, text, _ = self.run_script(cloud, 'run')
        self.assertEqual((output, cloud.stopped), ('missing=[1]\n', [1]))
        self.assertIn('no answer', text)

    def test_a_machine_whose_start_got_no_answer_is_stopped_too(self):
        cloud = Cloud({})
        cloud.start, cloud.forgotten = mock.Mock(side_effect=ci_cloud.Failed('no answer')), ['lost']
        output, _, _ = self.run_script(cloud, 'run')
        self.assertEqual((output, cloud.stopped), ('missing=[1]\n', ['lost']))

    def test_stop_goes_on_when_one_machine_refuses(self):
        cloud, stop = Cloud({}), mock.Mock(side_effect=[ci_cloud.Failed('refused'), None])
        cloud.stop, cloud.forgotten = stop, ['one', 'two']
        _, text, _ = self.run_script(cloud, 'stop')
        self.assertEqual([call.args[0] for call in stop.call_args_list], ['one', 'two'])
        self.assertIn('Stop one by hand', text)

    def test_a_checkout_that_holds_the_sign_in_is_refused(self):
        for self.config in (('http.https://github.com/.extraheader', 'AUTHORIZATION: basic x'),
                            ('remote.origin.url', 'https://name:key@example.com/repo.git')):
            with self.subTest(self.config[0]), self.assertRaisesRegex(SystemExit, 'persist-credentials'):
                self.run_script(Cloud({1: ['fine']}), 'run')

    def test_the_limit_of_the_account_is_told_from_another_end(self):
        aws = object.__new__(ci_cloud.Aws)
        aws.names = {'Cluster': 'ci'}
        answer = mock.patch.object(ci_cloud, 'call', side_effect=lambda *words: {'tasks': [task]})
        with answer:
            task = {'lastStatus': 'RUNNING'}
            self.assertFalse(aws.ended('task'))
            task = {'lastStatus': 'STOPPED', 'stoppedReason': 'Essential container in task exited'}
            self.assertTrue(aws.ended('task'))
            task = {'lastStatus': 'STOPPED', 'stoppedReason': 'CannotStart: Unable to launch instance(s)'}
            with self.assertRaises(ci_cloud.Full):
                aws.ended('task')

    def test_the_upload_link_is_the_one_that_the_library_of_aws_makes(self):
        # Made with botocore of the AWS CLI 2.38.5: S3SigV4QueryAuth for the same request, time and keys.
        keys = {'AccessKeyId': 'name', 'SecretAccessKey': 'example', 'SessionToken': 'token/+='}
        link = ci_cloud.sign('PUT', 'store.s3.ap-southeast-2.amazonaws.com', 'run-7-1/2.tgz', 'ap-southeast-2',
                             keys, datetime(2026, 12, 23, tzinfo=timezone.utc))
        self.assertTrue(link.endswith('=10fa2998a037a33214f6d7918f39789fa815319b04cba8542233d9627938f81b'))


class ReadyFileTests(unittest.TestCase):
    def test_the_files_and_the_script_use_the_same_names(self):
        script = (PLUGIN / 'scripts/ci_cloud.py').read_text(encoding='utf-8')
        aws, azure, start, workflow = ((READY / name).read_text(encoding='utf-8')
                                       for name in ('aws.yaml', 'azure.bicep', 'start.sh', 'ci-cloud.yml'))
        names = set(re.findall(r'''names\[["'](\w+)["']\]''', script))
        outputs = set(re.findall(r'^  (\w+): \{ Value', aws, re.M)) | set(re.findall(r'^output (\w+)', azure, re.M))
        self.assertTrue(names and names <= outputs, names - outputs)
        self.assertEqual(set(re.findall(r'"([A-Z_]+)": ', script[script.index('settings = '):][:300])),
                         set(re.findall(r'\$\{?([A-Z_]+)', start)))
        parts = int(re.search(r'^  PARTS: (\d+)', workflow, re.M)[1])
        self.assertIn(str(list(range(1, parts + 1))).replace(' ', ''), workflow)
        guide = (READY / '../../references/connect.md').read_text(encoding='utf-8')
        self.assertIn('/.github/workflows/ci-cloud.yml@', guide)  # AWS trusts only this file

    @unittest.skipIf(os.name == 'nt', 'the machines run Linux')
    def test_a_machine_sends_its_results_also_when_a_test_failed(self):
        for code, last in ((0, 'tested part 2 of 3'), (1, 'exit 1')):
            with self.subTest(code), tempfile.TemporaryDirectory() as folder:
                here = Path(folder)
                (here / 'repo/tools').mkdir(parents=True)
                (here / 'repo/tools/ci_checks.py').write_text(
                    f'import sys\nprint("tested part", sys.argv[3], "of", sys.argv[5])\nsys.exit({code})\n')
                subprocess.run(['tar', 'czf', here / 'code.tgz', '-C', here / 'repo', '.'], check=True)
                script = (READY / 'start.sh').read_text(encoding='utf-8').replace('/work', f'{folder}/work')
                if not shutil.which('timeout'):  # a Mac has none
                    script = script.replace('timeout --kill-after=30 "${MINUTES}m" ', '')
                subprocess.run(['sh', '-c', script], check=True, env={
                    **os.environ, 'PART': '2', 'PARTS': '3', 'MINUTES': '1',
                    'CODE_URL': f'file://{folder}/code.tgz', 'RESULT_URL': f'file://{folder}/sent.tgz'})
                with tarfile.open(here / 'sent.tgz') as archive:
                    self.assertEqual(archive.extractfile('./log.txt').read().decode().splitlines()[-1], last)


if __name__ == '__main__':
    unittest.main()
