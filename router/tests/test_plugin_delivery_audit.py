"""The public report and weekly data use the same cutoffs and evidence."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from .test_plugin_delivery_velocity import ZONES, run, run_file, write


@unittest.skipUnless(ZONES, 'this host has no time zone data')
class Audit(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / 'results.json'
        self.report = self.folder / 'review.html'
        self.period = {'from': '2026-11-14T00:00:00+11:00', 'until': '2026-11-30T09:00:00+11:00'}
        write(self.path, run_file(period=self.period, teamOnly=True, names='anonymised'))
        (self.folder / 'summary.md').write_text('The team recorded the changes.', encoding='utf-8')

    def merge(self):
        result = run('merge.py', self.folder)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(self.path.read_text(encoding='utf-8'))

    def test_deployment_proof_and_test_share(self):
        record = {'id': 'a', 'product': 'App', 'finishedAt': '2026-11-16T09:00:00Z',
                  'environment': 'live', 'production': True, 'version': '1', 'outcome': 'success'}
        tests = [{'id': 'one', 'finishedAt': record['finishedAt'], 'product': 'App',
                  'stage': 'review', 'executions': 8, 'passed': 6}]
        tests += [dict(tests[0], id='two', product='API', executions=2, passed=2, stage='after')]
        delivery = {'products': ['App', 'API'], 'production': {'confidence': 'Verified'},
                    'records': [record, record, dict(record, id='b', release=False)],
                    'tests': {'complete': True, 'records': tests + tests[:1]},
                    'builds': {'complete': True, 'records': [{'id': '3', 'finishedAt': record['finishedAt'],
                                                             'outcome': 'success'}]}}
        write(self.folder / 'delivery.json', delivery)
        data = self.merge()
        row = data['audit']['full']
        self.assertEqual((row['builds'], row['production'], row['releases']), (1, 2, 1))
        self.assertEqual((row['sessions'], row['executions'], row['review']), (2, 10, 8))
        self.assertEqual(data['audit']['products'][0]['testShare'], 80)
        for bad in [dict(record, version=''), dict(record, outcome='failed'), dict(record, outcome=None)]:
            write(self.folder / 'delivery.json', dict(delivery, records=[bad]))
            self.assertNotEqual(run('merge.py', self.folder).returncode, 0)

    def test_history_at_boundaries_and_report(self):
        bug = {'id': 'b', 'type': 'bug', 'states': [['2026-11-15T13:00:00Z', 'open'],
               ['2026-11-17T13:00:00Z', 'waiting'], ['2026-11-18T13:00:00Z', 'active'],
               ['2026-11-19T13:00:00Z', 'waiting'], ['2026-11-23T13:00:00Z', 'closed']]}
        old = {'id': 'a', 'type': 'task', 'states': [['2025-03-01T00:00:00Z', 'open']]}
        extra = {'id': 'c', 'type': 'task', 'states': [['2026-11-14T01:00:00Z', 'open'],
                 ['2026-11-19T00:00:00Z', 'closed'], ['2026-11-28T00:00:00Z', 'active']]}
        history = {'complete': True, 'records': [old, bug, bug, extra]}
        write(self.folder / 'work.json', {'history': history})
        data = self.merge()
        first, last = data['weeks']
        self.assertEqual((first['tickets']['completed'], last['tickets']['completed']), (1, 0))
        start, week, end, tail = data['audit']['rows']
        self.assertEqual((start['new'], week['waiting'], week['returns'], end['reopened']), (1, 1, 1, 1))
        self.assertEqual((end['open'], tail['old'], end['bugShare']), (2, 1, None))
        self.assertEqual(data['audit']['total']['bugShare'], 50)
        self.assertEqual(data['audit']['full']['bugMean'], 4)
        self.assertEqual(run('build_report.py', self.path, self.report).returncode, 0)
        text = self.report.read_text(encoding='utf-8')
        self.assertIn('<svg', text)
        self.assertNotIn('Developer A', text)
        with (self.folder / 'review - Weekly Results.csv').open(encoding='utf-8') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([r['Open tickets'] for r in rows], ['2', '2', '2', '2'])
        self.assertEqual(rows[1]['New bugs (%)'], '100.0')
        self.assertEqual(rows[2]['New bugs (%)'], '')

    def test_incomplete_sections_and_unknown_dates_are_not_zero(self):
        write(self.folder / 'work.json', {'history': {'complete': False, 'records': []}})
        gap = {'why': 'unreadable', 'what': 'Live system history'}
        write(self.folder / 'delivery.json', {'gaps': [gap], 'tests': {'complete': True, 'records': [],
                                                       'coveredFrom': '2026-11-18'}})
        pull = {'id': 'x', 'mergedAt': '2026-11-24T09:00:00Z', 'openedAt': None}
        write(self.folder / 'code.json', {'records': [pull]})
        data = self.merge()
        a, b = data['audit']['rows'][1:3]
        self.assertFalse({'new', 'finished', 'production', 'sessions'} & a.keys())
        self.assertEqual((b['sessions'], b['merged']), (0, 1))
        self.assertIsNone(data['weeks'][1]['prCycleHours'])
        self.assertIsNone(data['weeks'][1].get('tickets'))
        self.assertEqual(data['facts']['notRead']['delivery'], [gap])

    def test_production_needs_evidence_even_for_zero(self):
        test = {'id': 'dev', 'environment': 'test', 'product': 'App', 'production': False,
                'finishedAt': '2026-11-24T10:00:00Z', 'version': '1', 'outcome': 'success'}
        for records in ([], [test]):
            for confidence, expected in [('Inferred', None), ('Verified', 0)]:
                write(self.folder / 'delivery.json', {'records': records, 'products': ['App'],
                                                       'production': {'confidence': confidence}})
                data = self.merge()
                self.assertEqual(data['audit']['full'].get('production'), expected)
                self.assertEqual(data['audit']['products'][0].get('releases'), expected)
                self.assertEqual(data['weeks'][1].get('releases'), expected)
                metrics = json.loads(run('build_report.py', self.path, '--metrics').stdout)['metrics']
                for item in metrics:
                    if item['id'] in ('production-deployments', 'releases'):
                        self.assertEqual(item['value'], expected)

    def test_reopening_excludes_time_closed_from_testing(self):
        states = [[f'2026-11-{day}T00:00:00Z', state] for day, state in
                  [(16, 'waiting'), (18, 'closed'), (27, 'waiting'), (28, 'closed')]]
        ticket = {'id': '1', 'type': 'bug', 'states': states}
        write(self.folder / 'work.json', {'history': {'complete': True, 'records': [ticket]}})
        data = self.merge()
        self.assertEqual(data['facts']['work']['medianDaysWaitingForTesting'], 3)
        self.assertEqual(data['audit']['full']['waitMean'], 12)

    def test_product_labels_are_checked_before_export(self):
        write(self.folder / 'delivery.json', {'products': ['Alex Example service'], 'records': []})
        self.merge()
        self.assertNotEqual(run('build_report.py', self.path, self.report).returncode, 0)
        self.assertFalse(list(self.folder.glob('*.csv')))
        write(self.folder / 'delivery.json', {'products': ['=1+1'], 'records': []})
        self.merge()
        self.assertEqual(run('build_report.py', self.path, self.report).returncode, 0)
        self.assertIn("'=1+1", (self.folder / 'review - Products.csv').read_text(encoding='utf-8'))
        write(self.folder / 'delivery.json', {'records': []})
        self.merge()
        self.assertEqual(run('build_report.py', self.path, self.report).returncode, 0)
        self.assertNotIn('=1+1', (self.folder / 'review - Products.csv').read_text(encoding='utf-8'))
