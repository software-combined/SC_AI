"""The delivery velocity report rates from the benchmark, shows the trend and identifies no one when anonymised."""
import json
from pathlib import Path
import tempfile
import unittest

from tests.test_plugin_delivery_velocity import PEOPLE, SKILL, ZONES, run, run_file, week, write


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.team = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'billing-team'
        self.results = self.team / '2026-11-30/results.json'

    def build(self, value, *extra):
        write(self.results, value)
        return run('build_report.py', self.results, self.results.with_name('report.html'), *extra)

    def test_bands_come_from_the_benchmark_and_totals_must_add_up(self):
        write(self.results, run_file())
        rated = json.loads(run('build_report.py', self.results, '--metrics').stdout)
        found = {metric['id']: (metric['value'], metric['band']) for metric in rated['metrics']}
        self.assertEqual(found['production-deployments'], (1.0, 'good'))
        self.assertEqual(found['bug-share'], (50.0, 'none'), 'no threshold means no band, never an invented one')
        self.assertEqual(found['tickets-per-person'][0], 1.5)
        self.assertEqual(found['lead-time-days'], (None, 'not-measured'))
        # A card rates the whole window, as the tables do. The last four weeks are a second, labelled number.
        starts = ('2026-10-19', '2026-10-26', '2026-11-02', '2026-11-09', '2026-11-16', '2026-11-23')
        long = run_file(weeks=[week(start, done=10 if index < 2 else 2) for index, start in enumerate(starts)])
        del long['weeks'][-1]['tickets']  # the tracker was not read for the last week of the window
        self.assertEqual(self.build(long).returncode, 0)
        rated = json.loads(run('build_report.py', self.results, '--metrics').stdout)['metrics']
        tickets = next(metric for metric in rated if metric['id'] == 'tickets-per-person')
        # The last four calendar weeks hold three weeks with data (1 each). The last four with data would give 2.
        self.assertEqual((tickets['value'], tickets['recent'], tickets['weeks']), (2.6, 1.0, 5))
        page = self.results.with_name('report.html').read_text(encoding='utf-8')
        self.assertIn('Whole window: 5 weeks with data. Last 4 weeks: 1 per week.', page)
        write(self.results, run_file())
        own = self.team / 'benchmarks.json'
        benchmark = json.loads((SKILL / 'references/benchmarks.json').read_text(encoding='utf-8'))
        next(m for m in benchmark['metrics'] if m['id'] == 'bug-share').update(good=10, bad=40)
        write(own, benchmark)
        rated = json.loads(run('build_report.py', self.results, '--metrics', '--benchmarks', own).stdout)
        self.assertEqual(next(m['band'] for m in rated['metrics'] if m['id'] == 'bug-share'), 'bad')
        broken = run_file()
        broken['weeks'][0]['tickets']['completed'] = 5
        self.assertEqual(self.build(broken).returncode, 1)
        bare = run_file(people=[{'name': 'Alex Example'}])
        self.assertEqual(self.build(bare).returncode, 1, 'a report needs context beside each person\'s numbers')
        self.assertEqual(run('build_report.py', self.results, '--metrics').returncode, 0)
        stranger = run_file()
        stranger['weeks'][0]['tickets']['byPerson'] = {'Alex  Example': 4}
        self.assertEqual(self.build(stranger).returncode, 1, 'a misspelt name must not become a new person')
        # Four changes in two weeks: over the limit for the window, within it only for a week-by-week run.
        many = [{'title': f'Change {n}', 'week': f'2026-11-{16 + 7 * (n % 2)}'} for n in range(4)]
        crowded = run_file(peopleTop=[{'person': 'Alex Example', 'changes': many}])
        self.assertEqual(self.build(crowded).returncode, 1, 'a week on each change must not lift the limit of three')
        self.assertEqual(self.build(dict(crowded, topChangesByWeek=True)).returncode, 0)
        listed = self.results.with_name('report.html').read_text(encoding='utf-8')
        listed = listed.split('<h2>Top 3 for each person in each week</h2>')[1]
        self.assertIn('(week from 16 Nov 2026)', listed, 'a week-by-week list must say which week each change is in')
        no_week = [{'person': 'Alex Example', 'changes': [{'title': 'x'}]}]
        loose = dict(crowded, topChangesByWeek=True, peopleTop=no_week)
        self.assertEqual(self.build(loose).returncode, 1, 'a change with no week cannot be shown under its week')

    @unittest.skipUnless(ZONES, 'this host has no time zone data')
    def test_product_or_repository_that_could_not_be_read_is_not_rated_as_zero(self):
        settings = run_file()
        del settings['weeks']
        write(self.results, settings)
        gap = {'product': 'reporting service', 'what': 'Deployments of the reporting service', 'why': 'unreadable'}
        release = {'id': 'r1', 'finishedAt': '2026-11-26T09:00:00+11:00', 'environment': 'production',
                   'production': True, 'product': 'app'}
        write(self.results.with_name('delivery.json'),
              {'products': ['app', 'reporting service'], 'records': [release], 'gaps': [gap]})
        unread = {'repository': 'billing-api', 'what': 'Lines of code in billing-api', 'why': 'unreadable'}
        write(self.results.with_name('code.json'), {'repositories': [], 'records': [], 'gaps': [unread]})
        self.assertEqual(run('merge.py', self.results.parent).returncode, 0)
        merged = json.loads(self.results.read_text(encoding='utf-8'))
        product = merged['facts']['delivery']['releasesByProduct']['reporting service']
        self.assertEqual(set(product.values()), {None}, 'a product that was not read has no numbers, not zeros')
        self.assertNotIn('code', merged['weeks'][0], 'lines of an unread repository are unknown, not zero')
        self.assertEqual(self.build(merged).returncode, 0)
        rated = json.loads(run('build_report.py', self.results, '--metrics').stdout)['metrics']
        releases = next(metric for metric in rated if metric['id'] == 'releases')
        self.assertEqual((releases['value'], releases['products']), (0.5, 1), 'the unread product must not rate as 0')
        page = self.results.with_name('report.html').read_text(encoding='utf-8')
        self.assertIn('Releases for each product in the window: app 1, reporting service not checked.', page)
        self.assertIn('Deployments of the reporting service: the delivery data could not be read.', page)
        self.assertIn('Lines of code in billing-api: the code data could not be read.', page)
        self.assertIn('Repository not checked, so its lines are not in the count: billing-api.', page)

    def test_report_escapes_text_and_shows_earlier_runs_gaps_and_totals(self):
        earlier = run_file(generatedAt='2026-10-05T09:00:00+11:00')
        earlier['weeks'] = [week('2026-09-21'), week('2026-11-16', production=5, done=1)]
        write(self.team / '2026-10-05/results.json', earlier)
        write(self.team / 'other/results.json', dict(earlier, team='Another team'))
        write(self.team / 'stopped/results.json', dict(earlier, weeks=[]))
        def product(count):
            return {'releases': count, 'deploymentsToProduction': count, 'releasesPerWeek': count / 2,
                    'deploymentsToProductionPerWeek': count / 2}
        facts = {'code': {'withoutOtherApproval': 1, 'withoutOtherApprovalSharePercent': 50.0, 'medianHoursOpen': 25.0,
                          'medianHoursOpenWithoutOtherApproval': 2.0, 'mergedNotYetInProduction': 3},
                 'delivery': {'weeksCovered': 2, 'releasesByProduct': {'app': product(4), 'mail': product(0)}}}
        action = {'title': 'Add tests', 'cardIds': ['automated-tests'], 'firstStep': 'Add one test step.'}
        weeks = [week('2026-11-16', production=1, bugs=3, done=4, prCycleHours=10),
                 week('2026-11-23', production=1, done=2, prCycleHours=50)]
        full = run_file(signals=[{'id': 'reopen-rate', 'band': 'bad', 'line': 'Often <i>reopened</i>.'}],
                        facts=facts, actions=[action], weeks=weeks,
                        topChanges=[{'title': 'Pay by card', 'people': ['Alex Example'],
                                     'url': 'javascript:alert(1)', 'reason': 'New way to pay.'}])
        done = self.build(full)
        self.assertEqual(done.returncode, 0, done.stderr)
        page = self.results.with_name('report.html').read_text(encoding='utf-8')
        self.assertIn('A &lt;b&gt;plain&lt;/b&gt; line.', page)
        self.assertIn('Often &lt;i&gt;reopened&lt;/i&gt;.', page)
        self.assertNotIn('javascript:', page)
        order = [page.index(f'<h2>{name}</h2>') for name in (
            'Speed', 'Delivery', 'Quality', 'Ways of working', 'Week by week', 'People', 'Top 10 changes')]
        self.assertEqual(order, sorted(order), 'the sections follow the agreed reading order')
        self.assertLess(page.index('Top actions'), order[0])
        self.assertIn('<strong>Add tests</strong> <span class="muted">(Automated tests in the pipeline)</span>', page)
        # The overall band is the agent's judgement with its reason, never a count of the cards.
        self.assertIn('<span class="tile-number">Bad</span><span class="tile-label">Overall</span>', page)
        self.assertIn('<strong>Overall: Bad.</strong> One person starts all the releases.', page)
        self.assertNotIn('most common', page)
        # Releases are rated for the middle product, and each product's count is in the evidence.
        # Two products at 2 a week and 0 a week: an average of the two (1, Good) is a rate that no product reached.
        self.assertIn('<span class="value">0 per week</span><span class="tag tag-red">Bad</span>', page)
        self.assertIn('Middle product, whole window: 2 weeks.', page)
        self.assertIn('Releases for each product in the window: app 4, mail 0.', page)
        # The card shows the median of all pull requests (25), as its evidence does, not of the weekly medians (30).
        self.assertIn('<span class="value">25 hours</span>', page)
        self.assertIn('Whole window: 2 weeks with data.', page, 'each value says which weeks it covers')
        # A card with no benchmark says so one time, in its tag, and gives one line on how to set it.
        shown = page.split('<h3>Bug share of tickets done</h3>')[1].split('<details')[0]
        self.assertEqual(shown.count('enchmark'), 2, shown)
        self.assertIn('To rate this number, put your limits in the benchmark file.', shown)
        # A card that was not checked shows no "Good:" limit, which would read as if it had been rated.
        unrated = page.split('<h3>Use of estimates</h3>')[1].split('</article>')[0]
        self.assertIn('>Not checked<', unrated)
        self.assertNotIn('Good:', unrated)
        self.assertNotIn('Good: 7 days or less', page, 'lead time has no data in this run')
        self.assertIn('Benchmark: delivery-velocity, from the file references/benchmarks.json', page)
        self.assertIn('Names shown', page)
        self.assertNotIn('<details open', page, 'evidence stays closed until the reader asks for it')
        self.assertIn('Deployments by environment: dev 4, production 2.', page)
        self.assertIn('no approval from a second person: 1 (50%)', page)
        self.assertIn('not in production by the end of the window: 3.', page)
        self.assertIn('<td>6</td><td>3</td><td>60</td><td>20</td><td>40</td>', page, 'a person has window totals')
        self.assertIn('<tr class="total"><th scope="row" class="who">Team</th>', page)
        self.assertIn('No data for 7 weeks', page)
        self.assertIn('21 Sep 2026 <span class="muted">(earlier run)</span>', page)
        self.assertEqual(page.count('(earlier run)</span>'), 1, 'the newest run owns a week that both runs hold')
        self.assertIn('Earlier run (5 Oct 2026): 2.50 per week, Good.', page)
        self.assertNotIn('Another team', page)
        self.assertEqual(self.build(dict(full, actions=[action] * 4)).returncode, 1, 'at most three actions')
        unknown = dict(action, cardIds=['made-up'])
        self.assertEqual(self.build(dict(full, actions=[unknown])).returncode, 1, 'an action names real cards')
        for verdict in (None, {'band': 'great', 'line': 'x'}, {'band': 'good'}):
            self.assertEqual(self.build(dict(full, overall=verdict)).returncode, 1, 'the overall band needs a reason')
        missing = run_file()
        del missing['weeks'][0]['code']
        self.assertEqual(self.build(missing).returncode, 0)
        page = self.results.with_name('report.html').read_text(encoding='utf-8')
        self.assertIn('not checked', page)
        self.assertIn('It is not rated for each product.', page, 'a sum over unlisted products must say so')
        bad = run_file(signals=[{'id': 'made-up', 'band': 'bad', 'line': 'x'}])
        self.assertEqual(self.build(bad).returncode, 1)

    def test_anonymised_report_identifies_no_one(self):
        top = [{'person': 'Alex Example', 'changes': [{'title': 'Pay by card'}]}]
        clean = run_file(names='anonymised', identities=[{'person': 'Alex Example', 'aliases': ['alex']}],
                         peopleTop=top, summary='The same team did it.')
        refused = self.build(clean)
        self.assertEqual(refused.returncode, 1, 'with no summary.md, the summary was never checked for names')
        self.assertIn('summary.md', refused.stderr)
        self.assertEqual(run('build_report.py', self.results, '--metrics').returncode, 0)
        self.results.with_name('summary.md').write_text('The team ships each week.\n', encoding='utf-8')
        done = self.build(clean)
        self.assertEqual(done.returncode, 0, 'the word "same" is not the name Sam: ' + done.stderr)
        page = self.results.with_name('report.html').read_text(encoding='utf-8')
        self.assertIn('Developer A', page)
        self.assertIn('Names hidden', page)
        self.assertNotIn('Alex', page)
        named = json.loads(self.results.read_text(encoding='utf-8'))
        self.assertEqual(named['people'][0]['name'], 'Alex Example', 'results.json keeps the real names')
        # Values nobody can reword may hold a name by accident: a time zone, and a commit ID in a fact or a link.
        others = [{'name': 'Sydney Example', 'context': 'New.'}, {'name': 'Abe Smith', 'context': 'New.'}]
        commit = {'commit': '3abe9f1c2d', 'weekStart': '2026-11-16', 'added': 9000, 'removed': 0, 'person': '(others)'}
        done = self.build(run_file(names='anonymised', people=PEOPLE + others,
                                   facts={'code': {'largeCommits': [commit]}},
                                   topChanges=[{'title': 'Pay', 'url': 'https://corp.invalid/commit/3abe9f1c2d'}]))
        self.assertEqual(done.returncode, 0, done.stderr)
        login = [dict(PEOPLE[0], aliases=['alexexample']), PEOPLE[1]]
        short = PEOPLE + [{'name': 'Jo Li', 'context': 'New.'}]
        # Names the report prints as labels come from the platform too: an environment, a product, a trigger.
        sandbox = run_file()['weeks']
        sandbox[0]['deployments']['byEnvironment'] = {'alex-sandbox': 2, 'production': 1}
        by_product = {'delivery': {'releasesByProduct': {'sam tools': {'releases': 0, 'deploymentsToProduction': 0}}}}
        for leak, word in (({'summary': 'Alex shipped most of it.'}, 'alex'),
                           ({'weeks': sandbox}, 'alex'),
                           ({'facts': by_product}, 'sam'),
                           ({'facts': {'delivery': {'productionRunsByTrigger': {'alex': 2}}}}, 'alex'),
                           ({'summary': 'Álex led the release.'}, 'alex'),
                           ({'people': short, 'summary': 'Jo Li did all the work.'}, 'jo li'),
                           ({'people': short, 'summary': 'Most of it was done by Li.'}, 'li'),
                           ({'people': login, 'scope': 'Board filter assignee=alexexample'}, 'alexexample'),
                           ({'scope': 'Board filter assignee=sam.x'}, 'sam'),
                           ({'actions': [{'title': 'Add tests', 'firstStep': 'Ask Alex to add a test step.'}]}, 'alex'),
                           ({'topChanges': [{'title': 'Pay', 'url': 'https://corp.invalid/?assignee=alex.x'}]}, 'alex'),
                           ({'notChecked': ['Ask dev@corp.invalid about the pipeline.']}, 'an email address')):
            with self.subTest(leak=leak):
                refused = self.build(run_file(names='anonymised', **leak))
                self.assertEqual(refused.returncode, 1)
                self.assertIn(word, refused.stderr)
        self.results.with_name('summary.md').write_text('Sam did most of the work.\n', encoding='utf-8')
        refused = self.build(run_file(names='anonymised'))
        self.assertEqual(refused.returncode, 1)
        self.assertIn('summary.md', refused.stderr)

    def test_benchmark_states_its_sources_and_notes_never_write_through_an_api_command(self):
        benchmark = json.loads((SKILL / 'references/benchmarks.json').read_text(encoding='utf-8'))
        sources = {source['id']: source for source in benchmark['sources']}
        for metric in benchmark['metrics']:
            with self.subTest(metric=metric['id']):
                if metric['basis'] == 'owner-to-set':
                    self.assertEqual((metric['good'], metric['bad']), (None, None))
                else:
                    self.assertTrue(sources[metric['basis']]['url'].startswith('https://'))
                    self.assertRegex(sources[metric['basis']]['checked'], r'^\d{4}-\d{2}-\d{2}$')
        groups = [group['name'] for group in benchmark['groups']]
        self.assertEqual(groups, ['Speed', 'Delivery', 'Quality', 'Ways of working'])
        for rule in [*benchmark['metrics'], *benchmark['signals']]:
            self.assertIn(rule['group'], groups, rule['id'])
        write(self.team / 'old-benchmarks.json', dict(benchmark, groups=[{'name': 'Speed', 'summary': 's'}]))
        write(self.results, run_file())
        old = run('build_report.py', self.results, '--metrics', '--benchmarks', self.team / 'old-benchmarks.json')
        self.assertEqual(old.returncode, 1, 'a card with no section would vanish from the report')
        skill = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
        for note in sorted((SKILL / 'references/platforms').glob('*.md')):
            self.assertIn(f'(references/platforms/{note.name})', skill)
            text = note.read_text(encoding='utf-8')
            if note.name != 'azure-devops.md':  # its one query holds double quotes inside a single-quoted argument
                # A platform value in double quotes lets the shell run what the value holds.
                self.assertNotRegex(text, r'`(gh|glab|az|jira|aws|git) [^`]*"[^"`]*<[^"`]*"', note.name)
            for tool in ('gh api', 'glab api'):
                self.assertEqual(text.count(f'`{tool} '), text.count(f'`{tool} --method GET '), note.name)


if __name__ == '__main__':
    unittest.main()
