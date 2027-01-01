"""Main acceptance overlaps independent checks without weakening its gate."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_workflows import run_block
from tests.test_ci_scope import scope_module

CHECK = Path(__file__).resolve().parents[2] / '.github/workflows/check.yml'
DIAGNOSTIC = CHECK.parent / 'windows-ci-benchmark.yml'


def jobs(path=CHECK):
    text = path.read_text().split('\njobs:\n', 1)[1]
    return dict(re.findall(r'^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)',
                           text, re.MULTILINE | re.DOTALL))


class AcceptancePipelineTests(unittest.TestCase):
    def test_full_suite_can_start_before_native_checks_finish(self):
        pipeline = jobs()
        suite = pipeline['unit-suite']
        self.assertNotIn('\n    needs:', '\n' + suite, 'offline tests are independent')
        command = ('run: python tools/plugin_verification.py --base "$VERIFICATION_BASE" '
                   '--run --workers 4 --report "$RUNNER_TEMP/unit-results.json"')
        self.assertIn(command, suite)
        self.assertIn('fetch-depth: 0', suite)
        self.assertIn("VERIFICATION_BASE: ${{ github.event.pull_request.base.sha || 'origin/main' }}", suite)
        self.assertIn("SCG_RUN_INSTALLER_TESTS: '1'", suite)
        self.assertEqual(sum(command in job for job in pipeline.values()), 1)

    def test_required_gate_waits_for_every_acceptance_job(self):
        pipeline = jobs()
        needs = re.search(r'^    needs: \[([^]]+)\]', pipeline['test'], re.MULTILINE)
        self.assertIsNotNone(needs)
        self.assertEqual({name.strip() for name in needs[1].split(',')},
                         pipeline.keys() - {'test'})
        self.assertIn('unit-suite', needs[1])
        self.assertNotIn('\n    needs:', pipeline['static'])
        self.assertIn('run: python tools/check_policy_scans.py', pipeline['static'])
        self.assertIn('name: CloudFormation lint', pipeline['static'])

    def test_windows_partitions_use_separate_runners_and_all_reach_the_gate(self):
        pipeline = jobs()
        job = pipeline['windows-standard']
        self.assertIn('suite: [core-first, core-second, native-runtime, native-shortcuts]', job)
        self.assertIn('fail-fast: false', job)
        self.assertIn('-Suite ${{ matrix.suite }}', job)
        self.assertIn('runs-on: windows-latest', job)
        self.assertIn('windows-standard', pipeline['test'])

    def test_arm64_installer_shards_use_separate_runners_and_all_reach_the_gate(self):
        pipeline = jobs()
        job = pipeline['installer-windows']
        self.assertIn('windows: ${{ steps.scope.outputs.windows }}', pipeline['changes'])
        self.assertIn('include: ${{ fromJSON(needs.changes.outputs.windows) }}', job)
        rows = [(row['runner'], row['shard']) for row in
                scope_module().windows_matrix(['router/packaging/install.py'])]
        self.assertCountEqual(rows, [('windows-latest', shard) for shard in ('install', 'scheduler', 'recovery')] + [
            ('windows-11-arm', shard) for shard in ('general', *scope_module().ARM_INSTALLER_SHARDS)
        ])
        self.assertIn('fail-fast: false', job)
        self.assertIn('runs-on: ${{ matrix.runner }}', job)
        self.assertIn('INSTALLER_SHARD: ${{ matrix.shard }}', job)
        self.assertIn('--installer-tests "$INSTALLER_SHARD"', job)
        self.assertIn('python -m unittest -v "${tests[@]}"', job)
        self.assertEqual(job.count('if: matrix.contracts'), 3)
        for path, arm in (('router/packaging/install.py', 'retry'), ('router/packaging/VERSION', 'catalogue')):
            contracts = [(row['runner'], row['shard']) for row in scope_module().windows_matrix([path])
                         if row['contracts']]
            self.assertEqual(contracts, [('windows-latest', 'recovery'), ('windows-11-arm', arm)])
        self.assertIn('installer-windows', pipeline['test'])

    @unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'gate runs on Ubuntu')
    def test_failed_prerequisite_guard_runs_before_checkout_in_an_empty_workspace(self):
        guard = jobs()['test']
        self.assertIn('        working-directory: .\n', guard)
        command = run_block('Required jobs', CHECK.read_text())
        native = {'installer-windows', 'installer-macos', 'desktop-menus'}
        with tempfile.TemporaryDirectory() as workspace:
            for acceptance, installer in (('false', ''), ('true', 'false'), ('true', 'true')):
                required = {'static'}
                if acceptance == 'true':
                    required = jobs().keys() - {'test'}
                    if installer == 'false':
                        required -= native
                results = {name: {'result': 'success' if name in required else 'skipped'}
                           for name in jobs().keys() - {'test'}}
                results['changes']['outputs'] = {'installer': installer}

                def runs(values):
                    env = dict(os.environ, ACCEPTANCE=acceptance, NEEDS=json.dumps(values))
                    return subprocess.run(['bash', '-e', '-c', command], env=env, cwd=workspace,
                                          capture_output=True, timeout=10).returncode == 0

                self.assertTrue(runs(results))
                for name in required:
                    with self.subTest(acceptance=acceptance, installer=installer, job=name):
                        self.assertFalse(runs({k: v for k, v in results.items() if k != name}))
                        for state in ('failure', 'cancelled', 'skipped'):
                            self.assertFalse(runs({**results, name: dict(results[name], result=state)}))
                if acceptance == 'true':
                    results['changes']['outputs'] = {}
                    self.assertFalse(runs(results))

    def test_diagnostic_graph_preserves_checks_without_release_authority(self):
        diagnostic = (CHECK.parent / 'windows-ci-benchmark.yml').read_text()
        self.assertIn("branches: ['cyril/windows-ci-bench-*']", diagnostic)
        self.assertIn('name: Diagnostic acceptance (control)', diagnostic)
        self.assertNotIn("&& 'Test'", diagnostic)
        self.assertIn('python tools/plugin_verification.py --full --run --workers 2', diagnostic)
        self.assertIn('echo "installer=true"', diagnostic)
        for name, job in jobs().items():
            if name == 'static':
                # The frozen source comparison still runs static checks inside its gate.
                self.assertIn('run: python tools/check_policy_scans.py', jobs(DIAGNOSTIC)['test'])
                continue
            self.assertIn('\n  ' + name + ':', diagnostic)
            if name == 'installer-macos':
                selector = '$(python tools/ci_scope.py --installer-tests)'
                self.assertIn('python -m unittest -v ' + selector, jobs(DIAGNOSTIC)[name])
                self.assertIn('selection=' + selector, job)
                self.assertIn('python -m unittest -v "${tests[@]}"', job)
                continue
            if name == 'hook-adapter':
                for block in (job, jobs(DIAGNOSTIC)[name]):
                    self.assertIn('discover -s "${{ github.workspace }}/plugins/development/'
                                  'scg-review/support/git-hooks/tests" -v', block)
                    self.assertIn('ubuntu-latest', block)
                    self.assertIn('windows-latest', block)
                continue
            if name not in ('changes', 'windows-standard', 'unit-suite', 'test'):
                for line in job.splitlines():
                    stripped = line.lstrip()
                    if name == 'desktop-menus' and stripped == '- {target: windows/arm64, runner: windows-11-arm}':
                        continue  # Frozen diagnostic workflow also tests source from before ARM64 support.
                    if stripped.startswith(('run:', '- {target:', 'os:')):
                        self.assertIn(line, diagnostic)


class PartitionExperimentTests(unittest.TestCase):
    def test_native_workers_execute_the_verified_shell_they_record(self):
        experiment = jobs(DIAGNOSTIC)
        action = (CHECK.parents[1] / 'actions/diagnostic-powershell/action.yml').read_text()
        self.assertLess(action.index('Get-FileHash'), action.index('Expand-Archive'))
        self.assertLess(action.index('Expand-Archive'), action.index('$version = & $executable'))
        self.assertIn("$version.Trim() -cne '7.6.9'", action)
        self.assertIn('CE7484804C0F0AD4DDA10C958E71ACDAF7EEBFB22505C1B480F89E0E9F1DA94D', action)
        for name in ('windows-control-native', 'windows-native'):
            with self.subTest(job=name):
                block = experiment[name]
                self.assertIn('uses: ./.github/actions/diagnostic-powershell', block)
                self.assertIn('id: pinned-shell', block)
                self.assertEqual(block.count('CI_PWSH: ${{ steps.pinned-shell.outputs.executable }}'), 2)
                self.assertIn('python tools/ci_environment.py --pwsh-executable "$env:CI_PWSH"', block)
                self.assertIn('& $env:CI_PWSH -NoProfile -NonInteractive -ExecutionPolicy Bypass -File', block)

    def test_both_arms_keep_every_platform_and_the_current_control(self):
        experiment = jobs(DIAGNOSTIC)
        self.assertEqual(experiment.keys(), jobs().keys() - {'static'} | {
            'windows-control-native', 'windows-native', 'windows-native-aggregate', 'candidate-test'})
        self.assertIn("|| '[\"core\"]') }}", experiment['windows-standard'])
        self.assertIn('-Suite native -EvidencePath', experiment['windows-control-native'])
        self.assertIn('suite: [native-runtime, native-shortcuts]', experiment['windows-native'])
        self.assertIn('needs: windows-native', experiment['windows-native-aggregate'])
        self.assertIn('run: test "$RESULT" = success', experiment['windows-native-aggregate'])
        common = jobs().keys() - {'test', 'static'}
        for arm, gate, native in (('control', 'test', {'windows-control-native'}),
                                  ('candidate', 'candidate-test', {'windows-native', 'windows-native-aggregate'})):
            prerequisites = re.search(r'^    needs: \[([^]]+)\]', experiment[gate], re.MULTILINE)
            self.assertEqual({name.strip() for name in prerequisites[1].split(',')}, common | native)
            self.assertIn('ARM: ' + arm, experiment[gate])
            self.assertIn('name: Diagnostic acceptance (' + arm + ')', experiment[gate])
        self.assertIn('steps: &acceptance-steps', experiment['test'])
        self.assertIn('steps: *acceptance-steps', experiment['candidate-test'])
        self.assertEqual(DIAGNOSTIC.read_text().count('if-no-files-found: error'), 8)

    @unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'diagnostic gate runs on Ubuntu')
    def test_actual_gate_rejects_every_failed_cancelled_or_unexpected_skipped_prerequisite(self):
        block = run_block('Required jobs', DIAGNOSTIC.read_text())
        for arm in ('control', 'candidate'):
            gate = 'test' if arm == 'control' else 'candidate-test'
            required = re.search(r'^    needs: \[([^]]+)\]', jobs(DIAGNOSTIC)[gate], re.MULTILINE)
            results = {name.strip(): {'result': 'success'} for name in required[1].split(',')}
            def run(values):
                return subprocess.run(['bash', '-e', '-c', block],
                                      env=dict(os.environ, ARM=arm, NEEDS=json.dumps(values)),
                                      capture_output=True, text=True, timeout=10)
            self.assertEqual(run(results).returncode, 0)
            for name, row in results.items():
                for state in ('failure', 'cancelled', 'skipped'):
                    with self.subTest(arm=arm, name=name, state=state):
                        row['result'] = state
                        self.assertNotEqual(run(results).returncode, 0)
                row['result'] = 'success'
            for name in results:
                with self.subTest(arm=arm, missing=name):
                    self.assertNotEqual(run({key: row for key, row in results.items()
                                             if key != name}).returncode, 0)


if __name__ == '__main__':
    unittest.main()
