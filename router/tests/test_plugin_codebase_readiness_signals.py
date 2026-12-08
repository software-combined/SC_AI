"""Codebase readiness measure finds .NET checks, test-strength tools and pinned runtime versions."""
import json
import tempfile
import unittest
from pathlib import Path

from tests.test_plugin_codebase_readiness import git, run


class ReadinessSignalTests(unittest.TestCase):
    def setUp(self):
        self.repo = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q', '-b', 'main')

    def signals(self, files):
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        git(self.repo, 'add', '-A')
        done = run('measure.py', self.repo)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)['signals']

    def test_dotnet_and_test_strength_signals_are_measured(self):
        # No two files set the same signal, so a broken pattern cannot hide behind another file.
        found = self.signals({
            'Arch.Tests/Arch.Tests.csproj': '<PackageReference Include="NetArchTest.Rules" />',
            'Directory.Packages.props': '<PackageReference Include="Microsoft.CodeAnalysis.BannedApiAnalyzers" />',
            'Directory.Build.props': '<Nullable>enable</Nullable><TreatWarningsAsErrors>true</TreatWarningsAsErrors>',
            'Makefile': 'build:\n\tdotnet build\n',
            '.config/dotnet-tools.json': '{"tools": {"dotnet-stryker": {}}}',
            'pyproject.toml': '[dependency-groups]\ndev = ["hypothesis"]\n',
            '.nvmrc': 'x\n', 'global.json': 'x\n',
            'apps/web/.python-version': 'x\n', 'locales/global.json': 'x\n'})
        keys = ('architecture_test', 'lint', 'type_check', 'strict_types', 'warnings_as_errors', 'mutation_test',
                'property_test')
        self.assertEqual([key for key in keys if found[key] is not True], [])
        self.assertEqual(found['toolchain_pin'], ['.nvmrc', 'apps/web/.python-version', 'global.json'])
        (self.repo / 'Directory.Packages.props').unlink()
        self.assertTrue(self.signals({'Makefile': 'check:\n\tdotnet format --verify-no-changes\n'})['lint'])


if __name__ == '__main__':
    unittest.main()
