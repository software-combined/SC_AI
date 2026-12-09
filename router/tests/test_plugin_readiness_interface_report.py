"""The readiness report shows verified interface findings and their limits."""
import json
from pathlib import Path
import tempfile
import unittest

from tests.test_plugin_codebase_readiness import SKILL, run


class InterfaceReportTests(unittest.TestCase):
    def test_report_shows_interface_findings_and_coverage(self):
        framework = json.loads((SKILL / 'references/framework.json').read_text(encoding='utf-8'))
        answers = [{'itemCode': item['code'], 'answer': {'kind': 'scored', 'level': 4}}
                   for dim in framework['dimensions'] for item in dim['items']]
        results = {
            'repository': 'example/repo', 'commit': 'abc1234', 'assessedAt': '2026-12-09',
            'summary': 'Checkout audit', 'answers': answers,
            'notChecked': ['Checkout keyboard behaviour needs a preview.'],
        }
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = work / 'results.json'
        report = work / 'report.html'
        path.write_text(json.dumps(results), encoding='utf-8')
        done = run('build_report.py', path, report)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn('<h2>Interface review</h2>', report.read_text(encoding='utf-8'))

        results['interfaceReview'] = {
            'scope': 'Checkout <dialog>',
            'coverage': 'Source review against docs/UI-UX.md.',
            'findings': [{
                'severity': 'Medium', 'title': 'The draft action is unclear',
                'evidence': 'docs/UI-UX.md:8 calls for Save draft. Checkout.tsx:12 shows <button>Save</button>.',
                'fix': 'Label the action Save draft.',
            }],
        }
        path.write_text(json.dumps(results), encoding='utf-8')
        done = run('build_report.py', path, report)
        self.assertEqual(done.returncode, 0, done.stderr)
        page = report.read_text(encoding='utf-8')
        for text in ('<h2>Interface review</h2>', 'Checkout &lt;dialog&gt;', 'Source review against docs/UI-UX.md.',
                     'Medium', 'The draft action is unclear', 'docs/UI-UX.md:8', 'Checkout.tsx:12',
                     '&lt;button&gt;Save&lt;/button&gt;', 'Label the action Save draft.',
                     'Checkout keyboard behaviour needs a preview.', '22 questions'):
            self.assertIn(text, page)
        self.assertNotIn('<button>Save</button>', page)

        results['interfaceReview']['findings'][0]['severity'] = 'Unknown'
        path.write_text(json.dumps(results), encoding='utf-8')
        invalid = run('build_report.py', path, report)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn('interfaceReview', invalid.stderr)
