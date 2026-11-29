"""Delivery velocity scripts count each record once, keep unknown apart from zero and rate from the benchmark."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zoneinfo

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT.parent / 'plugins/development/scg-delivery-velocity'
SKILL = PLUGIN / 'skills/delivery-velocity'
SCRIPTS = PLUGIN / 'scripts'
PEOPLE = [{'name': 'Alex Example', 'context': 'Runs releases.'}, {'name': 'Sam Example', 'context': 'Part-time.'}]
ZONE = 'Australia/Sydney'
try:
    zoneinfo.ZoneInfo(ZONE)
    ZONES = True
except zoneinfo.ZoneInfoNotFoundError:
    ZONES = False


def run(script, *args):
    return subprocess.run([sys.executable, '-I', str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True, cwd=tempfile.gettempdir())


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')


def week(start, production=0, bugs=0, done=0, **more):
    return {'weekStart': start, 'releases': production,
            'deployments': {'total': production + 2, 'production': production, 'failed': 0,
                            'byEnvironment': {'dev': 2, 'production': production}},
            'tickets': {'completed': done, 'byType': {'bug': bugs, 'feature': done - bugs},
                        'byPerson': {'Alex Example': done}},
            'code': {'added': 30, 'removed': 10, 'byPerson': {'Alex Example': {'added': 30, 'removed': 10}}}, **more}


def run_file(**more):
    return {'team': 'Billing team', 'timeZone': ZONE, 'generatedAt': '2026-11-30T09:00:00+11:00',
            'window': {'from': '2026-11-16', 'to': '2026-11-29'}, 'people': PEOPLE, 'summary': 'A <b>plain</b> line.',
            'overall': {'band': 'bad', 'line': 'One person starts all the releases.'},
            'weeks': [week('2026-11-16', production=1, bugs=3, done=4), week('2026-11-23', production=1, done=2)],
            **more}


@unittest.skipUnless(ZONES, 'this host has no time zone data')
class CodeStatsTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo = self.work / 'repo'
        self.repo.mkdir()
        self.git('init', '-q', '-b', 'main')

    def git(self, *args, when='2026-11-17T12:00:00+00:00', who='Alex Example', email='test@example.invalid'):
        env = dict(os.environ, GIT_AUTHOR_NAME=who, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=who,
                   GIT_COMMITTER_EMAIL=email, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
        done = subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'protocol.file.allow=always',
                               '-C', str(self.repo), *args], check=True, capture_output=True, text=True, env=env)
        return done.stdout.strip()

    def commit(self, files, message, **who):
        for name, lines in files.items():
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_text('x\n' * lines)
        self.git('add', '-A')
        self.git('commit', '-qm', message, **who)
        return self.git('rev-parse', 'HEAD')

    def stats(self, *extra, repo=None, zone=ZONE, since='2026-11-16'):
        return run('code_stats.py', repo or self.repo, '--since', since, '--until', '2026-11-30', '--tz', zone,
                   '--branch', 'main', *extra)

    def test_counts_each_commit_once_on_the_named_branch_and_leaves_out_noise(self):
        self.commit({'src/a.py': 3, 'package-lock.json': 100, 'vendor/lib.js': 50}, 'first')
        self.git('mv', 'src/a.py', 'src/b.py')
        self.git('commit', '-qm', 'rename only')
        self.git('checkout', '-q', '-b', 'feature')
        self.commit({'src/unmerged.py': 40}, 'never merged')
        self.git('checkout', '-q', 'main')
        self.git('checkout', '-q', '-b', 'side')
        self.commit({'src/side.py': 2}, 'side work', who='alex  example', email='employee@example.invalid')
        self.git('checkout', '-q', 'main')
        self.git('merge', '-q', '--no-ff', 'side', '-m', 'merge side')
        self.commit({'deps.py': 1}, 'bump', who='dependabot[bot]')
        self.commit({'ver.py': 1}, 'set version', who='Project Collection Build Service (example)')
        # A hotfix made on dev and cherry-picked to main is one change under two commit IDs, as a rebase merge is.
        self.git('checkout', '-q', '-b', 'dev')
        self.commit({'hot.py': 6}, 'hotfix')
        self.git('checkout', '-q', 'main')
        self.git('cherry-pick', 'dev', when='2026-11-18T12:00:00+00:00')
        copy = self.commit({'copy.py': 9}, 'release squash that repeats counted work')
        # A commit with an early date sits in front of the others: git's own --since would stop here.
        self.commit({'clock.py': 1}, 'made on a machine with a wrong clock', when='2026-01-05T12:00:00+00:00')
        done = self.stats('--branch', 'dev', '--skip-commit', copy)
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads(done.stdout)
        first, left_out = result['weeks'][0], result['leftOut']
        self.assertEqual((first['added'], first['removed'], first['commits']), (11, 0, 4))
        self.assertEqual(left_out['filesByRule'], {'lockfile': 1, 'vendored': 1})
        self.assertEqual((left_out['botCommits'], left_out['skippedCommits'], left_out['copiedCommits']), (2, 1, 1))
        self.assertEqual(len(result['authors']), 1, 'one person under two spellings and two addresses is one author')
        self.assertEqual(first['byAuthor'][result['authors'][0]['id']]['added'], 11)
        unknown = self.stats('--skip-commit', '0' * 40)
        self.assertEqual(unknown.returncode, 2, 'a mistyped ID would silently leave the copy in')
        self.assertIn('0' * 40, unknown.stderr)

    def test_week_zone_credit_and_identity_rules(self):
        # Sunday 22 November 23:30 UTC is Monday 23 November 10:30 in Sydney.
        squash = self.commit({'src/a.py': 7}, 'squash of a pull request', when='2026-11-22T23:30:00+00:00')
        for address in ('one@example.invalid', 'two@example.invalid'):
            self.commit({address: 1}, 'placeholder author name', who='root', email=address)
        credit = self.work / 'credit.json'
        write(credit, {squash: 'Sam Example'})
        result = json.loads(self.stats('--credit', credit, '--large', '5').stdout)
        self.assertEqual([w['added'] for w in result['weeks']], [2, 7])
        names = [author['names'] for author in result['authors']]
        self.assertEqual(names, [['Sam Example'], ['root'], ['root']], 'a placeholder name must not join two people')
        self.assertEqual(result['largeCommits'][0]['added'], 7)
        self.assertEqual(self.stats(zone='UTC').returncode, 0, 'UTC has no daylight saving and is a valid zone')
        write(credit, {squash[:1]: 'Sam Example'})
        self.assertEqual(self.stats('--credit', credit).returncode, 2, 'a short ID can credit the wrong commit')
        write(credit, {'1' * 40: 'Sam Example'})
        self.assertEqual(self.stats('--credit', credit).returncode, 2, 'a credit for no commit must not pass')
        self.assertEqual(self.stats(since='2026-11-17').returncode, 2, 'a window must start on a Monday')
        self.assertEqual(self.stats(zone='+11:00').returncode, 2, 'a fixed offset is wrong across daylight saving')
        for name in ('feature/$(x)', 'a;b', 'a..b', 'two words'):
            refused = self.stats('--branch', name)
            self.assertEqual(refused.returncode, 2, f'{name!r} could run a command in an unquoted shell line')
            self.assertIn('refused', refused.stderr)

    def test_shallow_clone_that_cuts_history_in_the_window_is_refused(self):
        self.commit({'big.py': 500}, 'old work')
        self.commit({'big.py': 501}, 'one more line')
        shallow = self.work / 'shallow.git'
        self.git('clone', '-q', '--bare', '--depth', '1', self.repo.as_uri(), str(shallow))
        done = self.stats(repo=shallow)
        self.assertEqual(done.returncode, 2, 'the cut commit would count as 501 new lines, not 1')
        self.assertIn('shallow', done.stderr)


@unittest.skipUnless(ZONES, 'this host has no time zone data')
class MergeTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'billing-team/2026-11-30'
        settings = run_file(summary='Kept.')
        del settings['weeks']
        write(self.out / 'results.json', settings)

    def merged(self):
        done = run('merge.py', self.out)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads((self.out / 'results.json').read_text(encoding='utf-8'))

    def test_dates_decide_the_week_and_each_record_counts_once(self):
        def ship(ident, at, by='Alex Example', **more):
            return {'id': ident, 'finishedAt': at, 'environment': 'production', 'production': True,
                    'product': 'app', 'trigger': 'manual', 'by': by, **more}
        first_run = ship('r1', '2026-11-26T09:00:00+11:00')
        write(self.out / 'delivery.json', {'failuresChecked': False, 'records': [
            first_run, first_run, ship('r2', '2026-11-26T17:00:00+11:00', by='Sam Example'),
            ship('r3', '2026-11-27T09:00:00+11:00', release=False), ship('r4', '2026-12-01T09:00:00+11:00'),
            {'id': 'd1', 'finishedAt': '2026-11-17T09:00:00+11:00', 'environment': 'dev', 'production': False}],
            'signals': {'prValidation': {'runs': 40, 'failed': 10}}, 'products': ['app', 'mail', 'web']})
        reopened = {'id': 'T-2', 'doneAt': '2026-11-24T15:00:00+11:00', 'type': 'bug', 'person': 'Alex Example',
                    'reopened': True, 'hasEstimate': False, 'daysWaitingForTesting': 4, 'kind': 'trivial'}
        tickets = [
            {'id': 'T-1', 'doneAt': '2026-11-13T15:00:00+11:00', 'type': 'bug', 'person': 'Alex Example'},
            reopened, reopened,
            {'id': 'T-3', 'doneAt': '2026-11-25T15:00:00+11:00', 'type': 'Story', 'person': 'Someone Else',
             'kind': 'meaningful', 'reopened': False, 'hasEstimate': False},
            {'id': 'T-4', 'doneAt': '2026-11-25T16:00:00+11:00', 'type': 'feature', 'hasEstimate': True,
             'reopened': False},
            {'id': 'T-5', 'doneAt': '2026-11-30T10:00:00+11:00', 'type': 'task', 'person': 'Sam Example'}]
        write(self.out / 'work.json', {'records': tickets})
        results = self.merged()
        first, second = results['weeks']
        self.assertEqual((second['deployments']['production'], second['releases']), (3, 1))
        self.assertIsNone(second['deployments']['failed'], 'failures that were not checked are unknown, not zero')
        self.assertEqual(first['deployments']['byEnvironment'], {'dev': 1})
        self.assertEqual(first['tickets']['completed'], 0, 'a ticket developed before the window is not counted')
        self.assertEqual(second['tickets'], {'completed': 3, 'byType': {'bug': 1, 'other': 1, 'feature': 1},
                                             'byPerson': {'Alex Example': 1, '(others)': 1, '(unassigned)': 1}})
        self.assertEqual((results['afterWindow']['tickets']['completed'], results['afterWindow']['releases']), (1, 1))
        work = results['facts']['work']
        self.assertEqual((work['completed'], work['reopenedSharePercent'], work['estimateSharePercent']),
                         (3, 33.3, 33.3))
        self.assertEqual(work['kindSharePercent'], {'meaningful': 50.0, 'upkeep': 0.0, 'trivial': 50.0})
        self.assertEqual(work['byKind']['notJudged'], 1)
        delivery = results['facts']['delivery']
        self.assertEqual(delivery['releaseDaysByPerson'], {'Alex Example': 1}, 'one release day has one runner')
        self.assertEqual(delivery['prChecks']['failedSharePercent'], 25.0)
        self.assertEqual((results['facts']['missingLanes'], results['summary']), (['code'], 'Kept.'))
        self.assertNotIn('code', second)
        metrics = json.loads(run('build_report.py', self.out / 'results.json', '--metrics').stdout)['metrics']
        found = {metric['id']: (metric['value'], metric['band']) for metric in metrics}
        self.assertEqual(found['lines-changed-per-person'][1], 'not-measured')
        self.assertEqual(found['change-failure-rate'][1], 'not-measured')
        self.assertEqual(found['tickets-per-person'][0], 0.25, 'work by outsiders is not the team\'s rate')
        # One of three products released. The sum (0.5 a week) would rate Average and hide the two that did not.
        products = delivery['releasesByProduct']
        self.assertEqual(products['app'], {'releases': 1, 'deploymentsToProduction': 3, 'releasesPerWeek': 0.5,
                                           'deploymentsToProductionPerWeek': 1.5})
        self.assertEqual((products['mail']['releases'], products['web']['releasesPerWeek']), (0, 0.0))
        self.assertEqual((found['releases'], found['production-deployments']), ((0.0, 'bad'), (0.0, 'bad')))
        write(self.out / 'work.json', {'records': [*tickets, dict(reopened, type='task')]})
        self.assertEqual(run('merge.py', self.out).returncode, 1, 'two versions of one ticket cannot both be right')
        write(self.out / 'work.json', {'records': tickets})
        write(self.out / 'delivery.json', {'products': ['app'], 'records': [ship('r1', first_run['finishedAt'],
                                                                                 product='App')]})
        misspelt = run('merge.py', self.out)
        self.assertEqual(misspelt.returncode, 1, 'a product spelt another way must not become one more product')
        self.assertIn('App', misspelt.stderr)
        # A source that could not be read and names no product hides every product: unknown, never zero.
        write(self.out / 'delivery.json', {'products': ['app', 'mail'], 'records': [first_run],
                                           'gaps': [{'what': 'classic releases', 'why': 'unreadable'}]})
        results = self.merged()
        self.assertEqual(set(results['facts']['delivery']['releasesByProduct']['mail'].values()), {None})
        self.assertIsNone(results['weeks'][1]['releases'], 'nothing readable: the week is unknown, not zero')
        metrics = json.loads(run('build_report.py', self.out / 'results.json', '--metrics').stdout)['metrics']
        found = {metric['id']: (metric['value'], metric['band']) for metric in metrics}
        self.assertEqual(found['releases'], (None, 'not-measured'))
        write(self.out / 'delivery.json', {'records': [first_run], 'gaps': [{'why': 'unreadable'}]})
        self.assertIsNone(self.merged()['weeks'][1]['releases'], 'no product list and a source not read: unknown')
        write(self.out / 'delivery.json', {'failuresChecked': True, 'records': [first_run]})  # 'failed' missing: stop
        self.assertEqual(run('merge.py', self.out).returncode, 1)
        write(self.out / 'delivery.json', {'records': [first_run]})
        write(self.out / 'work.json', {'records': [{k: v for k, v in reopened.items() if k != 'reopened'}]})
        self.assertIsNone(self.merged()['facts']['work']['reopenedSharePercent'], 'no value: unknown, not 0%')

    def test_code_lines_follow_the_author_map_and_uncovered_weeks_stay_unknown(self):
        def lines(added, removed):
            return {'added': added, 'removed': removed}
        stats = {'since': '2026-11-16', 'until': '2026-12-01', 'timeZone': ZONE, 'weeks': [
            {'weekStart': '2026-11-16', 'byAuthor': {'a1': lines(2, 1)}},
            {'weekStart': '2026-11-23', 'byAuthor': {'a1': lines(10, 4), 'a2': lines(5, 0), 'a9': lines(3, 1)}},
            {'weekStart': '2026-11-30', 'byAuthor': {'a1': lines(8, 0)}}],
            'largeCommits': [{'commit': 'abc', 'author': 'a2', 'weekStart': '2026-11-23', **lines(9000, 0)},
                             {'commit': 'def', 'author': 'a1', 'weekStart': '2026-11-30', **lines(7000, 0)}]}
        write(self.out / 'code-app.json', stats)
        def pull(ident, opened, merged, approved):
            return {'id': ident, 'openedAt': opened, 'mergedAt': merged, 'approvedByOther': approved}
        # 'Early' pull requests merged on 17 November, before the delivery data starts: their release is unknown.
        code = {'repositories': [{'name': 'app', 'file': 'code-app.json',
                                  'authors': {'a1': 'Alex Example', 'a2': 'Alex Example'}}],
                'repositoriesLeftOut': [{'name': 'handbook', 'why': 'Documents only.'}],
                'records': [pull('Early 1', '2026-10-28T09:00:00+11:00', '2026-11-17T09:00:00+11:00', True),
                            pull('Early 2', '2026-11-07T09:00:00+11:00', '2026-11-17T10:00:00+11:00', True),
                            pull('PR 1', '2026-11-23T09:00:00+11:00', '2026-11-23T11:00:00+11:00', False),
                            pull('PR 2', '2026-11-23T09:00:00+11:00', '2026-11-25T09:00:00+11:00', True)]}
        write(self.out / 'code.json', code)
        # The source starts on Wednesday 18 November, so its first whole week starts on Monday 23 November.
        delivery = {'coveredFrom': '2026-11-18', 'records': [
            {'id': 'r0', 'finishedAt': '2026-11-19T09:00:00+11:00', 'environment': 'prod', 'production': True},
            {'id': 'r1', 'finishedAt': '2026-11-27T09:00:00+11:00', 'environment': 'prod', 'production': True}]}
        write(self.out / 'delivery.json', delivery)
        results = self.merged()
        self.assertEqual(results['facts']['notCoveredBefore'], {'delivery': '2026-11-23'})
        self.assertEqual(results['facts']['delivery']['productionRunsByTrigger'], {'unknown': 1},
                         'a record from a week shown as not checked must not feed the facts')
        first, second = results['weeks']
        self.assertEqual(second['code'], {'added': 18, 'removed': 5, 'byPerson': {
            'Alex Example': {'added': 15, 'removed': 4}, '(others)': {'added': 3, 'removed': 1}}})
        self.assertEqual((second['prCycleHours'], second['leadTimeDays']), (25.0, 4.0))
        self.assertEqual((first['deployments'], first['releases']), (None, None),
                         'history that starts later is not zero')
        self.assertEqual(second['deployments']['total'], 1)
        self.assertEqual(results['afterWindow']['code']['added'], 8)
        facts = results['facts']['code']
        self.assertEqual((facts['withoutOtherApprovalSharePercent'], facts['medianHoursOpenWithoutOtherApproval']),
                         (25.0, 2.0))
        self.assertEqual((facts['largeCommits'][0]['person'], facts['mergedNotYetInProduction']), ('Alex Example', 0))
        self.assertEqual(facts['medianLeadTimeDays'], 4.0, 'the early pull requests would make this 12 days')
        self.assertEqual([commit['commit'] for commit in facts['largeCommits']], ['abc'],
                         'a large commit after the window is not in the counts, so it is not listed')
        # Two products and no product on the pull requests: the next release of any product is not their release.
        two = [dict(record, product=name) for record, name in zip(delivery['records'], ('app', 'mail'))]
        write(self.out / 'delivery.json', dict(delivery, coveredFrom=None, records=two))
        results = self.merged()
        lead = (results['weeks'][1]['leadTimeDays'], results['facts']['code']['leadTimeNotMeasured'])
        self.assertEqual(lead, (None, 4))
        write(self.out / 'delivery.json', dict(delivery, coveredFrom='last month'))
        self.assertEqual(run('merge.py', self.out).returncode, 1, 'text that is no date is not full coverage')
        write(self.out / 'delivery.json', delivery)
        write(self.out / 'code.json', dict(code, records=[pull('PR 3', '2026-11-25T09:00:00+11:00',
                                                               '2026-11-24T09:00:00+11:00', True)]))
        self.assertEqual(run('merge.py', self.out).returncode, 1, 'a pull request cannot merge before it opens')
        write(self.out / 'code.json', dict(code, gaps=[{'repository': 'billing', 'why': 'unreadable'}]))
        self.assertIsNone(self.merged()['weeks'][1].get('code'), 'one repository not read: lines unknown, not partial')
        write(self.out / 'code.json', code)
        write(self.out / 'code-app.json', dict(stats, since='2026-11-09'))
        self.assertEqual(run('merge.py', self.out).returncode, 1, 'lines measured for another window must not be used')


if __name__ == '__main__':
    unittest.main()
