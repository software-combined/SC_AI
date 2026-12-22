"""Self-contained charts, accessible tables and exports for the same audit rows."""
import csv
import math
from datetime import datetime
from html import escape as esc

LABELS = {
    'start': 'Start', 'until': 'End excluded', 'partial': 'Partial week', 'product': 'Product',
    'opening': 'Open at start', 'new': 'New tickets', 'finished': 'Development finished',
    'closed': 'Tickets closed', 'duplicate': 'Duplicate closures', 'removed': 'Tickets removed',
    'reopened': 'Reopenings', 'returns': 'Returns to development', 'open': 'Open tickets',
    'old': 'Open at least 180 days', 'waiting': 'Waiting for checks or closure',
    'aged': 'Waiting at least 30 days', 'bugNew': 'New bug tickets', 'bugFinished': 'Development finished on bugs',
    'bugClosed': 'Bug tickets closed', 'bugOpen': 'Open bugs', 'bugReturns': 'Bugs sent back',
    'bugReopened': 'Bugs reopened', 'bugShare': 'New bugs (%)', 'finishedShare': 'Bugs in finished work (%)',
    'merged': 'Requests merged', 'linked': 'With a ticket link', 'linkShare': 'With a ticket link (%)',
    'approvedByOther': 'With another approval', 'docs': 'Documentation changes', 'testsChanged': 'Test file changes',
    'bot': 'Automated requests', 'sync': 'Branch copies', 'revised': 'Updated requests',
    'customer': 'Customer products', 'internal': 'Internal tools', 'shared': 'Shared services', 'other': 'Other changes',
    'sessions': 'Test sessions', 'executions': 'Tests run', 'passed': 'Tests passed', 'testShare': 'Share of tests (%)',
    'first': 'Tests at start', 'last': 'Tests at end', 'before': 'Before request', 'review': 'During review',
    'after': 'After merge', 'unknown': 'Stage unknown', 'builds': 'Builds', 'successful': 'Successful builds',
    'failed': 'Failed builds', 'deployments': 'All deployments', 'production': 'Production deployments',
    'releases': 'Release days by product',
}
DURATIONS = {'lead': 'Creation to end of development', 'bug': 'Same time for bug tickets',
             'cycle': 'Active work started to end of development', 'wait': 'End of development to closure',
             'pending': 'Current wait for checks or closure', 'age': 'Age of open tickets'}
for key, title in DURATIONS.items():
    for suffix in ('Count', 'Mean', 'Median', 'P90'):
        LABELS[key + suffix] = title + (' / Tickets' if suffix == 'Count' else ' / Days / ' + suffix)


def export(path, audit):
    for suffix, rows in [('Weekly Results', audit['rows']), ('Products', audit['products'])]:
        fields = [key for key in LABELS if any(key in r for r in rows)] or ['product']
        with path.with_name(path.stem + ' - ' + suffix + '.csv').open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([LABELS[key] for key in fields])
            for row in rows:
                cells = [row.get(k) for k in fields]
                writer.writerow(["'" + x if isinstance(x, str) and x.lstrip().startswith(('=', '+', '-', '@'))
                                 else x for x in cells])


def show(value):
    if value is None:
        return '—'
    return esc(str(value)) if isinstance(value, str) else f'{value:,}'


def table(headers, rows):
    head = ''.join(f'<th scope="col">{h}</th>' for h in headers)
    body = ''.join(f'<tr><th scope="row">{show(row[0])}</th>' +
                   ''.join(f'<td>{show(v)}</td>' for v in row[1:]) + '</tr>' for row in rows)
    return f'<div class="scroll" tabindex="0"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def chart(rows, title, keys):
    keys = [k for k in keys.split() if any(r.get(k) is not None for r in rows)]
    if not keys:
        return f'<p class="muted">{title}. No complete week has enough records.</p>'
    dates = [datetime.fromisoformat(r['start']).strftime('%d %b %Y') for r in rows]
    peak = max(r.get(k) or 0 for k in keys for r in rows)
    if keys[0] == 'before' and not peak and any(r.get('unknown') for r in rows):
        return '<p>We could not place the tests before, during or after code review.</p>'
    step = 25 if keys[0].endswith('Share') else max(1, math.ceil(peak / 4))
    x = [344] if len(rows) == 1 else [round(66 + 556 * i / (len(rows) - 1), 2) for i in range(len(rows))]
    plot, legend = [], []
    for i in range(5):
        y = 172 - 39 * i
        plot.append(f'<path d="M66 {y}H622" stroke="var(--line)"/>'
                    f'<text x="57" y="{y+5}" text-anchor="end">{step*i:,}</text>')
    ticks = min(6, len(rows))
    for i in range(ticks):
        j = round(i * (len(rows)-1) / max(1, ticks-1))
        plot.append(f'<text x="{x[j]}" y="197" text-anchor="middle">{dates[j][:6]}</text>')
    for k, colour, dash in zip(keys, ('progress', 'action', 'link'), ('none', '8 4', '2 4')):
        ink = f'var(--{colour})'
        legend.append(f'<span style="color:{ink}"><svg width="26" height="12" aria-hidden="true">'
                      f'<path d="M0 7H24" stroke="currentColor" stroke-width="3" stroke-dasharray="{dash}"/>'
                      f'</svg> {LABELS[k].replace(" / Days / Mean", "")}</span>')
        line, points, move = [], [], 'M'
        for i, row in enumerate(rows):
            v = row.get(k)
            if v is None:
                move = 'M'
                continue
            y = round(172 - 39 * v / step, 2)
            line.append(f'{move}{x[i]} {y}')
            move = 'L'
            points.append(f'<circle cx="{x[i]}" cy="{y}" r="3" fill="{ink}">'
                          f'<title>{dates[i]} · {LABELS[k]} · {show(v)}</title></circle>')
        plot.append(f'<path d="{" ".join(line)}" fill="none" stroke="{ink}" stroke-width="2.5" '
                    f'stroke-dasharray="{dash}"/>' + ''.join(points))
    values = table(['Monday'] + [LABELS[k] for k in keys],
                   [[date] + [row.get(k) for k in keys] for date, row in zip(dates, rows)])
    return (f'<figure class="panel"><figcaption>{title}</figcaption><div class="key">{"".join(legend)}</div>'
            f'<div class="graph" tabindex="0"><svg viewBox="0 0 662 210" role="img" aria-label="{title}">'
            f'{"".join(plot)}</svg></div><p class="muted">Weeks starting {dates[0]} to {dates[-1]}</p>'
            f'<details><summary>Weekly figures</summary>{values}</details></figure>')


