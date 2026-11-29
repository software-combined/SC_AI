"""Delivery velocity data that was not read in full stays unknown, and bad lane input stops the run."""
import json
from pathlib import Path
import tempfile
import unittest

from tests import test_plugin_delivery_velocity as base
from tests.test_plugin_delivery_velocity import SKILL, ZONES, run, run_file, write


class GapTests(unittest.TestCase):
    def setUp(self):
        self.team = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'billing-team'
        self.results = self.team / '2026-11-30/results.json'

    def build(self, value, *extra):
        write(self.results, value)
        return run('build_report.py', self.results, self.results.with_name('report.html'), *extra)

    @unittest.skipUnless(ZONES, 'this host has no time zone data')
    def test_capped_query_and_unread_source_leave_numbers_unknown(self):
        settings = run_file()
        del settings['weeks']
        write(self.results, settings)
        folder = self.results.parent
        release = {'id': 'r1', 'finishedAt': '2026-11-26T09:00:00+11:00', 'environment': 'production',
                   'production': True, 'product': 'app'}
        capped = {'product': 'reporting service', 'what': 'Deployments of the reporting service', 'why': 'limit'}
        delivery = {'products': ['app', 'reporting service'], 'records': [release], 'gaps': [capped]}
        write(folder / 'delivery.json', delivery)

        def pull(ident, product):
            return {'id': ident, 'openedAt': '2026-11-24T09:00:00+11:00', 'mergedAt': '2026-11-25T09:00:00+11:00',
                    'approvedByOther': True, 'product': product}
        code = {'repositories': [], 'records': [pull('PR 1', 'app'), pull('PR 2', 'reporting service')]}
        write(folder / 'code.json', code)
        write(folder / 'work.json', {'records': [], 'gaps': [{'what': 'Tickets', 'why': 'limit'}]})
        self.assertEqual(run('merge.py', folder).returncode, 0)
        merged = json.loads(self.results.read_text(encoding='utf-8'))
        facts = merged['facts']
        self.assertEqual(set(facts['delivery']['releasesByProduct']['reporting service'].values()), {None},
                         'a query that stopped at its limit is incomplete, not a product with no release')
        self.assertEqual((facts['code']['medianLeadTimeDays'], facts['code']['mergedNotYetInProduction']), (2.0, 0),
                         'a pull request for a product that was not read is left out of lead time')
        self.assertIsNone(merged['weeks'][1]['tickets'], 'a capped ticket query gives unknown counts, not a total')
        self.assertEqual(self.build(merged).returncode, 0)
        page = self.results.with_name('report.html').read_text(encoding='utf-8')
        self.assertIn('Deployments of the reporting service: the delivery query stopped at its limit', page)
        # A source that names no product hides the releases, so lead time cannot be matched: not measured.
        write(self.results, settings)
        write(folder / 'delivery.json', dict(delivery, gaps=[{'what': 'Classic releases', 'why': 'unreadable'}]))
        self.assertEqual(run('merge.py', folder).returncode, 0)
        lead = json.loads(self.results.read_text(encoding='utf-8'))['facts']['code']
        self.assertEqual((lead.get('medianLeadTimeDays'), lead.get('mergedNotYetInProduction')), (None, None))
        # The pull request list stopped at its limit: lead time and "not in production" are unknown.
        write(self.results, settings)
        write(folder / 'delivery.json', dict(delivery, gaps=[]))
        write(folder / 'code.json', dict(code, gaps=[{'what': 'Pull requests', 'why': 'limit'}]))
        self.assertEqual(run('merge.py', folder).returncode, 0)
        lead = json.loads(self.results.read_text(encoding='utf-8'))['facts']['code']
        self.assertEqual((lead.get('medianLeadTimeDays'), lead.get('mergedNotYetInProduction')), (None, None))
        self.assertIsNone(lead['medianHoursOpen'], 'a pull request list cut short gives no cycle time')
        # Two products listed, one shipped: a pull request with no product cannot be matched to its own release.
        write(self.results, settings)
        write(folder / 'code.json', {'repositories': [], 'records': [dict(pull('PR 3', 'app'), product=None)]})
        self.assertEqual(run('merge.py', folder).returncode, 0)
        code_facts = json.loads(self.results.read_text(encoding='utf-8'))['facts']['code']
        self.assertEqual(code_facts['leadTimeNotMeasured'], 1)
        # A gap with another reason, or a flag written as text, would be read as data: stop instead.
        for bad in ({'gaps': [{'product': 'reporting service', 'why': 'no access'}]}, {'gaps': ['not read']},
                    {'records': [dict(release, production='false')]}):
            write(self.results, settings)
            write(folder / 'delivery.json', dict(delivery, **bad))
            self.assertEqual(run('merge.py', folder).returncode, 1, bad)
        write(self.results, settings)
        write(folder / 'delivery.json', delivery)
        write(folder / 'code.json', {'repositories': [], 'records': [pull('PR 4', 'App')]})
        self.assertEqual(run('merge.py', folder).returncode, 1, 'a pull request product must be on the list')
        # One repository not read: its pull requests are missing, so cycle time and lead time are unknown.
        write(self.results, settings)
        write(folder / 'code.json', dict(code, gaps=[{'repository': 'billing', 'why': 'unreadable'}]))
        self.assertEqual(run('merge.py', folder).returncode, 0)
        code_facts = json.loads(self.results.read_text(encoding='utf-8'))['facts']['code']
        self.assertEqual((code_facts['medianHoursOpen'], code_facts.get('medianLeadTimeDays')), (None, None))
        # One product not read: failures for the others only are not the team's failure rate.
        write(self.results, settings)
        write(folder / 'delivery.json', dict(delivery, failuresChecked=True,
                                             records=[dict(release, failed=False)]))
        write(folder / 'code.json', {'repositories': [], 'records': []})
        self.assertEqual(run('merge.py', folder).returncode, 0)
        self.assertIsNone(json.loads(self.results.read_text(encoding='utf-8'))['weeks'][1]['deployments']['failed'])

    def test_benchmark_copy_without_a_shipped_signal_is_refused(self):
        write(self.results, run_file())
        own = self.team / 'benchmarks.json'
        benchmark = json.loads((SKILL / 'references/benchmarks.json').read_text(encoding='utf-8'))
        benchmark['signals'] = benchmark['signals'][1:]
        write(own, benchmark)
        refused = run('build_report.py', self.results, '--metrics', '--benchmarks', own)
        self.assertEqual(refused.returncode, 1, 'an older copy must not drop a card without a word')
        first = json.loads((SKILL / 'references/benchmarks.json').read_text(encoding='utf-8'))['signals'][0]['id']
        self.assertIn(first, refused.stderr)
        older = json.loads((SKILL / 'references/benchmarks.json').read_text(encoding='utf-8'))
        older['signals'].append(dict(older['signals'][0], id='independent-review', name='Review by a second person'))
        write(own, older)
        self.assertEqual(self.build(run_file(), '--benchmarks', own).returncode, 0)
        page = self.results.with_name('report.html').read_text(encoding='utf-8')
        self.assertNotIn('Review by a second person', page, 'a retired signal in an older copy shows no card')
        old_run = dict(run_file(), signals=[{'id': 'independent-review', 'band': 'bad', 'line': 'Few reviews.'}])
        self.assertEqual(self.build(old_run).returncode, 0, 'a run that rated a retired signal still builds')

    @unittest.skipUnless(ZONES, 'this host has no time zone data')
    def test_shared_files_partial_runs_and_platform_limits_are_shown(self):
        settings = run_file()
        del settings['weeks']
        write(self.results, settings)
        folder = self.results.parent
        release = {'id': 'r1', 'finishedAt': '2026-11-26T09:00:00+11:00', 'environment': 'production',
                   'production': True, 'product': 'app', 'trigger': 'manual', 'by': 'Alex Example'}
        write(folder / 'delivery.json', {'records': [release], 'gaps': [{'what': 'Old releases', 'why': 'limit'}]})
        board = {'what': 'Dates that items entered the testing column', 'why': 'absent'}
        write(folder / 'work.json', {'records': [], 'gaps': [board]})
        self.assertEqual(run('merge.py', folder).returncode, 0)
        merged = json.loads(self.results.read_text(encoding='utf-8'))
        delivery = merged['facts']['delivery']
        self.assertEqual((delivery['productionRunsByTrigger'], delivery['releaseDaysByPerson']), (None, None),
                         'runs from a source read in part are not the team\'s runs')
        self.assertEqual(self.build(merged).returncode, 0)
        page = self.results.with_name('report.html').read_text(encoding='utf-8')
        self.assertIn('Dates that items entered the testing column: the platform does not hold this', page)
        self.assertIn('<h2>Benchmarks used</h2>', page)
        self.assertIn('Set your own', page, 'a metric with no limits says so in the benchmark table')
        self.assertNotIn('Review by a second person', page, 'second-person review is a fact, not a rated card')
        stats = {'since': '2026-11-16', 'until': '2026-12-01', 'timeZone': 'Australia/Sydney', 'weeks': []}
        write(folder / 'code-app.json', stats)
        same_file_repos = [{'name': 'one/app', 'file': 'code-app.json'}, {'name': 'two/app', 'file': 'code-app.json'}]
        write(folder / 'code.json', {'repositories': same_file_repos, 'records': []})
        shared = run('merge.py', folder)
        self.assertEqual(shared.returncode, 1, 'two repositories in one file: one is lost, one counted twice')
        self.assertIn('code-app.json', shared.stderr)


@unittest.skipUnless(ZONES, 'this host has no time zone data')
class OutTests(unittest.TestCase):
    # Borrow the helpers, not the class: a class imported by name would run its tests again here.
    setUp, git, commit, stats = (getattr(base.CodeStatsTests, name) for name in ('setUp', 'git', 'commit', 'stats'))

    def test_out_writes_utf8_json_that_merge_can_read(self):
        self.commit({'a.py': 3}, 'first')
        target = self.work / 'code-owner-app.json'
        done = self.stats('--out', target)
        self.assertEqual((done.returncode, done.stdout), (0, ''), done.stderr)
        self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['since'], '2026-11-16')


if __name__ == '__main__':
    unittest.main()
