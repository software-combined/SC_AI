"""Exercise the delivered security audit from outside the reviewed project."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from tests.test_agent_skills import release, skills

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / 'plugins/development/scg-security-audit'


class SecurityAuditTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.script = PLUGIN / 'scripts/build_report.py'
        (self.folder / 'scope.md').write_text('Application and storage', encoding='utf-8')
        (self.folder / 'evidence.md').write_text('E1: settings read denied', encoding='utf-8')
        (self.folder / 'report.md').write_text(
            '# Sample review\n\n## Summary\n\nPartial coverage.\n\n'
            '## Coverage\n\n- Storage blocked (E1).\n- <script>example</script>\n',
            encoding='utf-8')

    def run_helper(self, *args):
        return subprocess.run([sys.executable, '-I', str(self.script), str(self.folder), *args],
                              cwd=self.folder, capture_output=True, text=True, timeout=10)

    def test_marketplace_delivers_the_same_review_to_both_clients(self):
        entries = json.loads((ROOT / '.agents/plugins/marketplace.json').read_text(encoding='utf-8'))
        self.assertEqual([ROOT / item['source']['path'] for item in entries['plugins']
                          if item['name'] == PLUGIN.name], [PLUGIN])
        target = self.folder / 'marketplace'
        skills.write_marketplace(target, ROOT / 'plugins')
        bundled = set(release.plugin_files(ROOT / 'router'))
        for manifest in ('.agents/plugins/marketplace.json', '.claude-plugin/marketplace.json'):
            data = json.loads((target / manifest).read_text(encoding='utf-8'))
            source, = [item['source'] for item in data['plugins'] if item['name'] == PLUGIN.name]
            delivered = target / (source['path'] if isinstance(source, dict) else source)
            entry = delivered / 'skills/security-audit/SKILL.md'
            self.assertEqual(list(delivered.rglob('SKILL.md')), [entry])
            for page in delivered.rglob('*.md'):
                for link in re.findall(r'\]\(([^)]+)\)', page.read_text(encoding='utf-8')):
                    if '://' not in link:
                        path = (page.parent / link.split('#')[0]).resolve()
                        self.assertTrue(path.is_relative_to(delivered.resolve()) and path.is_file(), link)
            for file in [entry, *delivered.rglob('*.md'), delivered / 'scripts/build_report.py',
                         entry.parent / 'agents/openai.yaml']:
                original = PLUGIN / file.relative_to(delivered)
                self.assertIn(original.relative_to(ROOT).as_posix(), bundled)
                self.assertEqual(file.read_bytes(), original.read_bytes())

    def test_report_preserves_gaps_escapes_text_and_detects_changes(self):
        built = self.run_helper()
        self.assertEqual(built.returncode, 0, built.stderr)
        digest = built.stdout.strip()
        self.assertRegex(digest, r'^[0-9a-f]{64}$')
        page = (self.folder / 'report.html').read_text(encoding='utf-8')
        self.assertIn('Storage blocked (E1)', page)
        self.assertIn('&lt;script&gt;', page)
        self.assertNotIn('<script>', page)
        self.assertNotIn('settings read denied', page)
        self.assertEqual(self.run_helper('--check', digest).returncode, 0)
        for name in ('scope.md', 'evidence.md', 'report.md', 'report.html'):
            with self.subTest(name=name):
                path = self.folder / name
                original = path.read_bytes()
                path.write_bytes(original + b' change')
                self.assertNotEqual(self.run_helper('--check', digest).returncode, 0)
                path.write_bytes(original)

    def test_missing_inputs_and_existing_reports_are_preserved(self):
        evidence = self.folder / 'evidence.md'
        evidence.unlink()
        self.assertNotEqual(self.run_helper().returncode, 0)
        output = self.folder / 'report.html'
        self.assertFalse(output.exists())
        evidence.write_bytes(b'new evidence')
        output.write_bytes(b'prior report')
        self.assertNotEqual(self.run_helper().returncode, 0)
        self.assertEqual(output.read_bytes(), b'prior report')
