"""Offline execution of the release workflow's shell contract."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.test_native_beta_assets import NATIVE_NAMES, publish
from tests.loading import load

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT.parent / '.github/workflows'
RELEASE = (WORKFLOWS / 'release.yml').read_text()
MAIN_ACCEPTANCE = "github.event_name == 'pull_request' && github.base_ref == 'main'"
NOT_A_TEXT_EDIT = "(github.event.action != 'edited' || github.event.changes.base)"


def run_block(name, text=None):
    step = (text if text is not None else RELEASE).split(f'      - name: {name}\n', 1)[1]
    block = re.search(r'        run: \|\n((?:          [^\n]*\n|\n)+)', step)
    return textwrap.dedent(block[1])


@unittest.skipUnless(os.name == 'posix' and shutil.which('bash'),
                     'release workflow runs on Ubuntu')
class ReleaseShellTests(unittest.TestCase):
    def test_release_uses_existing_tag_and_matching_download_url(self):
        base = (ROOT / 'packaging/VERSION').read_text().strip()
        for channel, suffix in [('stable', ''), ('beta', '-beta'),
                                ('stable', '-express'), ('beta', '-beta-express')]:
            with self.subTest(channel=channel), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                # Build the real bundle; gh is the sole external boundary.
                (work / 'packaging').symlink_to(ROOT / 'packaging', target_is_directory=True)
                bin_dir = work / 'bin'; bin_dir.mkdir()
                (bin_dir / 'python').symlink_to(sys.executable)
                gh = bin_dir / 'gh'
                gh.write_text(f'#!{sys.executable}\nimport json,sys\n'
                              'if sys.argv[1:3] == ["release", "view"]: sys.exit(1)\n'
                              'open("gh-args.json", "w").write(json.dumps(sys.argv[1:]))\n')
                gh.chmod(0o700)
                tag = f'v{base}{suffix}'
                env = {**os.environ, 'PATH': f'{bin_dir}{os.pathsep}{os.environ["PATH"]}',
                       'GITHUB_REF_NAME': tag, 'GITHUB_RUN_NUMBER': '42',
                       'GITHUB_SHA': 'a' * 40, 'GITHUB_ENV': str(work / 'env'),
                       'GITHUB_SERVER_URL': 'https://github.com',
                       'GITHUB_REPOSITORY': 'example/router', 'CHANNEL': channel}
                subprocess.run(['bash', '-e', '-c', run_block('Build bundle')],
                               cwd=work, env=env, check=True, capture_output=True)
                latest = json.loads((work / 'dist/latest.json').read_text())
                self.assertEqual(latest['version'], f'{base}.42')
                self.assertEqual(latest['channel'], channel)
                self.assertIs(latest['express'], suffix.endswith('-express'))
                self.assertEqual((work / 'env').read_text(), f'CHANNEL={channel}\n')
                self.assertEqual(latest['url'],
                                 f'https://github.com/example/router/releases/download/{tag}/'
                                 f'ai-router-{base}.42.tar.gz')
                shutil.copy(work / 'dist/latest.json', work / 'dist/release-latest.json')
                if channel == 'beta':
                    native = work / 'native-artifacts'
                    native.mkdir()
                    for target, fixture_name in NATIVE_NAMES.items():
                        name = fixture_name.replace('1.2.3.4', latest['version'])
                        body = target.encode()
                        (native / name).write_bytes(body)
                        (native / (name + '.json')).write_text(json.dumps(dict(
                            artifact=name, target=target, version=latest['version'], channel='beta',
                            native_signature='unsigned', sha256=latest['sha256'],
                            artifact_sha256=hashlib.sha256(body).hexdigest())))
                    seed, public = publish.verify.generate_keypair()
                    sign = work / 'synthetic-signing-seed'
                    sign.write_text(seed)
                    with mock.patch.object(publish.verify, 'FEED_PUBLIC_KEY', public):
                        publish.stage_beta(SimpleNamespace(artifacts=native, dist=work / 'dist',
                            stage_beta=work / 'beta-assets', sign=sign, channel='beta',
                            macos_arm64_only=False, dry_run=False))
                    (work / 'dist/feed-latest.json.sig').write_bytes(b'synthetic feed signature')
                subprocess.run(['bash', '-e', '-c', run_block('Create release')],
                               cwd=work, env=env, check=True, capture_output=True)
                args = json.loads((work / 'gh-args.json').read_text())
                self.assertEqual(args[:3], ['release', 'create', tag])
                self.assertIn('--verify-tag', args)
                self.assertNotIn('--target', args)
                self.assertEqual(args[args.index('--title') + 1], tag)
                self.assertEqual('--prerelease' in args, channel == 'beta')

    def test_moved_or_deleted_tag_cannot_publish_the_feed(self):
        sha = 'a' * 40
        for remote, status, publishes in [(sha, '0', True), ('b' * 40, '0', False),
                                           ('', '1', False)]:
            with self.subTest(remote=remote), tempfile.TemporaryDirectory() as tmp:
                env = {**os.environ, 'GITHUB_SHA': sha, 'TAG_RESPONSE': remote,
                       'CHANNEL': 'beta', 'NATIVE_INSTALLERS_ACCEPTED': 'true',
                       'TAG_STATUS': status, 'GITHUB_REPOSITORY': 'example/router',
                       'GITHUB_REF_NAME': 'v0.6.123-beta'}
                stubs = '''
                    gh() {
                      if [ "$1" != api ]; then return 1; fi
                      case "$2" in */releases) return 0;; esac
                      printf '%s\\n' "$*" > api-args
                      printf '%s\\n' "$TAG_RESPONSE"
                      return "$TAG_STATUS"
                    }
                    aws() { printf 'seed-bytes\\n'; }
                    python() {
                      case "$*" in
                        *--prepare-only*) mkdir -p dist; touch dist/release-latest.json;;
                        *publish_feed.py*) touch published;;
                      esac
                    }
                '''
                result = subprocess.run(
                    ['bash', '-e', '-c', textwrap.dedent(stubs)
                     + run_block('Publish to the update feed')],
                    cwd=tmp, env=env, capture_output=True)
                self.assertEqual(result.returncode == 0, publishes)
                self.assertEqual((Path(tmp) / 'published').exists(), publishes)
                self.assertIn('commits/refs%2Ftags%2Fv0.6.123-beta',
                              (Path(tmp) / 'api-args').read_text())


class InstallerCiGateTests(unittest.TestCase):
    """Plan 156: scoped native installer checks behind the one Test gate."""
    CHECK = (WORKFLOWS / 'check.yml').read_text()

    def test_required_gate_waits_for_all_scoped_jobs(self):
        self.assertIn(
            'needs: [changes, installer-macos, installer-windows, desktop-menus, plugin-schedulers, hook-adapter, unit-suite, windows-standard, static]',
            self.CHECK)
        self.assertIn('if: ${{ !cancelled() && ' + NOT_A_TEXT_EDIT + ' }}', self.CHECK)
        self.assertIn('NEEDS: ${{ toJSON(needs) }}', self.CHECK)

    def test_standard_user_job_runs_the_account_launcher_during_main_acceptance(self):
        job = self.CHECK.split('\n  windows-standard:', 1)[1].split('\n  unit-suite:', 1)[0]
        self.assertIn('needs: changes', job)
        self.assertIn("if: needs.changes.result == 'success'", job)
        self.assertIn('runs-on: windows-latest', job)
        self.assertIn('persist-credentials: false', job)
        self.assertIn('./tools/run_windows_standard.ps1 -Python (Get-Command python).Source', job)

    def test_the_hook_adapter_tests_run_on_windows_and_posix(self):
        job = self.CHECK.split('hook-adapter:', 1)[1]
        self.assertIn('fail-fast: false', job)
        self.assertIn("          - {os: ubuntu-latest, args: ''}", job)
        for index in (0, 1):
            self.assertIn("          - {os: windows-latest, args: '--workers 2 --worker %s'}" % index, job)
        self.assertIn('run: python tools/ci_unittest.py ${{ matrix.args }} --report', job)
        self.assertIn('support/git-hooks/tests', job)

    @unittest.skipUnless(os.name == 'posix' and shutil.which('bash'),
                         'runs the workflow step through a POSIX shell with a '
                         'shell-script git stub; the gate itself runs on Ubuntu')
    def test_the_scope_step_fails_closed_and_writes_the_output(self):
        # A failed diff must not silently skip the native checks.
        block = run_block('Installer scope', self.CHECK)
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp) / 'bin'
            bin_dir.mkdir()
            stub = bin_dir / 'git'
            stub.write_text('#!/bin/sh\nprintf "%s\\n" "$GIT_STUB_OUTPUT"\n'
                            'exit "$GIT_STUB_STATUS"\n')
            stub.chmod(0o700)
            out = Path(tmp) / 'scope.out'
            env = {**os.environ, 'PATH': f'{bin_dir}{os.pathsep}{os.environ["PATH"]}',
                   'VERIFICATION_BASE': 'origin/main',
                   'GIT_STUB_OUTPUT': 'packaging/install.py',
                   'GIT_STUB_STATUS': '0', 'GITHUB_OUTPUT': str(out)}
            subprocess.run(['bash', '-e', '-c', block], cwd=ROOT, env=env,
                           check=True, capture_output=True)
            self.assertIn('installer=true', out.read_text())
            env['GIT_STUB_STATUS'] = '128'
            failed = subprocess.run(['bash', '-e', '-c', block], cwd=ROOT, env=env,
                                    capture_output=True)
            self.assertNotEqual(failed.returncode, 0)
            env.update(VERIFICATION_BASE='', GIT_STUB_STATUS='0')
            missing = subprocess.run(['bash', '-e', '-c', block], cwd=ROOT, env=env,
                                     capture_output=True)
            self.assertNotEqual(missing.returncode, 0)

    def test_installer_jobs_are_scope_selected_for_main_acceptance(self):
        for job in ('installer-macos', 'installer-windows'):
            self.assertIn(f'{job}:', self.CHECK)
        # The producer wiring too: without the step id and the job output no
        # installer job is ever selected, however correct the consumer is.
        self.assertIn('id: scope', self.CHECK)
        self.assertIn('installer: ${{ steps.scope.outputs.installer }}', self.CHECK)
        self.assertIn(MAIN_ACCEPTANCE, self.CHECK)
        self.assertIn("if: needs.changes.outputs.installer == 'true'", self.CHECK)
        self.assertNotIn('github.event.before', self.CHECK)
        self.assertIn('tools/ci_scope.py --installer', self.CHECK)
        self.assertIn('tools/ci_scope.py --installer-tests', self.CHECK)
        self.assertIn('runs-on: macos-latest', self.CHECK)
        self.assertIn('runs-on: windows-latest', self.CHECK)

    def test_runtime_containment_modules_are_never_installer_scoped(self):
        # Plan 156 guard: runtime coverage (port-hijack hardening, shutdown
        # auth, drain, containment, policy scans) must always run in the
        # default suite, never hide behind the installer opt-in.
        tool = ROOT / 'tools' / 'ci_scope.py'
        module = load(tool, 'router_ci_scope')
        listed = set(module.INSTALLER_TESTS)
        for name in ('tests.test_lifecycle', 'tests.test_agent_containment',
                     'tests.test_stream_containment', 'tests.test_policy_scans'):
            with self.subTest(module=name):
                self.assertNotIn(name, listed)

    def test_releases_require_acceptance_before_publishing(self):
        self.assertNotIn('tools/ci_scope.py --installer-tests', RELEASE)
        self.assertNotIn('unittest discover', RELEASE)
        self.assertIn('fetch-depth: 0', RELEASE)
        self.assertIn('actions: read', RELEASE)
        self.assertIn('actions/workflows/check.yml/runs?head_sha=$HEAD_SHA&event=pull_request', RELEASE)
        self.assertIn('.event == "pull_request"', RELEASE)
        self.assertIn('select(.name == "Change scope" and .conclusion == "success")', RELEASE)
        self.assertLess(RELEASE.index('name: Require an accepted commit'),
                        RELEASE.index('uses: ./.github/actions/setup'))
        self.assertLess(RELEASE.index('name: Require an accepted commit'),
                        RELEASE.index('name: Build bundle'))

    def test_release_acceptance_runs_only_for_pull_requests_into_main(self):
        proof = "github.event_name == 'push' && startsWith(github.ref_name, 'cyril/windows-arm-ci-proof-')"
        self.assertIn('ACCEPTANCE: ${{ (' + MAIN_ACCEPTANCE + ') || (' + proof + ') }}', self.CHECK)
        self.assertIn("    branches: [development, 'cyril/windows-arm-ci-proof-*']\n",
                      self.CHECK.split('  push:\n', 1)[1])
        self.assertIn(f'if: &acceptance {NOT_A_TEXT_EDIT} && (({MAIN_ACCEPTANCE}) || ({proof}))',
                      self.CHECK)
        self.assertIn(f"({proof}) && 'Diagnostic acceptance (Windows ARM64)'", self.CHECK)
        for name in ('plugin-schedulers', 'hook-adapter', 'unit-suite'):
            job = re.split(r'\n  \S', self.CHECK.split(f'  {name}:\n', 1)[1], maxsplit=1)[0]
            self.assertIn('if: *acceptance', job)

    @unittest.skipUnless(shutil.which('git') and shutil.which('bash'), 'requires git and bash')
    def test_release_requires_an_accepted_commit_for_its_channel(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp, 'bin'); bin_dir.mkdir()
            gh = bin_dir / 'gh'
            # Every call leaves a marker. RUNS lists Check run ids ('old' began before
            # main last moved), SCOPE counts successful Change scope jobs; 'error' fails.
            gh.write_text('#!/bin/sh\ntouch gh-called\ncase "$2" in\n'
                          '  */jobs*) [ "$SCOPE" = error ] && { echo 1; exit 1; }; echo "$SCOPE";;\n'
                          '  *) [ "$RUNS" = error ] && { echo 7; exit 1; }; for r in $RUNS; do [ "$r" = old ] && echo "6 1" || echo "$r 9999999999"; done;;\nesac\n',
                          newline='\n'); gh.chmod(0o700)
            env = {**os.environ, 'PATH': f'{bin_dir}{os.pathsep}{os.environ["PATH"]}',
                   'GITHUB_REPOSITORY': 'example/router', 'GIT_AUTHOR_NAME': 'Probe', 'GIT_COMMITTER_NAME': 'Probe',
                   'GIT_AUTHOR_EMAIL': 'probe@example.invalid', 'GIT_COMMITTER_EMAIL': 'probe@example.invalid'}
            def git(*args, stdin=None):
                return subprocess.run(['git', *args], cwd=tmp, env=env, input=stdin,
                                      text=True, capture_output=True, check=True).stdout.strip()
            git('init', '--quiet')
            tree = git('mktree', stdin='')
            other = git('mktree', stdin=f"100644 blob {git('hash-object', '-w', '--stdin', stdin='x')}\tf\n")
            base = git('commit-tree', tree, '-m', 'base')
            main_only = git('commit-tree', tree, '-p', base, '-m', 'main only')
            develop_only = git('commit-tree', tree, '-p', base, '-m', 'develop only')
            feature = git('commit-tree', tree, '-p', base, '-m', 'merged feature commit')
            develop_tip = git('commit-tree', tree, '-p', develop_only, '-p', feature, '-m', 'merge')
            unmerged = git('commit-tree', tree, '-p', develop_only, '-m', 'unmerged')
            release = git('commit-tree', tree, '-p', main_only, '-p', develop_tip, '-m', 'release')
            drifted = git('commit-tree', other, '-p', main_only, '-p', develop_tip, '-m', 'drifted')
            git('update-ref', 'refs/remotes/origin/main',
                git('commit-tree', tree, '-p', release, '-p', drifted, '-m', 'main tip'))
            git('update-ref', 'refs/remotes/origin/development', develop_tip)
            beta, stable = 'v0.6.123-beta', 'v0.6.123'
            # (tag, commit, Check run ids, Change scope count, publishes, asks gh)
            for tag, sha, runs, scope, allowed, asks_gh in (
                    (beta, develop_only, '', 0, True, False), (beta, develop_tip, '', 0, True, False),
                    (beta + '-express', develop_only, '', 0, True, False), (beta, main_only, '', 0, True, False),
                    (beta, unmerged, '7', 1, False, False), (beta, '0' * 40, '7', 1, False, False),
                    (beta, feature, '', 0, False, False), (stable, develop_only, '7', 1, False, False),
                    (stable + '-express', develop_only, '7', 1, False, False), (stable, release, 'old', 1, False, True),
                    (stable, '0' * 40, '7', 1, False, False), (stable, main_only, '7', 1, False, False),
                    (stable, drifted, '7', 1, False, False), (stable, release, '', 1, False, True),
                    (stable, release, '7', 0, False, True), (stable, release, 'error', 1, False, True),
                    (stable, release, '7', 'error', False, True), (stable, release, '7', 'noise', False, True),
                    (stable, release, 'old 8', 1, True, True), (stable + '-express', release, '7', 1, True, True)):
                with self.subTest(tag=tag, sha=sha, runs=runs, scope=scope):
                    Path(tmp, 'gh-called').unlink(missing_ok=True)
                    result = subprocess.run(
                        [shutil.which('bash'), '-e', '-c', run_block('Require an accepted commit')],
                        cwd=tmp, env={**env, 'GITHUB_REF_NAME': tag, 'GITHUB_SHA': sha,
                                     'RUNS': runs, 'SCOPE': str(scope)}, capture_output=True)
                    self.assertEqual(result.returncode == 0, allowed, repr((result.returncode, result.stdout, result.stderr)))
                    self.assertEqual(Path(tmp, 'gh-called').exists(), asks_gh, repr((result.returncode, result.stdout, result.stderr)))

    @unittest.skipUnless(shutil.which('jq'), 'requires jq to evaluate the gh filters')
    def test_acceptance_queries_only_count_successful_main_pull_request_runs(self):
        runs_jq, jobs_jq = re.findall(r"--jq '([^']+)'", RELEASE)[:2]
        sha = 'a' * 40
        accepted = {'id': 7, 'head_sha': sha, 'event': 'pull_request',
                    'status': 'completed', 'conclusion': 'success', 'created_at': '1970-01-01T00:01:40Z'}
        scope = {'name': 'Change scope', 'conclusion': 'success'}
        cases = [(runs_jq, {'workflow_runs': [accepted]}, '7 100'),
                 (runs_jq, {'workflow_runs': [{**accepted, 'conclusion': 'failure'}]}, ''),
                 (runs_jq, {'workflow_runs': [{**accepted, 'status': 'in_progress'}]}, ''),
                 (runs_jq, {'workflow_runs': [{**accepted, 'event': 'push'}]}, ''),
                 (runs_jq, {'workflow_runs': [{**accepted, 'head_sha': 'b' * 40}]}, ''),
                 (jobs_jq, {'jobs': [scope]}, '1'),
                 (jobs_jq, {'jobs': [{**scope, 'conclusion': 'skipped'}]}, '0'),
                 (jobs_jq, {'jobs': [{**scope, 'name': 'Test'}]}, '0')]
        for expression, document, expected in cases:
            with self.subTest(document=document):
                result = subprocess.run(
                    ['jq', '-rc', expression], input=json.dumps(document),
                    env={**os.environ, 'HEAD_SHA': sha}, text=True, capture_output=True, check=True)
                self.assertEqual(result.stdout.strip(), expected)

class WorkflowBoundaryTests(unittest.TestCase):
    def test_release_serializes_feed_and_checks_both_actors(self):
        self.assertIn('group: release-feed\n  cancel-in-progress: false', RELEASE)
        self.assertIn('  queue: max\n', RELEASE)
        for actor in ('github.actor', 'github.triggering_actor'):
            self.assertIn(f'contains(fromJSON(\'["SC-Cyril", "BrentJMaxwell"]\'), {actor})', RELEASE)

    def test_public_prs_keep_read_only_checks_on_both_targets(self):
        check = (WORKFLOWS / 'check.yml').read_text()
        self.assertIn('pull_request:\n    branches: [main, development]', check)
        self.assertIn('types: [opened, synchronize, reopened, edited]', check)
        self.assertIn('permissions:\n  contents: read', check)
        self.assertIn('persist-credentials: false', check)
        # A title or body edit must not cancel running checks, and a skipped
        # gate must not carry the required name Test (skipped reads as passed).
        self.assertIn("!github.event.changes.base && format('-text-edit-{0}', github.run_id) || '' }}", check)
        self.assertIn("|| (" + NOT_A_TEXT_EDIT + " && 'Test' || 'Skipped for a title or body edit') }}\n", check)
        self.assertNotIn('pull_request_target:', check)

if __name__ == '__main__':
    unittest.main()
