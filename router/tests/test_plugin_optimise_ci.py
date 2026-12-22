"""The CI audit counts cost, waste and wait correctly on a small history worked out by hand."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import urllib.request

from tests.loading import load

ci_audit = load('../plugins/development/scg-optimise-ci/scripts/ci_audit.py')
ci_collect = load('../plugins/development/scg-optimise-ci/scripts/ci_collect.py')


def clock(hour, second):
    return f'2026-01-05T{hour:02}:{second // 60:02}:{second % 60:02}Z'


def step(name, hour, start, end, conclusion='success'):
    return {'name': name, 'started': clock(hour, start), 'completed': clock(hour, end), 'conclusion': conclusion}


def run(number, hour, tree, conclusion='success', lint='success', closed=None):
    """A 6-minute test job on 4 CPUs (1 minute of set-up) beside a 1-minute lint job on 2 CPUs."""
    ends = {'run': number, 'attempt': 1}
    jobs = [
        {**step('test', hour, 10, 370), **ends, 'cpu': 4,
         'steps': [step('set up', hour, 10, 70), step('run tests', hour, 70, 370)]},
        {**step('lint', hour, 10, 70, lint), **ends, 'cpu': 2, 'steps': [step('rules', hour, 10, 70, lint)]},
    ]
    return {'id': number, 'change': 7, 'change_closed': closed, 'commit': str(number), 'tree': tree,
            'event': 'pull_request', 'actor': 'sam', 'created': clock(hour, 0), 'conclusion': conclusion}, jobs


def history(*pairs):
    return {'runs': [pair[0] for pair in pairs], 'jobs': [job for pair in pairs for job in pair[1]]}


class CiAuditTests(unittest.TestCase):
    def setUp(self):
        self.data = history(
            run(1, 1, 'a'),
            run(2, 2, 'a'),  # same source as run 1, which passed
            run(3, 3, 'b', 'failure', lint='failure'),
            run(4, 4, 'c', closed=clock(3, 3599)))  # starts after its change closed
        self.audit = ci_audit.Audit(self.data, price=0.01)

    def test_cost_and_waste_match_the_hand_calculation(self):
        self.assertAlmostEqual(self.audit.total, 4 * (6 * 4 + 1 * 2) * 0.01)
        self.assertAlmostEqual(self.audit.spend(self.audit.late), 0.26)
        self.assertAlmostEqual(self.audit.repeats(), 0.26)
        reasons, after, rescued = self.audit.failures()
        self.assertEqual((dict(reasons), rescued), ({'lint: rules': 1}, 0))
        self.assertAlmostEqual(after, (6 - 1) * 4 * 0.01)

    def test_a_job_with_its_own_price_or_unknown_size_is_counted_openly(self):
        only, jobs = run(5, 5, 'd')
        jobs[0]['minute_price'], jobs[1]['cpu'] = 0.10, None
        audit = ci_audit.Audit(history((only, jobs)), price=0.01, default_cpu=8)
        self.assertAlmostEqual(audit.total, 6 * 0.10 + 1 * 8 * 0.01)
        self.assertIn('Machine size was unknown for 50% of jobs, which count as 8 CPUs.', ci_audit.report(audit))

    def test_slicing_cuts_only_the_longest_step_and_repeats_the_set_up(self):
        saved, cost = self.audit.sliced(self.audit.passes[0][0])
        self.assertAlmostEqual(saved, (360 - (60 + 100)) / 60)
        self.assertAlmostEqual(cost, (3 * 3 * 4 + 1 * 2) * 0.01)

    def test_a_partial_repeat_counts_once_and_makes_the_wait_longer(self):
        flaky, jobs = run(5, 5, 'd')
        jobs[1]['conclusion'] = 'failure'
        copied = {**jobs[0], 'attempt': 2}
        again = {**jobs[1], 'attempt': 2, 'conclusion': 'success',
                 'started': clock(5, 900), 'completed': clock(5, 960)}
        audit = ci_audit.Audit(history((flaky, [*jobs, copied, again])), price=0.01)
        self.assertAlmostEqual(audit.total, 0.26 + 0.02)
        self.assertEqual([wait for _, wait in audit.passes], [16])
        cost, lost = audit.repeated()
        self.assertAlmostEqual(cost, 0.02)
        self.assertAlmostEqual(lost[0], (960 - 370) / 60)

    def test_the_wait_runs_from_the_first_push_to_the_first_pass_of_the_commit(self):
        first, jobs = run(5, 5, 'd', 'failure', lint='failure')
        slow, more = run(6, 6, 'd')
        more[0]['completed'] = clock(6, 3599)
        again, last = run(7, 6, 'd')
        again['commit'] = slow['commit'] = first['commit']
        audit = ci_audit.Audit(history((first, jobs), (slow, more), (again, last)), price=0.01)
        self.assertAlmostEqual(audit.passes[0][1], 60 + 370 / 60)
        only = ci_audit.Audit(history((first, jobs)), price=0.01)
        self.assertIn('with repeats: unknown. Slowest 5%: unknown or more', ci_audit.report(only))
        self.assertEqual(ci_audit.quantile([1, 9], .5), 5)

    def test_two_jobs_with_one_name_both_count_and_a_job_that_may_fail_fails_nothing(self):
        """Azure can end a build well although a job failed, and so can a job that is allowed to fail."""
        twin, jobs = run(5, 5, 'd', lint='failure')
        for job in jobs:
            job['minute_price'] = 0 if job['name'] == 'test' else 1
        audit = ci_audit.Audit(history((twin, [*jobs, dict(jobs[1])])), price=0.01)
        self.assertAlmostEqual(audit.total, 2)
        reasons, after, rescued = audit.failures()
        self.assertEqual((dict(reasons), after, rescued), ({}, 0, 0))
        later, more = run(6, 6, 'd', lint='failure')
        audit = ci_audit.Audit(history((twin, jobs), (later, more)), price=0.01)
        self.assertAlmostEqual(audit.repeats(), 0.24, msg='only the job that passed can be reused')

    def test_a_run_whose_first_attempt_has_no_times_still_shows_what_sets_the_wait(self):
        lost, jobs = run(5, 5, 'd')
        for job in jobs:
            job['attempt'] = 2
        self.assertIn('| test | 1 | 6.0 |', ci_audit.report(ci_audit.Audit(history((lost, jobs)), price=0.01)))

    def test_demand_ignores_idle_time_when_it_sizes_a_machine(self):
        use = self.audit.demand()
        self.assertEqual((use['busy'], use['peak']), (6, 6))
        self.assertGreater(use['idle'], 0.8)

    def test_a_cancelled_run_is_not_a_failure_and_unstarted_jobs_are_free(self):
        cancelled, jobs = run(5, 5, 'd', 'cancelled')
        jobs[0].update(conclusion='cancelled', completed=clock(5, 14), steps=[])
        jobs[1]['conclusion'] = 'failure'
        audit = ci_audit.Audit(history((cancelled, jobs)), price=0.01)
        reasons, after, _ = audit.failures()
        self.assertEqual((dict(reasons), after), ({}, 0))
        self.assertAlmostEqual(audit.total, 0.02)

    def test_a_pass_that_did_little_work_is_not_reused(self):
        short, jobs = run(5, 5, 'd')
        jobs[0].update(completed=clock(5, 90), steps=[step('set up', 5, 10, 70), step('no tests', 5, 70, 90)])
        full, more = run(6, 6, 'd')
        audit = ci_audit.Audit(history((short, jobs), (full, more)), price=0.01)
        self.assertAlmostEqual(audit.repeats(), 0.02)

    def test_a_run_restarted_on_the_same_commit_is_waste_and_a_newer_push_is_not(self):
        first, jobs = run(5, 5, 'd', 'cancelled')
        again, more = run(6, 6, 'd')
        pushed, last = run(7, 7, 'e', 'cancelled')
        again['commit'] = first['commit']
        audit = ci_audit.Audit(history((first, jobs), (again, more), (pushed, last)), price=0.01)
        self.assertAlmostEqual(audit.spend(audit.restarts()), 0.26)

    def test_the_report_keeps_money_and_time_apart_and_names_the_last_setup_change(self):
        self.data['setup_changes'] = [{'at': clock(2, 0), 'title': 'ci: new lanes'}]
        text = ci_audit.report(ci_audit.Audit(self.data, price=0.01))
        for heading in ('What sets the wait', 'Why runs fail', 'Runner demand'):
            self.assertIn(f'## {heading}', text)
        self.assertIn('last on 2026-01-05T02:00 UTC: ci: new lanes', text)
        money, minutes = (text.index(f'## Fixes that save {name}') for name in ('money', 'waiting time'))
        self.assertLess(money, text.index('Stop a run at its first failure'))
        self.assertLess(text.index('Stop a run at its first failure'), minutes)
        self.assertLess(minutes, text.index('Cut long jobs into 2-minute slices'))

    def test_a_log_that_cannot_hold_a_character_stops_no_report(self):
        """Windows logs use an old character table, and a commit title can hold any sign."""
        self.data['setup_changes'] = [{'at': clock(2, 0), 'title': 'Faster \u2713'}]
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'ci.json').write_text(json.dumps(self.data))
            done = subprocess.run(
                [sys.executable, '-B', ci_audit.__file__, Path(folder, 'ci.json'), '--cpu-minute-price', '0.01'],
                env={**os.environ, 'PYTHONIOENCODING': 'cp1252'}, capture_output=True, encoding='cp1252')
        self.assertIn('UTC: Faster ?. Older runs', done.stdout, done.stderr)

    def test_github_runs_join_the_open_change_and_pushes_join_none(self):
        pull = {'number': 9, 'head': {'ref': 'work', 'repo': {'id': 1}}, 'base': {'ref': 'trunk'},
                'created_at': clock(1, 0), 'closed_at': clock(2, 0), 'updated_at': '9999'}
        base = {'head_branch': 'work', 'head_sha': 'x', 'head_commit': None, 'actor': {'login': 'sam'},
                'head_repository': {'id': 1}, 'created_at': clock(3, 0), 'conclusion': 'success'}
        found = [{**base, 'id': 1, 'event': 'pull_request'}, {**base, 'id': 2, 'event': 'push'},
                 {**base, 'id': 3, 'event': 'pull_request', 'head_repository': {'id': 2}}]
        total = 3
        job = {'run_attempt': 1, 'name': 'test', 'labels': ['linux-4vcpu'], 'started_at': clock(3, 1),
               'completed_at': clock(3, 9), 'conclusion': 'success', 'steps': []}

        def answer(path):
            if '/pulls?' in path:
                return [pull]
            if '/commits?' in path:
                self.assertIn('&sha=trunk', path)
                return [{'commit': {'message': 'ci: new lanes\n\nWhy.', 'committer': {'date': clock(2, 0)}}}]
            if '/jobs?' in path:
                return {'jobs': [job], 'total_count': 1}
            return {'workflow_runs': found, 'total_count': total}

        with mock.patch.object(ci_collect, 'gh', side_effect=answer):
            data = ci_collect.collect_github('owner/name', 'ci.yml', 0)
        self.assertEqual([(row['change'], row['change_closed']) for row in data['runs']],
                         [(9, clock(2, 0)), ('work', None), ('work', None)])
        self.assertEqual(data['jobs'][0]['cpu'], 4)
        self.assertEqual(data['setup_changes'], [{'at': clock(2, 0), 'title': 'ci: new lanes'}])
        total = 1001
        with mock.patch.object(ci_collect, 'gh', side_effect=answer), self.assertRaisesRegex(SystemExit, '3 of 1001'):
            ci_collect.collect_github('owner/name', 'ci.yml', 0)

    def test_azure_runs_keep_every_attempt_and_a_time_limit_is_a_failure(self):
        def record(kind, name, start, end, result, **more):
            return {'type': kind, 'id': name, 'parentId': 'job', 'name': name, 'attempt': 1, 'result': result,
                    'startTime': clock(1, start)[:-1] + '.1234567Z', 'finishTime': clock(1, end), **more}

        late = record('Job', 'job', 200, 260, 'canceled', identifier='build.test.__default', attempt=2)
        stage = record('Stage', 'build', 0, 260, 'failed', previousAttempts=[{'attempt': 1, 'timelineId': 'old'}])
        kept = record('Job', 'lint', 10, 40, 'succeeded', identifier='build.lint')  # nobody repeated it
        build = {'id': 5, 'sourceBranch': 'refs/pull/9/merge', 'sourceVersion': 'merged', 'reason': 'pullRequest',
                 'triggerInfo': {'pr.sourceSha': 'pushed'}, 'queueTime': clock(1, 0), 'result': 'failed',
                 'requestedFor': {'displayName': 'sam'}, 'repository': {'type': 'TfsGit', 'id': 'code'}}
        answers = {
            'build/definitions': {'value': [{'id': 90}]},
            'build/builds': {'value': [build]},
            'build/builds/5/timeline': {
                'records': [stage, late, kept, record('Task', 'run tests', 210, 250, 'failed')]},
            'build/builds/5/timeline/old': {
                'records': [kept, record('Job', 'job', 10, 70, 'failed', identifier='build.test')]},
            'git/repositories/code/pullrequests/9': {'closedDate': clock(3, 0)}}
        asked = {}

        def answer(_, path, **query):
            asked[path] = query
            return answers[path], None

        with mock.patch.object(ci_collect.Azure, 'get', answer):
            data = ci_collect.collect_azure('group/project', 'ci', 1)
        # The live service refuses completed builds in the order of their queue time.
        self.assertEqual((asked['build/builds']['statusFilter'], asked['build/builds']['queryOrder']),
                         ('completed', 'finishTimeAscending'))
        self.assertEqual([(row['change'], row['change_closed'], row['commit']) for row in data['runs']],
                         [(9, clock(3, 0), 'pushed')])
        self.assertEqual([(job['name'], job['attempt'], job['conclusion'], len(job['steps'])) for job in data['jobs']],
                         [('build.test', 2, 'timed_out', 1), ('build.lint', 1, 'success', 0),
                          ('build.test', 1, 'failure', 0)])
        self.assertAlmostEqual(ci_audit.seconds(data['jobs'][0]['started']),
                               ci_audit.seconds(clock(1, 200)) + 0.1234567, places=5)
        self.assertIn('Jobs at once: 2 are enough', ci_audit.report(ci_audit.Audit(data, price=0.01)))

    def test_the_azure_sign_in_comes_from_the_azure_program(self):
        name, text = ('az.cmd', '@echo made-up\n') if os.name == 'nt' else ('az', '#!/bin/sh\necho made-up\n')
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, name).write_text(text)
            Path(folder, name).chmod(0o755)
            with mock.patch.dict(os.environ, {'PATH': folder + os.pathsep + os.environ['PATH']}):
                self.assertEqual(ci_collect.azure_token(), 'made-up')

    def test_an_azure_sign_in_never_goes_to_another_site(self):
        azure, asked = ci_collect.Azure('group/project'), []
        azure.token = 'made-up'
        reply = mock.MagicMock()
        reply.__enter__.return_value.status = 204
        with mock.patch.object(urllib.request, 'urlopen', side_effect=lambda ask, **_: asked.append(ask) or reply):
            azure.get('build/builds')
        self.assertEqual(asked[0].get_header('Authorization'), 'Bearer made-up')
        moved = urllib.request.HTTPRedirectHandler().redirect_request(
            asked[0], None, 302, 'Found', {}, 'https://other.invalid/')
        self.assertFalse(moved.has_header('Authorization'))


if __name__ == '__main__':
    unittest.main()