def review(audit):
    if not audit:
        return ''
    rows = [r for r in audit['rows'] if not r['partial']]
    total, full, products = audit['total'], audit['full'], audit['products']
    def compare(keys):
        fields = keys.split()
        periods = [('Full weeks', full)]
        if len(rows) != len(audit['rows']):
            periods += [(r['start'][:10] + ' (partial)', r) for r in audit['rows'] if r['partial']]
            periods.append(('All dates', total))
        return table(['Period'] + [LABELS[k] for k in fields],
                     [[name] + [r.get(k) for k in fields] for name, r in periods])

    def split(keys):
        fields = keys.split()
        if not products or not any(p.get(k) is not None for p in products for k in fields):
            return '<p>We lack records for a product comparison.</p>'
        return table(['Product'] + [LABELS[k] for k in fields],
                     [[row['product']] + [row.get(k) for k in fields] for row in products])

    def pair(first, second):
        return '<div class="graphs">' + chart(rows, *first) + chart(rows, *second) + '</div>'

    times = table(['Calendar days', 'Tickets', 'Average', 'Median', '90th percentile'],
                  [[label] + [full.get(k+s) for s in ('Count', 'Mean', 'Median', 'P90')]
                   for k, label in DURATIONS.items()])
    width = audit['width']
    start, end = (datetime.fromisoformat(total[k]).strftime('%d %b %Y at %H:%M') for k in ('start', 'until'))
    return f"""<section class="audit"><h2>Tickets and open work</h2>
<p>From {start} up to, but excluding, {end}.
Charts and product tables use full weeks. A dash or gap means we lack data or cannot calculate a percentage.</p>
{compare('opening new finished closed open')}
<p>Development can finish before a ticket closes. A ticket can close more than once.
We count the last completion if the work remains complete at the end of the review.</p>
{pair(('Tickets each week','new finished closed'), ('Open tickets at week end','open old'))}
{compare('reopened duplicate removed returns waiting aged')}
<h2>Bug tickets</h2>
<p>New bugs as a percentage of all new tickets measure incoming work.
The other percentage counts bugs among tickets with development complete.
Neither percentage tells us how often customers find a bug.</p>
{compare('bugNew bugFinished bugClosed bugOpen bugShare finishedShare')}
{compare('bugReopened bugReturns')}
{pair(('Bug tickets each week','bugNew bugFinished bugClosed'), ('Bug share each week (%)','bugShare finishedShare'))}
<p>We group tickets by product at the end of the review. A return sends work back to development.
A reopening moves a closed ticket back to an open state. One change can count in both groups.</p>
{split('new finished open bugNew bugFinished bugOpen')}
<h2>Time to finish work</h2>
{pair(('Tickets waiting at week end','waiting aged'), ('Average days to finish development','leadMean bugMean'))}
{times}
<p>The median is the middle value. The 90th percentile covers at least nine in ten observations.
We count completed waits only when closure came later. Open waits can include testing or a delayed status update.</p>
<h2>Code changes and review</h2>
<p>A pull request proposes a change. A merge adds it to a branch.
One change can update tests and documentation. These counts cannot measure hours or review quality.</p>
{pair(('Pull requests merged each week','merged linked approvedByOther'), ('Saved changes by purpose','customer internal shared'))}
{compare('merged linked linkShare approvedByOther revised')}
{compare('docs testsChanged bot sync other')}
<h2>Automated tests</h2>
<p>A session can run many tests. We count each execution, including repeats.
Product shares use all recorded executions. They cannot measure how much code the tests cover.</p>
{pair(('Completed sessions each week','sessions'), ('Tests run by stage','before review after'))}
{compare('sessions executions passed unknown')}
<p>{f'Compare tests in the first {width} weeks with tests in the last {width} weeks.' if width > 1 else 'Compare the first and last weeks when both are available.'}
Short histories can hide earlier tests. Unassigned tests may belong to any product.</p>
{split('sessions executions testShare first last')}
{split('before review after unknown')}
<h2>Deployments to production</h2>
<p>A build prepares software. A deployment installs a version in one environment.
Production is the live system. We count a release once per product per day and exclude repeat installations.
Customer use needs separate evidence.</p>
{pair(('Builds each week','builds successful failed'), ('Deployments and releases each week','deployments production releases'))}
{compare('builds successful failed production releases')}
{split('deployments production releases')}
</section>"""
