"""The readiness report keeps every finding linked to its fix plan."""
import json
from pathlib import Path
import tempfile
import unittest

from tests.test_plugin_codebase_readiness import SKILL, run


class FindingsReportTests(unittest.TestCase):
    def setUp(self):
        framework = json.loads((SKILL / 'references/framework.json').read_text(encoding='utf-8'))
        answers = [{'itemCode': item['code'], 'answer': {'kind': 'scored', 'level': 4}}
                   for dim in framework['dimensions'] for item in dim['items']]
        self.finding = {
            'id': 'F01', 'title': 'Checkout has no <label>', 'itemCodes': ['2.4'],
            'evidence': 'Checkout.tsx:12 shows an unnamed input.', 'status': 'open',
            'plan': 'plans/shop/checkout/001-name-the-field.md',
            'doneWhen': 'The checkout field has an accessible name.',
        }
        self.results = {
            'repository': 'example/repo', 'commit': 'abc1234', 'assessedAt': '2026-12-09',
            'summary': 'Shop audit', 'answers': answers, 'findings': [self.finding],
        }
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.input = work / 'results.json'
        self.report = work / 'report.html'

    def build(self):
        self.input.write_text(json.dumps(self.results), encoding='utf-8')
        return run('build_report.py', self.input, self.report)

    def test_every_finding_shows_its_evidence_status_plan_and_closure_check(self):
        self.results['findings'].append({**self.finding, 'id': 'F02', 'status': 'blocked',
                                        'title': 'Checkout preview is unavailable', 'itemCodes': ['4.4']})
        built = self.build()
        self.assertEqual(built.returncode, 0, built.stderr)
        page = self.report.read_text(encoding='utf-8')
        for snippet in ('Audit findings', 'Checkout has no &lt;label&gt;', 'Checkout preview is unavailable',
                        'Open', 'Blocked', 'Plan for F01', 'Plan for F02', self.finding['evidence'],
                        self.finding['doneWhen'], f'href="{self.finding["plan"]}"'):
            self.assertIn(snippet, page)

    def test_invalid_finding_is_rejected_before_html_is_written(self):
        for updates in ({'itemCodes': ['4.9']}, {'status': 'done'}, {'plan': 'plans/../outside.md'},
                        {'plan': 'javascript:alert(1)'}, {'doneWhen': ''}):
            with self.subTest(updates=updates):
                self.results['findings'] = [{**self.finding, **updates}]
                built = self.build()
                self.assertEqual(built.returncode, 1)
                self.assertIn('findings', built.stderr)
                self.assertFalse(self.report.exists())
        self.results['findings'] = [self.finding, dict(self.finding)]
        self.assertEqual(self.build().returncode, 1)
