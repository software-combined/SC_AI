"""A pull request into main selects native acceptance from its actual diff."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.test_ci_pipeline import CHECK
from tests.test_workflows import run_block

COMPONENT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == 'posix' and shutil.which('bash') and shutil.which('git'),
                     'runs the real Ubuntu workflow shell and Git')
class CleanHistoryScopeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.component = self.root / 'router'
        for name in ('tools', 'packaging', 'ai_router'):
            (self.component / name).mkdir(parents=True)
        for tool in ('ci_scope.py', 'ci_catalogue.py', 'ci_skill_report.py', 'plugin_verification.py'):
            shutil.copyfile(COMPONENT / 'tools' / tool, self.component / 'tools' / tool)
        (self.component / 'packaging/install.py').write_text('# Synthetic installer fixture.\n')
        (self.component / 'pyproject.toml').write_text('version = "1.2.2"\ndependencies = []\n')
        self.summary = self.root / '.git/summary'
        self.env = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
                    'GITHUB_OUTPUT': str(self.root / '.git/scope.out'),
                    'GITHUB_STEP_SUMMARY': str(self.summary)}
        self.git('init', '-q')
        self.git('config', 'user.name', 'Example')
        self.git('config', 'user.email', 'test@example.invalid')
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, env=self.env,
                                       text=True, stderr=subprocess.DEVNULL).strip()

    def commit(self):
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture')
        return self.git('rev-parse', 'HEAD')

    def scope(self, base):
        if base:
            self.git('update-ref', 'refs/remotes/origin/main', base)
        block = run_block('Installer scope', CHECK.read_text())
        result = subprocess.run(['bash', '-e', '-c', block], cwd=self.component,
                                env=dict(self.env, VERIFICATION_BASE='origin/main'),
                                capture_output=True, text=True)
        output = Path(self.env['GITHUB_OUTPUT'])
        return result, output.read_text() if output.exists() else ''

    def test_installer_change_selects_native_checks(self):
        (self.component / 'packaging/install.py').write_text('# Synthetic installer change.\n')
        self.commit()
        result, output = self.scope(self.base)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output.splitlines()[0], 'installer=true')
        rows = json.loads(output.splitlines()[1].removeprefix('windows='))
        self.assertEqual([row['shard'] for row in rows],
                         ['install', 'scheduler', 'recovery', 'general',
                          'ownership', 'lifecycle', 'migration', 'retry'])

    def test_catalogue_release_keeps_both_architectures(self):
        (self.component / 'pyproject.toml').write_text('version = "1.2.3"\ndependencies = []\n')
        (self.component / 'packaging/VERSION').write_text('1.2.3\n')
        (self.component / 'ai_router/models.json').write_text('[]\n')
        self.commit()
        result, output = self.scope(self.base)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output.splitlines()[0], 'installer=true')
        rows = json.loads(output.splitlines()[1].removeprefix('windows='))
        self.assertEqual([(row['runner'], row['shard']) for row in rows],
                         [('windows-latest', 'install'), ('windows-latest', 'scheduler'),
                          ('windows-latest', 'recovery'), ('windows-11-arm', 'catalogue')])
        self.assertFalse(self.summary.exists(), 'Only the full ARM matrix needs an advisory comparison')

    def test_dependency_change_restores_native_scheduler_tests(self):
        (self.component / 'pyproject.toml').write_text('version = "1.2.3"\ndependencies = ["new"]\n')
        self.commit()
        result, output = self.scope(self.base)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('installer=true', output)
        self.assertIn('"migration"', output)

    def skill_release(self):
        plugin = 'plugins/development/scg-codebase-readiness'
        (self.root / '.gitignore').write_text('__pycache__/\n')
        registry = self.root / '.agents/plugins/marketplace.json'
        registry.parent.mkdir(parents=True)
        registry.write_text(json.dumps({'plugins': [
            {'name': 'scg-codebase-readiness', 'source': {'path': './' + plugin}}]}))
        (self.component / 'packaging/VERSION').write_text('1.2.2\n')
        manifest = self.root / '.codex-plugin/plugin.json'
        manifest.parent.mkdir()
        manifest.write_text('{"version":"1.2.2"}')
        skill = self.root / plugin / 'skills/readiness/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('Original skill')
        self.base = self.commit()
        for name, text in {
            '.codex-plugin/plugin.json': '{"version":"1.2.3"}',
            'router/pyproject.toml': 'version = "1.2.3"\ndependencies = []\n',
            'router/packaging/VERSION': '1.2.3\n',
            'docs/release/compatibility.md': 'Synthetic release',
            plugin + '/skills/readiness/SKILL.md': 'Readiness',
            plugin + '/references/example.md': 'Supporting guide',
            plugin + '/scripts/measure_build.py': '# Read build declarations',
            'router/tests/test_plugin_readiness_builds.py': '# Regression tests',
        }.items():
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(text)
        return self.commit()

    def test_skill_release_measures_arm_selection_without_changing_jobs(self):
        head = self.skill_release()
        result, output = self.scope(self.base)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = output.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], 'installer=true')
        self.assertEqual([row['shard'] for row in json.loads(lines[1].removeprefix('windows='))],
                         ['install', 'scheduler', 'recovery', 'general',
                          'ownership', 'lifecycle', 'migration', 'retry'])
        self.assertTrue(self.summary.exists(), 'Change scope did not record its prediction')
        report = self.summary.read_text()
        for expected in (self.base, head, 'catalogue', 'migration', '5 → 1'):
            self.assertIn(expected, report)
        self.summary.unlink()
        self.summary.mkdir()
        Path(self.env['GITHUB_OUTPUT']).unlink()
        rerun, repeated = self.scope(self.base)
        self.assertEqual(rerun.returncode, 0, rerun.stderr)
        self.assertIn('comparison unavailable', rerun.stderr)
        self.assertEqual(repeated, output, 'A report failure cannot change the required jobs')

    def test_skill_preview_retains_full_matrix_on_uncertain_changes(self):
        self.skill_release()
        for name, content in [('router/packaging/install.py', 'changed installer'),
                              ('router/pyproject.toml', 'version = "1.2.3"\ndependencies = ["new"]\n'),
                              ('plugins/unknown/skills/example/SKILL.md', 'unknown'),
                              ('plugins/development/scg-codebase-readiness/scripts/new.py', 'unknown'),
                              ('plugins/development/scg-codebase-readiness/skills/readiness/SKILL.md', None)]:
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_bytes() if path.exists() else None
                path.parent.mkdir(exist_ok=True, parents=True)
                if content is None:
                    path.unlink()
                else:
                    path.write_text(content)
                self.commit()
                result, output = self.scope(self.base)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('"migration"', output)
                self.assertIn('5 → 5', self.summary.read_text())
                self.summary.unlink()
                Path(self.env['GITHUB_OUTPUT']).unlink()
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)

    def test_runtime_only_change_keeps_the_actual_diff_scope(self):
        (self.component / 'ai_router/router.py').write_text('# Synthetic runtime-only change.\n')
        self.commit()
        result, output = self.scope(self.base)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output.splitlines()[0], 'installer=false')

    def test_missing_base_branch_remains_a_failure(self):
        result, _ = self.scope(None)
        self.assertNotEqual(result.returncode, 0)
