"""Reconstruct ticket flow and count related evidence in the same local weeks."""
from datetime import datetime, time, timedelta
from math import ceil
from statistics import mean, median

OPEN = {'open', 'active', 'waiting'}
DONE = {'waiting', 'closed'}
CLOSED = {'closed', 'removed', 'duplicate'}
STAGES = ('before', 'review', 'after', 'unknown')


def ratio(part, total):
    return round(100 * part / total, 1) if total and part is not None else None


def days(start, finish):
    return (finish.timestamp() - start.timestamp()) / 86400


def timeline(item, local, until):
    """Save all transitions, but credit development once at the last qualifying entry."""
    changes, events = [], []
    previous = active = done = closed = None
    for stamp, state in item['states']:
        at = local(stamp, 'ticket')
        if state not in OPEN | CLOSED or (changes and at.timestamp() < changes[-1][0].timestamp()):
            raise ValueError('Check the state and date order in work.history.')
        if at >= until:
            break
        if state == previous:
            continue
        if not changes:
            events.append((at, 'new'))
        if state == 'active':
            active = at
        if state in DONE and previous not in DONE:
            done = at
        if previous in DONE and state in ('active', 'open'):
            events.append((at, 'returns'))
        if previous in CLOSED and state in OPEN:
            events.append((at, 'reopened'))
        if state in CLOSED and previous not in CLOSED:
            events.append((at, state))
        if state == 'closed':
            closed = at
        changes.append((at, state))
        previous = state
    if not changes or item['type'] not in ('bug', 'task', 'feature', 'other'):
        raise ValueError('Every ticket needs a type and history from creation to the cutoff.')
    record = {k: v for k, v in item.items() if k not in ('states', 'doneAt', 'daysWaitingForTesting', 'cycle', 'elapsed')}
    if previous in DONE:
        events.append((done, 'finished'))
        record.update(doneAt=done.isoformat(), lead=days(changes[0][0], done))
        if active and active <= done:
            record['cycle'] = days(active, done)
        if previous == 'closed' and closed > done:
            record['elapsed'] = days(done, closed)
            record['daysWaitingForTesting'] = sum(days(a, b) for (a, state), (b, _) in zip(changes, changes[1:])
                                                   if state == 'waiting')
    return record, changes, events


def ticket_flow(out, histories, start, end):
    durations = {name: [] for name in ('lead', 'bug', 'cycle', 'wait', 'age', 'pending')}
    for key in ('opening new finished closed duplicate removed reopened returns open waiting old aged '
                'bugNew bugFinished bugClosed bugOpen bugReturns bugReopened').split():
        out[key] = 0
    for item, changes, events in histories:
        bug = item['type'] == 'bug'
        before = state = None
        for at, status in changes:
            if at >= end:
                break
            state, since = status, at
            if at < start:
                before = status
        out['opening'] += before in OPEN
        if state in OPEN:
            age = days(changes[0][0], end)
            durations['age'].append(age)
            out['open'] += 1
            out['bugOpen'] += bug
            out['old'] += age >= 180
            if state == 'waiting':
                wait = days(since, end)
                durations['pending'].append(wait)
                out['waiting'] += 1
                out['aged'] += wait >= 30
        for at, event in events:
            if start <= at < end:
                out[event] += 1
                key = 'bug' + event.title()
                if bug and key in out:
                    out[key] += 1
                if event == 'finished':
                    durations['lead'].append(item['lead'])
                    if bug:
                        durations['bug'].append(item['lead'])
                    if 'cycle' in item:
                        durations['cycle'].append(item['cycle'])
                    if 'elapsed' in item:
                        durations['wait'].append(item['elapsed'])
    if out['opening'] + out['new'] + out['reopened'] - sum(out[k] for k in CLOSED) != out['open']:
        raise ValueError('The ticket balance does not match. Check the opening inventory and transitions.')
    out['bugShare'] = ratio(out['bugNew'], out['new'])
    for label, values in durations.items():
        out[label + 'Count'] = len(values)
        if values:
            out[label + 'Mean'] = round(mean(values), 1)
            out[label + 'Median'] = round(median(values), 1)
            out[label + 'P90'] = round(sorted(values)[ceil(.9 * len(values)) - 1], 1)


def count_tests(out, tests):
    out['sessions'] = len(tests)
    for test in tests:
        if test.get('stage', 'unknown') not in STAGES:
            raise ValueError('Unknown test stage.')
        for key in ('executions', 'passed'):
            value = test.get(key)
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError('Test totals must be non-negative integers.')
        if test.get('passed') is not None and test['passed'] > test['executions']:
            raise ValueError('More passes than test executions.')
    for key in ('executions', 'passed'):
        if all(t.get(key) is not None for t in tests):
            out[key] = sum(t[key] for t in tests)
    if 'executions' in out:
        for stage in STAGES:
            out[stage] = sum(t['executions'] for t in tests if t.get('stage', 'unknown') == stage)


