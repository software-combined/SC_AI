"""The security audit always produces a report and reaches both clients intact."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from tests.test_agent_skills import release, skills

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / 'plugins/development/scg-security-audit'
SKILL = PLUGIN / 'skills/security-audit'
TEMPLATE = SKILL / 'assets/report-template.md'
EXAMPLE = SKILL / 'assets/report-example.md'


def headings(text):
    return re.findall(r'^## (.+)$', text, re.MULTILINE)


def columns(text):
    """The header cells of every table, in order."""
    return [re.split(r' *\| *', row) for row in re.findall(r'^\| *(.+?) *\|\n\| ---', text, re.MULTILINE)]


def coverage(text):
    """Area -> result from the tables under What we checked."""
    section = text.split('### Step 1, application code')[1].split('\n## ')[0]
    rows = re.findall(r'^\| ([^|]+?) \| ([^|]+?) \| [^|]*\| [^|]*\|$', section, re.MULTILINE)
    return {area: result for area, result in rows if area not in ('Area', '---')}


class SecurityAuditTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.report = self.folder / 'report.md'
        self.output = self.folder / 'report.html'

    def build(self, *options):
        script = PLUGIN / 'scripts/build_report.py'
        return subprocess.run([sys.executable, '-I', str(script), *options, str(self.report)], cwd=self.folder,
                              capture_output=True, text=True, timeout=10)

    def page(self, text):
        self.report.write_text(text, encoding='utf-8')
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(result.stdout.strip()), self.output)
        self.note = result.stderr
        return self.output.read_text(encoding='utf-8')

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

    def test_every_audit_outcome_produces_a_report(self):
        template = TEMPLATE.read_text(encoding='utf-8')
        example = EXAMPLE.read_text(encoding='utf-8')
        outcomes = {
            'stopped before any check': (template, 'Step 2 not started'),
            'every read refused': (template.replace('not started', 'refused'), 'Step 1 refused'),
            'failed backups and no restore record': (
                '### 1. 33 of 33 backup jobs failed\nNobody could show a test restore.', '33 of 33 backup jobs failed'),
            'no fact check': (example.replace('**Fact check:** Done', '**Fact check:** Not done'), '>Not done</span>'),
            'own layout': ('We could open the code only. Any customer can read any order.', 'the code only'),
        }
        for name, (text, expected) in outcomes.items():
            with self.subTest(name):
                self.assertIn(expected, self.page(text))

    def test_an_updated_report_replaces_the_old_page(self):
        self.assertIn('First result', self.page('First result'))
        page = self.page('Second result')
        self.assertIn('Second result', page)
        self.assertNotIn('First result', page)

    def handover(self, report, code, status):
        self.report.write_text(report, encoding='utf-8')
        result = self.build('--final')
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertIn(status, result.stderr)
        page = self.output.read_text(encoding='utf-8')
        self.assertIn(f'<strong>{status}</strong>', page)
        self.assertIn('Backups are deleted after 7 days', page)
        self.assertEqual(self.report.read_text(encoding='utf-8'), report)
        return page

    def test_findings_only_review_cannot_finish_a_sample(self):
        example = EXAMPLE.read_text(encoding='utf-8')
        report = re.sub(r'(?m)^\| ([^|]+) \| (?:Checked|Not checked|Not applicable|Partly checked) \| .+$',
                        r'| \1 | Partly checked | One sample read. | To do |', example)
        report = re.sub(r'(?m)^- \*\*Coverage review.+\n', '', report)
        page = self.handover(report, 1, 'Draft')
        for total in (8, 9):
            self.assertIn(f'0 of {total} areas fully checked', page)
        self.assertNotIn('>Done</span>', page)
        self.assertIn('<strong>Draft</strong>', self.page(report))

    def test_exhausted_access_is_partial_even_if_zero_areas_are_complete(self):
        example = EXAMPLE.read_text(encoding='utf-8')
        self.handover(example, 3, 'Partial audit')
        blocked = re.sub(r'(?m)^\| ([^|]+) \| (?:Checked|Not checked|Not applicable|Partly checked) \| .+$',
                         r'| \1 | Partly checked | Read summary only. | Blocked · Read denied · Owner to verify. |',
                         example).replace('2 | 2 | 0 | Release', '2 | 0 | 2 | Release')
        blocked = blocked.replace('1 | 1 | 0 | Service', '1 | 0 | 1 | Service')
        blocked = blocked.replace('code:** Checked', 'code:** Partly checked · 0 of 8 areas fully checked')
        page = self.handover(blocked.replace('6 of 9', '0 of 9'), 3, 'Partial audit')
        self.assertIn('0 of 9 areas fully checked', page)
        self.assertNotIn('>Done</span>', page)

    def test_only_an_explicit_limit_can_exclude_a_step(self):
        example = EXAMPLE.read_text(encoding='utf-8')
        limited = re.sub(r'(?m)^\| 2 \| (?:Production account|Security tracker) .+\n', '', example)
        start, rest = limited.split('### Step 2, deployed systems')
        rest = re.sub(r'(?m)^\| ([^|]+) \| (?:Checked|Not checked|Partly checked) \| .+$',
                      r'| \1 | Outside scope | User requested code only. | None |', rest)
        limited = start.replace('Partly checked · 6 of 9 areas fully checked', 'Outside scope')
        report = limited + '### Step 2, deployed systems' + rest
        self.handover(report, 1, 'Draft')
        self.handover(report.replace('— Full', '— Limited · Code only'), 0, 'Limited review')

    def test_complete_audit_can_have_findings_but_no_unfinished_work(self):
        report = re.sub(r'(?m)\| (?:Not checked|Partly checked) \| .+ \| Blocked · .+$',
                        '| Checked | Inspected the full record. | None |', EXAMPLE.read_text(encoding='utf-8'))
        report = report.replace('1 | 0 | 1 | Hosting', '1 | 1 | 0 | Hosting')
        report = report.replace('Partly checked · 6 of 9 areas fully checked', 'Checked')
        self.handover(report, 0, 'Full audit')
        row = next(line for line in report.splitlines() if line.startswith('| Admin access |'))
        cases = [
            (row, ''), (row, row + '\n' + row), ('1 | 1 | 0 | Hosting', '2 | 1 | 0 | Hosting'),
            ('| Checked |', '| Probably |'), ('| None |', '| To do |'), ('**Fact check:** Done', '**Fact check:** No'),
            ('**Coverage review** — Done ·', '**Coverage review** —'), ('— Full', '— Limited · '),
            ('| Checked |', '| Not applicable |'), ('| Checked |', '| Outside scope |'),
            ('Release list', '{{Missing source}}'), ('| Checked |', '| Not checked |'),
            ('code:** Checked', 'code:** Not checked'), ('### Scope inventory', '### Missing'),
        ]
        for before, after in cases:
            with self.subTest(before=before, after=after):
                self.handover(report.replace(before, after), 1, 'Draft')

    def test_a_single_unfinished_area_prevents_handover(self):
        example = EXAMPLE.read_text(encoding='utf-8')
        for work in ('To do', 'None', 'Blocked · Access denied', 'Blocked ·  · Ask owner'):
            with self.subTest(work=work):
                self.handover(re.sub(r'Blocked · Restore .+ \|', work + ' |', example), 1, 'Draft')

    def test_only_a_missing_report_is_an_error(self):
        self.assertNotEqual(self.build().returncode, 0)
        self.assertFalse(self.output.exists())

    def test_report_text_never_becomes_active_content(self):
        page = self.page('# <script>alert(1)</script>\n- `<img src=x>` [open](https://example.invalid)\n'
                         '| **<b>Area</b>** | " onclick="x |\n| --- | --- |\n| <i>x</i> | y |\n')
        for tag in ('<script', '<img', '<a ', '<b>', '<i>', '" onclick'):
            self.assertNotIn(tag, page)
        self.assertIn('&lt;script&gt;', page)
        self.assertIn("default-src 'none'", page)

    def test_layout_keeps_lists_tables_and_wrapped_lines(self):
        page = self.page('Wrapped\nparagraph\n\n1. **Lead:** first\n   step\n\n2. second\n\n'
                         '| Area | Result |\n| --- | --- |\n| Backups | Checked |\n')
        self.assertIn('<p>Wrapped paragraph</p>', page)
        self.assertEqual(page.count('<ol>'), 1)
        self.assertIn('<li><strong>Lead:</strong> first step</li>', page)
        self.assertIn('<th data-label="Area">Area</th><th data-label="Result">Result</th>', page)
        self.assertIn('<td data-label="Area"><div>Backups</div></td>', page)
        self.assertNotIn('---', page)

    def test_each_step_result_comes_from_its_own_table(self):
        def table(*results):
            return '| Area | Result |\n| --- | --- |\n' + ''.join(f'| Any | {result} |\n' for result in results)
        count = 'Partly checked · {} of {} areas fully checked'.format
        # Name: the typed result, what is under its heading, the result on the page. The first six are typed wrong.
        steps = {
            'Wrong count': (count(1, 8), table('Partly checked', 'Not checked', 'Not applicable'), count(0, 2)),
            'Wrong count, more words': (count(2, 2) + ' (live excluded)', table('Checked', 'Not checked'),
                                        count(1, 2) + ' (live excluded)'),
            'Open area hidden': ('Checked', table('Checked', 'Partly checked'), count(1, 2)),
            'All checked': ('Partly checked', table('Checked', '**Checked** · code', 'Not applicable'), 'Checked'),
            'None checked': ('Checked · 3 of 5 apps', table('Not checked', 'Not checked'),
                             'Not checked · 3 of 5 apps'),
            'Two apps': (count(1, 1), table('Checked') + '#### Second app\n' + table('Not checked'), count(1, 2)),
            'No count, more words': ('**Partly checked** · no backups', table('Checked', 'Not checked'),
                                     '**Partly checked** · 1 of 2 areas fully checked · no backups'),
            'Right count': ('Partly checked · 1 of 2 areas fully\n  checked (live excluded)',
                            table('Checked', 'Not checked'), count(1, 2) + ' (live excluded)'),
            'Unclear table': (count(1, 2), table('Checked', 'Looks fine', 'Not checked'), count(1, 2)),
            'No table': (count(1, 2), 'We ran out of time.\n', count(1, 2)),
            'No count': ('Partly checked', table('Checked', 'Not checked'), count(1, 2)),
        }
        summary = ''.join(f'- **{name}:** {typed}\n' for name, (typed, _, _) in steps.items())
        history = ('- 3 of 8 areas need a login.\n\n'
                   f'| Step | Last audit |\n| --- | --- |\n| Wrong count | {count(1, 8)} |\n')
        details = ''.join(f'\n### {name}\n\n{text}' for name, (_, text, _) in steps.items())
        page = self.page(summary + history + details)
        shown = dict(re.findall(r'<th scope="row">(.+?)</th><td>(.+?)</td>', page))
        expected = {name: result.replace('**', '').replace(' · ', ' ', 1) for name, (_, _, result) in steps.items()}
        self.assertEqual({name: re.sub('<[^>]+>', '', text) for name, text in shown.items()}, expected)
        self.assertIn('Partly checked</span> 1 of 8 areas fully checked</div></td></tr></tbody></table>', page)
        self.assertIn('<li>3 of 8 areas need a login.</li>', page)
        wrong = list(steps)[:6]
        self.assertEqual(self.note.splitlines()[1:], [f'- **{name}:** {steps[name][2]}' for name in wrong])
        self.page(EXAMPLE.read_text(encoding='utf-8'))
        self.assertEqual(self.note, '')

    def test_ratings_and_details_become_labels_and_tables(self):
        page = self.page('| Critical | High | Medium | Low |\n| --- | --- | --- | --- |\n| 0 | 2 | 1 | 1 |\n\n'
                         '**High** · Confirmed · since May\n\n'
                         '- **Problem:** Backups fail\n- **Fix** \u2014 Repair them\n')
        self.assertIn('<table class=counts>', page)
        self.assertIn('<span class="tag high">High</span> <span class="tag confirmed">Confirmed</span> since May', page)
        self.assertIn('<tr><th scope="row">Problem</th><td>Backups fail</td></tr>'
                      '<tr><th scope="row">Fix</th><td>Repair them</td></tr>', page)
        guide = (SKILL / 'references/report.md').read_text(encoding='utf-8')
        words = set(re.findall(r'^\| ([^|]+) \| [^|]+ \|$', guide, re.MULTILINE)) - {'Rating', 'Result', '---'}
        page = self.page('\n\n'.join(words))
        self.assertEqual({word for word in words if f'>{word}</span>' in page}, words)
        self.assertEqual(len(words), 9)

    @unittest.skipUnless(os.name == 'posix', 'the command is for a POSIX shell')
    def test_the_settings_command_shows_names_and_never_values(self):
        checks = (SKILL / 'references/checks.md').read_text(encoding='utf-8')
        command = re.search(r'^sed .+ <file>$', checks, re.MULTILINE)[0].replace('<file>', 'settings')
        (self.folder / 'settings').write_text(
            'API_KEY=hidden\nexport TOKEN=hidden\n  "name": "hidden",\n"hidden:x"\n- hidden\nhidden==\n'
            "define('KEY', 'hidden:x');\nrun --password hidden --host=db\n<key>hidden:x</key>\n", encoding='utf-8')
        result = subprocess.run(['sh', '-c', command], cwd=self.folder, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.stdout.split(), ['API_KEY', 'TOKEN', '"name"'], result.stderr)

    def test_every_area_in_the_checklist_starts_as_not_checked(self):
        checks = (SKILL / 'references/checks.md').read_text(encoding='utf-8')
        areas = []
        for table in re.findall(r'\| Area \| Problems to look for \|\n\| --- \| --- \|\n((?:\|.+\n)+)', checks):
            areas += re.findall(r'^\| ([^|]+?) \|', table, re.MULTILINE)
        areas.append('Security tickets')
        self.assertIn('## Security tickets', checks)
        self.assertGreater(len(areas), 10)
        rows = coverage(TEMPLATE.read_text(encoding='utf-8'))
        self.assertEqual(list(rows.items()), [(area, 'Not checked') for area in areas])

    def test_the_example_follows_the_template(self):
        template, example = (path.read_text(encoding='utf-8') for path in (TEMPLATE, EXAMPLE))
        self.assertEqual(headings(example), headings(template))
        self.assertEqual(columns(example), columns(template))
        self.assertEqual(list(coverage(example)), list(coverage(template)))
        self.assertNotIn('{{', example)

    def test_every_fixed_column_width_matches_a_template_column(self):
        style = (PLUGIN / 'scripts/build_report.py').read_text(encoding='utf-8')
        fixed = set(re.findall(r'\[data-label="([^"]+)"\]', style))
        self.assertIn('Rating', fixed)
        self.assertLessEqual(fixed, set(sum(columns(TEMPLATE.read_text(encoding='utf-8')), [])))


if __name__ == '__main__':
    unittest.main()
