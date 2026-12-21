"""Keep partial work visible without awarding a level or closing it by mistake."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tests.test_plugin_codebase_readiness import SCRIPTS, SKILL, run


class TargetReportTests(unittest.TestCase):
    def setUp(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = work / 'results.json'
        self.report = work / 'report.html'
        framework = json.loads((SKILL / 'references/framework.json').read_text(encoding='utf-8'))
        self.items = {i['code']: i for d in framework['dimensions'] for i in d['items']}
        self.check = {'requirement': 'Use shared <types>', 'status': 'open',
                      'evidence': 'Orders still copy the <reply>.', 'doneWhen': 'Every caller imports the schema.'}
        self.review = {'checkedBy': 'subagent', 'held': 22, 'changed': [], 'rejected': [],
                       'secondCheck': {'questions': ['1.1', '4.4', '2.1'], 'held': 3}}
        self.answers = {
            code: {'itemCode': code, 'reason': 'Partial', 'evidence': 'guide.md',
                   'answer': {'kind': 'scored', 'level': 4},
                   'target': {'level': 5, 'checks': [dict(self.check)]}}
            for code in self.items
        }
        self.results = {'repository': 'example/shop', 'commit': 'abc1234', 'assessedAt': '2026-12-12',
                        'summary': 'Shop audit', 'findings': [], 'answers': list(self.answers.values()),
                        'frameworkId': framework['id'], 'measurementVersion': '0.1.12', 'fileSelection': 'default',
                        'verification': self.review, 'actions': [{'itemCodes': [c]} for c in ('1.1', '4.4', '2.1')]}

    def build(self, *options):
        self.source.write_text(json.dumps(self.results), encoding='utf-8')
        return run('build_report.py', self.source, self.report, *options)

    def page(self):
        built = self.build('--require-targets')
        self.assertEqual(built.returncode, 0, built.stderr)
        return self.report.read_text(encoding='utf-8')

    def checklist_id(self, code):
        self.source.write_text(json.dumps(self.results), encoding='utf-8')
        identifiers = run('report_targets.py', self.source)
        self.assertEqual(identifiers.returncode, 0, identifiers.stderr)
        return json.loads(identifiers.stdout)[code]

    def test_partial_work_does_not_score_or_close_a_target(self):
        self.review['secondCheck']['questions'].append('6.1')
        item = self.answers['6.1']
        item['answer']['level'] = 2
        item['target']['level'] = 4
        item['target']['checks'].append({**self.check, 'requirement': 'Publish schema', 'status': 'met',
                                         'evidence': 'Schema in orders.json', 'doneWhen': 'Schema validates.'})
        self.results['findings'] = [
            {'id': 'F01', 'title': 'Share a schema', 'itemCodes': ['6.1'], 'status': 'verified',
             'plan': 'plans/shop/orders/001-share-schema.md', 'evidence': 'orders.json',
             'doneWhen': 'Schema validates.'}
        ]
        plan = self.source.parent / self.results['findings'][0]['plan']
        plan.parent.mkdir(parents=True)
        plan.write_text('Plan')
        page = self.page()
        plan.unlink()
        self.assertEqual(self.build('--require-targets').returncode, 1)
        self.assertEqual(self.build().returncode, 1)
        plan.touch()
        self.assertEqual(self.build().returncode, 1)
        for snippet in ('3.91', '86 points across 22 scored questions', 'Target 4', '1 of 2 checks met',
                        'Use shared &lt;types&gt;', 'Orders still copy the &lt;reply&gt;.', self.check['doneWhen'],
                        'Schema in orders.json', '1 verified', 'href="#finding-1"'):
            self.assertIn(snippet, page)
        self.assertNotIn('Target confirmed', page)
        self.assertIn(self.items['6.1']['descriptors'][3]['text'], page)

    def test_target_requires_independent_reassessment_on_the_same_commit(self):
        target = self.answers['1.1']['target']
        target['level'] = 4
        target['checks'][0]['status'] = 'met'
        self.assertIn('Awaiting independent reassessment', self.page())
        target['review'] = {'commit': 'abc1234', 'level': 4, 'evidence': 'Reviewed all <areas>.',
                            'checklistId': self.checklist_id('1.1')}
        page = self.page()
        self.assertIn('Target confirmed', page)
        self.assertIn('Reviewed all &lt;areas&gt;.', page)
        answer = self.answers['1.1']
        for field, value in [('reason', 'Edited'), ('evidence', 'Other source'), ('mapIds', ['other'])]:
            with self.subTest(field=field):
                original = answer.get(field)
                answer[field] = value
                self.assertEqual(self.build().returncode, 1)
                if original is None:
                    del answer[field]
                else:
                    answer[field] = original
        for second in (None, {'skipped': 'offline'}, {'questions': ['4.4', '2.1'], 'held': 2}):
            with self.subTest(second=second):
                self.review['secondCheck'] = second
                self.assertEqual(self.build('--require-targets').returncode, 1)
        self.review['secondCheck'] = {'questions': ['1.1', '4.4', '2.1'], 'held': 3}
        for key, value in (('commit', 'old'), ('level', 3), ('evidence', '')):
            with self.subTest(key=key):
                target['review'][key], old = value, target['review'][key]
                self.assertEqual(self.build().returncode, 1)
                target['review'][key] = old
        self.results['verification']['checkedBy'] = 'self'
        self.assertEqual(self.build().returncode, 1)

    def test_review_does_not_carry_over_to_a_new_target_or_edited_check_on_the_same_commit(self):
        answer = self.answers['4.4']
        answer['answer']['level'] = 5
        target = answer['target']
        target['level'] = 4
        target['checks'][0]['status'] = 'met'
        target['review'] = {'commit': 'abc1234', 'level': 5, 'evidence': 'Checked staging.',
                            'checklistId': self.checklist_id('4.4')}
        self.assertIn('Target confirmed', self.page())
        target['level'] = 5
        self.assertEqual(self.build().returncode, 1)
        target['level'] = 4
        target['checks'][0]['doneWhen'] = 'A new acceptance condition.'
        self.assertEqual(self.build().returncode, 1)

    def test_an_updated_descriptor_invalidates_confirmation_under_the_same_framework_id(self):
        target = self.answers['4.4']['target']
        target['level'] = 4
        target['checks'][0]['status'] = 'met'
        target['review'] = {'commit': 'abc1234', 'level': 4, 'evidence': 'Checked staging.',
                            'checklistId': self.checklist_id('4.4')}
        self.assertIn('Target confirmed', self.page())

        # Replay the same results with an updated copy of the installed question.
        scripts = self.source.parent / 'scripts'
        scripts.mkdir()
        for name in ('build_report.py', 'report_targets.py'):
            shutil.copyfile(SCRIPTS / name, scripts / name)
        skill = self.source.parent / 'skills' / SKILL.name
        shutil.copytree(SKILL, skill)
        path = skill / 'references/framework.json'
        framework = json.loads(path.read_text(encoding='utf-8'))
        item = next(i for d in framework['dimensions'] for i in d['items'] if i['code'] == '4.4')
        item['descriptors'][3]['text'] = 'The shared site must also show its revision.'
        path.write_text(json.dumps(framework), encoding='utf-8')
        replay = self.source.parent / 'replay.html'
        changed = run(scripts / 'build_report.py', self.source, replay, '--require-targets')
        self.assertEqual(changed.returncode, 1)
        self.assertIn('4.4', changed.stderr)
        self.assertFalse(replay.exists())

    def test_each_pull_request_can_have_a_preview_without_a_shared_site_for_merged_changes(self):
        answer = self.answers['4.4']
        answer['answer']['level'] = 5
        answer['target'] = {'level': 4, 'checks': [{
            'requirement': 'Shared staging', 'status': 'open', 'evidence': 'Previews expire on merge.',
            'doneWhen': 'A shared site shows the merged changes.'}]}
        page = self.page()
        self.assertIn('Target 4 · 0 of 1 checks met', page)
        self.assertNotIn('Target confirmed', page)
        answer['target']['review'] = {'commit': 'abc1234', 'level': 5, 'evidence': 'Checked.',
                                      'checklistId': self.checklist_id('4.4')}
        self.assertEqual(self.build().returncode, 1)

    def test_unreadable_and_inapplicable_do_not_earn_points_or_targets(self):
        self.answers['5.1'].update(evidence='Not checked: No access', answer={'kind': 'unanswered'}, target={
            'level': None, 'checks': [{**self.check, 'status': 'blocked', 'requirement': 'Get branch evidence'}]})
        self.answers['2.4']['answer'] = {'kind': 'not-applicable'}
        del self.answers['2.4']['target']
        self.answers['3.1']['answer']['level'] = 5
        self.answers['3.1']['target']['checks'][0]['status'] = 'met'
        page = self.page()
        for snippet in ('81 points across 20 scored questions', 'Get branch evidence', 'Evidence needed',
                        'Not applicable', 'Awaiting independent reassessment'):
            self.assertIn(snippet, page)
        self.assertNotIn('Target 6', page)
        self.answers['5.1']['target']['level'] = 4
        self.assertEqual(self.build().returncode, 1)

    def test_incomplete_or_contradictory_checklists_cannot_silently_pass(self):
        answer = self.answers['6.1']
        for bad in (None, {}, {'level': 6, 'checks': [self.check]}, {'level': 5, 'checks': []},
                    {'level': 5, 'checks': [self.check, self.check]},
                    {'level': 5, 'checks': [{**self.check, 'evidence': ' '}]},
                    {'level': 5, 'checks': [{**self.check, 'status': 'met'}]},
                    {'level': 5, 'checks': [self.check], 'review': {}},
                    {'level': True, 'checks': [self.check]}):
            with self.subTest(bad=bad):
                answer['target'] = bad
                built = self.build()
                self.assertEqual(built.returncode, 1)
                self.assertIn('6.1', built.stderr)
                self.assertFalse(self.report.exists())
        del answer['target']
        self.assertEqual(self.build().returncode, 1)

    def test_new_audits_require_evidence_and_review_but_allow_pending_self_checks(self):
        self.results['verification'] = {'checkedBy': 'self', 'secondCheck': {'skipped': 'Unavailable'}}
        self.assertIn('The scoring agent itself', self.page())
        del self.results['verification']
        self.assertEqual(self.build('--require-targets').returncode, 1)
        self.results['verification'] = self.review
        for field in ('evidence', 'reason'):
            self.answers['1.3'][field] = ' '
            self.assertEqual(self.build('--require-targets').returncode, 1)
            self.answers['1.3'][field] = 'src/rules.cc'

    def test_second_check_covers_low_scores_and_disputes_or_records_a_reason(self):
        self.answers['1.2']['answer']['level'] = 2
        self.review['rejected'] = [{'itemCode': '1.3', 'why': 'A local limit is enforced.'}]
        self.assertEqual(self.build().returncode, 1)
        self.review['secondCheck']['questions'].append('1.2')
        self.assertEqual(self.build().returncode, 1)
        self.review['secondCheck']['questions'].append('1.3')
        self.assertIn('5 questions', self.page())
        self.review['secondCheck'] = {'skipped': ' '}
        self.assertEqual(self.build().returncode, 1)

    def test_strict_audit_rejects_omissions_but_archives_still_render(self):
        for answer in self.answers.values():
            del answer['target']
        self.answers['1.1']['answer']['level'] = 4.0
        self.assertEqual(self.build().returncode, 1)
        del self.results['measurementVersion'], self.results['fileSelection']
        self.assertEqual(self.build('--require-targets').returncode, 1)
        self.assertEqual(self.build().returncode, 0)
        self.assertNotIn('Target confirmed', self.report.read_text(encoding='utf-8'))

    def test_new_report_refuses_an_obsolete_measurement_even_if_prior_version_matches(self):
        self.results['measurementVersion'] = '0.1.11'
        self.results['comparison'] = {'priorMeasurementVersion': '0.1.11'}
        built = self.build('--require-targets')
        self.assertEqual(built.returncode, 1)
        self.assertIn('measurementVersion', built.stderr)
        self.assertFalse(self.report.exists())

    def test_small_gain_is_visible_only_for_comparable_score_sets(self):
        prior = dict.fromkeys(self.items, 4.0)
        prior['1.1'] = 3
        self.results['frameworkId'] = 'codebase-ai'
        comparison = {'priorCommit': 'abc1233', 'priorLevels': prior, 'priorRepository': 'example/shop',
                      'priorUnit': 'repository', 'priorFrameworkId': 'codebase-ai', 'descriptorsMatch': True,
                      'priorMeasurementVersion': '0.1.12', 'priorFileSelection': 'default'}
        self.results['comparison'] = comparison
        page = self.page()
        self.assertIn('Previous average 3.95 on the same questions', page)
        self.assertIn('4.00', page)
        self.assertIn('abc1233', page)
        for field, value in [('priorCommit', ' '), ('priorRepository', 'example/other'),
                             ('priorUnit', 'service'), ('priorFrameworkId', 'old'), ('descriptorsMatch', False),
                             ('priorMeasurementVersion', 'old'), ('priorFileSelection', 'different')]:
            with self.subTest(field=field):
                self.results['comparison'] = {**comparison, field: value}
                self.assertIn('No comparable prior score', self.page())
        self.results['comparison'] = {'priorCommit': 'abc1233', 'priorLevels': prior}
        self.assertIn('No comparable prior score', self.page())
        self.results['comparison'] = comparison
        for invalid in [None, True, 2.5]:
            prior['1.1'] = invalid
            self.assertIn('No comparable prior score', self.page())