class Audit:
    def __init__(self, settings, window, lanes, unique, unreadable, releases):
        midnight = lambda day: datetime.combine(day, time(), window.zone)
        self.edges = [midnight(window.first + timedelta(weeks=i)) for i in range(len(window.keys) + 1)]
        period = settings.get('period')
        self.start, self.end = self.edges[0], self.edges[-1]
        if period is not None:
            self.start, self.end = (window.local(period[k], 'period') for k in ('from', 'until'))
            week = timedelta(weeks=1)
            if not (self.edges[0] - week < self.start <= self.edges[0]
                    and self.edges[-1] <= self.end < self.edges[-1] + week):
                raise ValueError('period must contain the rated weeks and only the adjacent partial weeks.')
        self.data, self.reach = {}, {}
        self.products = list(dict.fromkeys((lanes['delivery'] or {}).get('products') or []))
        self.releases = releases
        for name, source, stamp in (
            ('history', (lanes['work'] or {}).get('history'), None),
            ('tests', (lanes['delivery'] or {}).get('tests'), 'finishedAt'),
            ('builds', (lanes['delivery'] or {}).get('builds'), 'finishedAt'),
            ('changes', (lanes['code'] or {}).get('changes'), 'at'),
            ('pulls', lanes['code'], 'mergedAt'), ('delivery', lanes['delivery'], 'finishedAt'),
            ('work', lanes['work'], 'doneAt')):
            if not source or 'records' not in source or unreadable(source):
                continue
            if not isinstance(source['records'], list):
                raise ValueError(f'{name} needs a list of records.')
            if name not in ('work', 'delivery', 'pulls') and source.get('complete') is not True:
                continue
            if name == 'history' and (unreadable(lanes['work']) or source.get('coveredFrom')
                                      or lanes['work'].get('coveredFrom')):
                continue
            records = unique(source, name)
            for r in records:
                product = r.get('product') or 'Unassigned'
                if product not in self.products:
                    self.products.append(product)
            if name == 'history':
                records = [timeline(r, window.local, self.end) for r in records]
                done = []
                for ticket, _, events in records:
                    if 'doneAt' in ticket:
                        ticket['reopened'] = any(k == 'returns' and self.edges[0] <= at < self.edges[-1]
                                                 for at, k in events)
                        done.append(ticket)
                lanes['work']['records'] = done
            else:
                records = [(window.local(r[stamp], name), r) for r in records]
            self.data[name] = records
            self.reach[name] = source.get('coveredFrom') or ''
            if self.reach[name]:
                datetime.strptime(self.reach[name], '%Y-%m-%d')

    def row(self, start, end, product=None):
        row = dict(start=start.isoformat(), until=end.isoformat())
        def matches(r):
            return product is None or (r.get('product') or 'Unassigned') == product

        def select(name):
            if name not in self.data or start.date().isoformat() < self.reach[name]:
                return None
            return [r for at, r in self.data[name] if start <= at < end and matches(r)]

        if 'history' in self.data:
            ticket_flow(row, (h for h in self.data['history'] if matches(h[0])), start, end)
        elif (work := select('work')) is not None:
            row.update(finished=len(work), bugFinished=sum(r.get('type') == 'bug' for r in work))
        row['finishedShare'] = ratio(row.get('bugFinished'), row.get('finished'))
        if (runs := select('delivery')) is not None:
            live = [r for r in runs if r.get('production')]
            row.update(production=len(live), deployments=len(runs), releases=len(self.releases(live)))
        if (tests := select('tests')) is not None:
            count_tests(row, tests)
        if (builds := select('builds')) is not None:
            if any(r['outcome'] not in ('success', 'failed', 'cancelled', 'other') for r in builds):
                raise ValueError('Check build outcomes.')
            row.update(builds=len(builds), successful=sum(r['outcome'] == 'success' for r in builds),
                       failed=sum(r['outcome'] == 'failed' for r in builds))
        if (pulls := select('pulls')) is not None:
            row['merged'] = len(pulls)
            for key in ('approvedByOther', 'docs', 'testsChanged', 'bot', 'sync', 'revised'):
                if all(type(r.get(key)) is bool for r in pulls):
                    row[key] = sum(r[key] for r in pulls)
            if all(isinstance(r.get('tickets'), list) for r in pulls):
                row['linked'] = sum(bool(r['tickets']) for r in pulls)
                row['linkShare'] = ratio(row['linked'], len(pulls))
        if (changes := select('changes')) is not None:
            for kind in ('customer', 'internal', 'shared', 'other'):
                row[kind] = sum(r['kind'] == kind for r in changes)
            if sum(row[k] for k in ('customer', 'internal', 'shared', 'other')) != len(changes):
                raise ValueError('Unrecognised change category.')
        return row

    def result(self):
        edges = sorted(set([self.start, *self.edges, self.end]))
        rows = [dict(self.row(a, b), partial=a < self.edges[0] or b > self.edges[-1])
                for a, b in zip(edges, edges[1:])]
        full = self.row(self.edges[0], self.edges[-1])
        products = []
        width = min(4, (len(self.edges) - 1) // 2)
        for product in self.products:
            row = self.row(self.edges[0], self.edges[-1], product)
            row.update(product=product, testShare=ratio(row.get('executions'), full.get('executions')))
            if width:
                row['first'] = self.row(self.edges[0], self.edges[width], product).get('executions')
                row['last'] = self.row(self.edges[-1-width], self.edges[-1], product).get('executions')
            products.append(row)
        return dict(rows=rows, full=full, total=self.row(self.start, self.end), products=products, width=width)
