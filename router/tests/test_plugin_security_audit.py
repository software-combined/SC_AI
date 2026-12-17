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
TEMPLATE = PLUGIN / 'skills/security-audit/assets/report-template.md'
SCOPE = ('Scope | Code and systems\n'
         'Check | C1 | Orders | How long does the application ask to retain backups?\n'
         'Check | S1 | Database | How long does production keep backups?\n'
         'Check | S2 | Database | Did the last restore test meet the recovery target?\n')
RESULTS = ('Result | C1 | Code | 74bc105 retention.py:14 | The application requests 30 days.\n'
           'Result | S1 | Settings | 2026-12-16 B7 | Production keeps seven days against the required 30.\n'
           'Result | S2 | Settings | 2026-12-16 E1 | The restore test met its target.\n')


def sample_report():
    values = {
        'Company or service': 'Orders', 'Date': '16 December 2026',
        'Main result': 'Backups expire too soon',
        'Business impact': 'An error found after seven days could affect recovery.',
        'Code assessment': 'Complete', 'Systems assessment': 'Complete',
        'Largest remaining uncertainty': 'We do not know which older copies remain available.',
        'Owner role': 'Platform lead', 'First action': 'Apply the 30-day rule.',
        'Findings and closure checks': 'F1 · Check the live rule after release. <script>example</script>',
        'Source status': 'Checked', 'Source evidence': 'The application requests 30 days.',
        'Infrastructure status': 'Checked', 'Infrastructure evidence': 'Seven days live. Restore passed (E1).',
        'Tracker status': 'Checked', 'Tracker evidence': 'The team closed the backup ticket.',
    }
    return re.sub(r'{{(.*?)}}', lambda match: values[match[1]], TEMPLATE.read_text(encoding='utf-8'))


class SecurityAuditTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.script = PLUGIN / 'scripts/build_report.py'
        (self.folder / 'scope.md').write_text(SCOPE, encoding='utf-8')
        (self.folder / 'evidence.md').write_text(RESULTS + 'E1: private restore evidence', encoding='utf-8')
        self.report = self.folder / 'report.md'
        self.report.write_text(sample_report(), encoding='utf-8')
        self.review = self.folder / 'independent.md'

    def run_helper(self, *args):
        return subprocess.run([sys.executable, '-I', str(self.script), str(self.folder), *args],
                              cwd=self.folder, capture_output=True, text=True, timeout=10)

    def check_review(self, digest, reply):
        self.review.write_text(reply, encoding='utf-8')
        return self.run_helper('--check', digest, '--review', str(self.review))

    def review_reply(self, digest):
        return (f'Report {digest}\n'
                'Evidence — Pass — The live rule differs from the closed ticket.\n'
                'ASD-STE100 — Pass — The instructions are short and use direct verbs.\n'
                'Cognitive load — Pass — The platform lead must extend backups. Only production was checked.\n'
                'Verified | C1 | Revision 74bc105 requests 30 days.\n'
                'Verified | S1 | B7 confirms seven days. Policy requires 30.\n'
                'Verified | S2 | E1 confirms the restore met the target.\n')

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
            self.assertEqual((entry.parent / 'assets/report-template.md').read_bytes(), TEMPLATE.read_bytes())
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
        self.assertIn('Restore passed (E1)', page)
        self.assertIn('&lt;script&gt;', page)
        self.assertNotIn('<script>', page)
        self.assertNotIn('private restore evidence', page)
        review = self.review_reply(digest)
        self.assertEqual(self.check_review(digest, review).returncode, 0)
        for name in ('scope.md', 'evidence.md', 'report.md', 'report.html'):
            with self.subTest(name=name):
                path = self.folder / name
                original = path.read_bytes()
                path.write_bytes(original + b' change')
                self.assertNotEqual(self.check_review(digest, review).returncode, 0)
                path.write_bytes(original)

    def test_missing_or_overloaded_sections_never_create_a_reading_copy(self):
        report = sample_report()
        action = '- Platform lead — Apply the 30-day rule.'
        for invalid in ('Inadequate.', TEMPLATE.read_text(encoding='utf-8'),
                        report.replace('Main gap — ', ''), report.replace('Platform lead', ''),
                        report.replace(action, ''), report.replace(action, '\n'.join([action] * 4)),
                        report.replace('An error', 'Repeated words. ' * 50),
                        report.replace('## Findings and checks', '## Other'),
                        report.replace('F1 · Check the live rule after release. <script>example</script>', ''),
                        report.replace('## Evidence and limits', ''),
                        report.split('- Issue tracking')[0], report.replace('Checked', 'Safe')):
            with self.subTest(invalid=invalid):
                (self.folder / 'report.html').unlink(missing_ok=True)
                self.report.write_text(invalid, encoding='utf-8')
                self.assertNotEqual(self.run_helper().returncode, 0)
                self.assertFalse((self.folder / 'report.html').exists())

    def test_no_finding_does_not_require_an_invented_action(self):
        (self.folder / 'scope.md').write_text(
            'Scope | Code only\nCheck | C1 | Orders | Does the code apply the rule?', encoding='utf-8')
        (self.folder / 'evidence.md').write_text(
            'Result | C1 | Code | rev1 orders.py:14 | The implementation matches the retention rule.',
            encoding='utf-8')
        self.report.write_text(
            '# Orders · Draft\n## No issues in the reviewed code\nThe code applies the policy.\n'
            'Step 1 (application code) — Complete · Step 2 (deployed systems) — Not requested\n'
            'Main gap — None within this source-only review.\n### What to do first\nNo action proposed.\n'
            '## Findings and checks\nNo confirmed findings in the reviewed files.\n'
            '## Evidence and limits\n- Source control · Checked — We checked the rule in rev1 orders.py:14.\n'
            '- Infrastructure · Not checked — Outside scope.\n- Issue tracking · Not applicable — No tracker.\n',
            encoding='utf-8')
        self.assertEqual(self.run_helper().returncode, 0)

    def test_preparation_and_missing_work_cannot_pass_as_assessment(self):
        for evidence in ('Access confirmed. Release approved. Ticket closed.',
                         RESULTS.replace('Settings', 'Release'),
                         RESULTS.replace('Settings', 'Blocked'),
                         RESULTS.replace('2026-12-16 B7', 'Access confirmed'),
                         RESULTS.replace('74bc105 retention.py:14', 'Release approved'),
                         RESULTS.split('Result | S2')[0], RESULTS + RESULTS,
                         RESULTS.replace('S2', 'S3')):
            with self.subTest(evidence=evidence):
                (self.folder / 'evidence.md').write_text(evidence, encoding='utf-8')
                self.assertNotEqual(self.run_helper().returncode, 0)
                self.assertFalse((self.folder / 'report.html').exists())

    def test_audit_requires_both_steps_even_if_the_other_step_is_complete(self):
        for key in ('C1', 'S1', 'S2'):
            with self.subTest(check=key):
                evidence = re.sub(rf'Result \| {key} .*', f'Result | {key} | Blocked | E2 | Missing record.', RESULTS)
                (self.folder / 'evidence.md').write_text(evidence, encoding='utf-8')
                self.assertNotEqual(self.run_helper().returncode, 0)
                self.assertFalse((self.folder / 'report.html').exists())

    def test_systems_only_does_not_claim_a_full_audit(self):
        scope = 'Scope | Systems only\nCheck | S1 | Database | How long does the rule keep backups?'
        (self.folder / 'scope.md').write_text(scope, encoding='utf-8')
        (self.folder / 'evidence.md').write_text(RESULTS.splitlines()[1], encoding='utf-8')
        self.assertNotEqual(self.run_helper().returncode, 0)
        report = sample_report().replace('Step 1 (application code) — Complete',
                                         'Step 1 (application code) — Not requested')
        self.report.write_text(report, encoding='utf-8')
        self.assertEqual(self.run_helper().returncode, 0)

    def test_shipped_example_keeps_the_actions_ahead_of_the_evidence(self):
        self.report.write_bytes(TEMPLATE.with_name('report-example.md').read_bytes())
        self.assertEqual(self.run_helper().returncode, 0)
        page = (self.folder / 'report.html').read_text(encoding='utf-8')
        self.assertLess(page.index('Platform lead'), page.index('ORD-42'))
        self.assertIn('Main gap —', page)

    def test_final_check_requires_all_three_reasoned_verdicts_on_this_report(self):
        digest = self.run_helper().stdout.strip()
        reply = self.review_reply(digest)
        self.assertNotEqual(self.run_helper('--check', digest).returncode, 0)
        for invalid in (reply.replace(digest, '0' * 64), reply.split('Cognitive load')[0],
                        reply.replace('ASD-STE100 — Pass', 'ASD-STE100 — Revise'),
                        reply.replace('Evidence — Pass', 'Evidence — Blocked'),
                        reply.replace('The platform lead', '{{owner}}'),
                        reply.split('The platform lead')[0], reply + 'Unresolved objection.'):
            with self.subTest(invalid=invalid):
                self.assertNotEqual(self.check_review(digest, invalid).returncode, 0)
        self.assertEqual(self.check_review(digest, reply).returncode, 0)

    def test_fact_checker_must_cover_each_result_including_failed_controls(self):
        digest = self.run_helper().stdout.strip()
        reply = self.review_reply(digest)
        for invalid in (reply.split('Verified')[0], reply.split('Verified | S2')[0],
                        reply.replace('C1', 'S1'), reply.replace('S1', 'S3'),
                        reply.replace('E1 confirms the restore met the target.', '')):
            self.assertNotEqual(self.check_review(digest, invalid).returncode, 0)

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
