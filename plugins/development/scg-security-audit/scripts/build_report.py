"""Turn report.md into a private report.html that is easy to read.

Always write the page. With --final also check the scope and review record.
The independent reviewer verifies the evidence behind those declarations.
"""
import argparse
import html
import re
import sys
from itertools import zip_longest
from pathlib import Path

# Red: critical, high, not checked and not done. Amber: medium and partly checked. Green: low, checked and done.
STYLE = """
:root { color-scheme: light dark; --ink: #17171b; --soft: #5b5b66; --paper: #fff; --rule: #dfdfe5; }
@media (prefers-color-scheme: dark) {
  :root { --ink: #f4f4f6; --soft: #b3b3bd; --paper: #19191e; --rule: #3b3b44; }
}
body { margin: 0; border-top: 6px solid #ff2178; background: var(--paper); color: var(--ink);
       font: 1rem/1.55 Inter, Arial, sans-serif; }
main { max-width: 66rem; margin: auto; padding: 2.5rem 1.5rem 4rem; overflow-wrap: break-word; }
h1, h2, h3 { font-family: "Space Grotesk", Inter, Arial, sans-serif; line-height: 1.2; break-after: avoid; }
h1 { font-size: clamp(1.75rem, 5vw, 2.5rem); margin: 0 0 .5rem; }
h1 + p { color: var(--soft); margin: 0; }
h2 { font-size: 1.5rem; margin: 3rem 0 1rem; }
h2:first-of-type + p { font-size: 1.25rem; line-height: 1.45; }
h3 { font-size: 1.125rem; margin: 2.5rem 0 .5rem; }
p, li { max-width: 46rem; }
code { font-size: .9em; overflow-wrap: anywhere; }
table { border-collapse: collapse; table-layout: fixed; width: 100%; margin: 1rem 0; font-size: .9375rem; }
th, td { box-sizing: border-box; border-bottom: 1px solid var(--rule); padding: .625rem 1rem .625rem 0;
         text-align: left; vertical-align: baseline; }
th { color: var(--soft); font-size: .875rem; font-weight: 600; }
thead th { border-bottom-width: 2px; }
/* One grid: in every table the main text or result starts 13rem from the left. */
.facts th, [data-label="Area"] { width: 13rem; }
[data-label="Issue"] { width: 4rem; }
[data-label="Rating"], [data-label="Result"], [data-label="Owner"] { width: 9rem; }
.counts { max-width: 52rem; }
.counts :is(th, td) { border: 0; padding: 0; }
.counts td { color: var(--soft); font-size: .875rem; }
.counts tr:last-child td { color: var(--ink); font-size: 2.25rem; font-weight: 700; line-height: 1.3; }
.tag { display: inline-block; margin-right: .375rem; border: 1px solid var(--soft); border-radius: 4px; padding: 0 .5rem;
       color: var(--ink); font-size: .8125rem; font-weight: 600; line-height: 1.25rem; white-space: nowrap;
       print-color-adjust: exact; }
td .tag + .tag { display: block; width: fit-content; margin-top: .25rem; }
.critical { background: #7f1020; border-color: #7f1020; color: #fff; }
.high { background: #d12f2f; border-color: #d12f2f; color: #fff; }
.medium { background: #ffb938; border-color: #ffb938; color: #3d2600; }
.low { background: #1f7a45; border-color: #1f7a45; color: #fff; }
.not-checked, .not-done, .draft { background: #ffd9d9; border-color: #ffd9d9; color: #7f1020; }
.status { padding: .75rem 1rem; border-left: .25rem solid; }
.partly-checked { background: #ffe6ad; border-color: #ffe6ad; color: #5f3a08; }
.checked, .done { background: #d3f2df; border-color: #d3f2df; color: #0b5137; }
@media screen and (max-width: 48rem) {
  /* Small screens: labels on the left, text on the right. */
  table:not(.counts), table:not(.counts) :is(tbody, tr, td) { display: block; }
  table:not(.counts) thead { display: none; }
  table:not(.counts) tr { border-bottom: 1px solid var(--rule); padding: .5rem 0; }
  table:not(.counts) :is(th, td) { border: 0; padding: .125rem 0; width: auto; }
  table.facts tr, table:not(.counts) td[data-label] {
    display: grid; grid-template-columns: clamp(6.5rem, 30%, 12rem) 1fr; gap: 1rem; align-items: baseline; }
  table:not(.counts) td[data-label]::before { content: attr(data-label); color: var(--soft); font-size: .875rem; font-weight: 600; }
}
@media print { html { font-size: 80%; } body { border: 0; } main { max-width: none; padding: 0; } tr { break-inside: avoid; } }
"""
RATINGS = ['Critical', 'High', 'Medium', 'Low']
EXCLUDED = ['Not applicable', 'Outside scope']
RESULTS = ['Checked', 'Partly checked', 'Not checked', *EXCLUDED]
LABELS = {*RATINGS, *RESULTS, 'Confirmed', 'Likely', 'Done', 'Not done'}
KINDS = {
    'heading': re.compile(r'(#{1,4}) +(.+)'),
    'table': re.compile(r'\|.*'),
    'facts': re.compile(r'[-*] +\*\*([^*]+?)(?::\*\*|\*\*:|\*\* [-\u2013\u2014]) +(.+)'),
    'ul': re.compile(r'[-*] +(.+)'),
    'ol': re.compile(r'\d+\. +(.+)'),
    'text': re.compile(r'.+'),
}


def inline(text):
    """Escape everything. Only bold, code and the known labels become markup."""
    parts = []
    for part in text.split(' · '):
        label = part.strip('* ')
        if label in LABELS:
            parts.append(f'<span class="tag {label.lower().replace(" ", "-")}">{label}</span>')
        else:
            part = re.sub(r'`([^`]+)`', lambda code: f'<code>{code[1].replace("/", "/<wbr>")}</code>', html.escape(part))
            parts.append(re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', part))
    return ' · '.join(parts).replace('</span> · ', '</span> ')


def blocks(report):
    """Group lines of one kind. Put a wrapped paragraph or list item back on one line."""
    found, gap = [('', [])], True
    for line in map(str.strip, report.splitlines()):
        kind = next((kind for kind, pattern in KINDS.items() if pattern.fullmatch(line)), '')
        last, lines = found[-1]
        if kind == 'text' and not gap and last in ('text', 'facts', 'ul', 'ol'):
            lines[-1] += ' ' + line
        elif kind == last and (kind in ('facts', 'ul', 'ol') or kind == 'table' and not gap):
            lines.append(line)
        elif kind:
            found.append((kind, [line]))
        gap = not kind
    return found[1:]


def split_rows(lines):
    """Split table lines into rows of cells. Leave out the line under the header."""
    rows = [[cell.strip().replace('\\|', '|') for cell in re.split(r'(?<!\\)\|', line.strip('|'))] for line in lines]
    return [row for row in rows if not all(re.fullmatch(r':?-+:?', cell) for cell in row)] or [[]]


def recount(report):
    """Take each step's result from the tables under its heading, because a typed count can be wrong."""
    for section in re.split(r'(?m)^ *#{1,3} +', report)[1:]:
        name, _, text = section.partition('\n')
        tables = [split_rows(lines) for kind, lines in blocks(text) if kind == 'table']
        results = [dict(zip(head, row)).get('Result', '') for head, *body in tables if 'Result' in head for row in body]
        labels = [result.split(' · ')[0].strip('* ') for result in results]
        areas = [label for label in labels if label not in EXCLUDED]
        if not labels or set(labels) - set(RESULTS):
            continue  # Without a clear table, the typed result stays.
        label = step_result(labels)
        count = f'{areas.count("Checked")} of {len(areas)}'
        # In the summary line, change only the label and the numbers. Add a missing count.
        line = rf'(?m)^([^\w|\n]*{re.escape(name.strip())}[^\w|\n]* \**)(?:{"|".join(RESULTS)})(\**)'
        report, found = re.subn(line + r'([^\w\n]+)\d+ of \d+(?=\s+areas)', rf'\g<1>{label}\2\g<3>{count}', report)
        if not found:
            added = f' · {count} areas fully checked' if label == 'Partly checked' else ''
            report = re.sub(line, rf'\g<1>{label}\2{added}', report)
    return report


def step_result(labels):
    areas = set(labels) - set(EXCLUDED)
    if not areas:
        return 'Outside scope' if 'Outside scope' in labels else 'Not applicable'
    if areas in ({'Checked'}, {'Not checked'}):
        return next(iter(areas))
    return 'Partly checked'


def records(text, heading, columns):
    """Only one complete table under the named heading can support a handover."""
    sections = re.split(r'(?m)^ *#{1,3} +', text)[1:]
    matches = [s.partition('\n')[2] for s in sections if s.partition('\n')[0].strip() == heading]
    tables = [split_rows(lines) for s in matches for kind, lines in blocks(s) if kind == 'table']
    if len(matches) != 1 or len(tables) != 1 or tables[0][0] != columns:
        raise ValueError(f'Use the template table for {heading}.')
    rows = tables[0][1:]
    if not rows or any(len(row) != len(columns) or not all(row) for row in rows):
        raise ValueError(f'Fill in every field in {heading}.')
    return rows


def inventory(report):
    reviewed, blocked = set(), set()
    targets = set()
    columns = ['Step', 'Targets', 'In scope', 'Reviewed', 'Blocked', 'Source']
    for step, name, total, read, missing, source in records(report, 'Scope inventory', columns):
        key = step, name.casefold()
        if step not in ('1', '2') or key in targets:
            raise ValueError('List each group of targets once under its step.')
        targets.add(key)
        if not all(n.isascii() and n.isdecimal() for n in (total, read, missing)):
            raise ValueError('Use whole numbers for the scope inventory.')
        total, read, missing = map(int, (total, read, missing))
        if not total or read + missing != total:
            raise ValueError(f'Reconcile all targets for step {step}. Finish any available work.')
        if read:
            reviewed.add(step)
        if missing:
            blocked.add(step)
    return reviewed, blocked


def check_step(report, template, name, limited):
    columns = ['Area', 'Result', 'Details', 'Remaining work']
    expected = [row[0] for row in records(template, name, columns)]
    rows = records(report, name, columns)
    if sorted(row[0] for row in rows) != sorted(expected):
        raise ValueError(f'Include every area exactly once in {name}.')
    labels = []
    for area, result, details, work in rows:
        if result not in RESULTS or (result == 'Outside scope' and not limited):
            raise ValueError(f'Check the result and requested scope for {area}.')
        if details in ('Step 1 not started', 'Step 2 not started', 'Tracker not opened'):
            raise ValueError(f'Record the evidence or attempted checks for {area}.')
        if result in ('Partly checked', 'Not checked'):
            parts = work.split(' · ')
            if len(parts) != 3 or parts[0] != 'Blocked' or not all(x.strip() for x in parts):
                raise ValueError(f'Finish {area} or document the blocker, owner and next check.')
        elif work != 'None':
            raise ValueError(f'Resolve the remaining work for {area}.')
        labels.append(result)
    return step_result(labels)


def handover(report):
    """Classify the declared work separately from the severity of the findings."""
    try:
        if '{{' in report:
            raise ValueError('Fill in the template fields.')
        fields = {}
        for kind, lines in blocks(report):
            if kind == 'facts':
                for line in lines:
                    key, value = KINDS[kind].fullmatch(line).groups()
                    fields.setdefault(key, []).append(value)

        def field(key):
            if len(fields.get(key, [])) != 1:
                raise ValueError(f'Include one summary entry for {key}.')
            return fields[key][0]

        scope = field('Requested scope')
        limited = re.fullmatch(r'Limited · \S.*', scope)
        if scope != 'Full' and not limited:
            raise ValueError('Record the scope requested by the user.')
        template = Path(__file__).resolve().parents[1] / 'skills/security-audit/assets/report-template.md'
        source = template.read_text(encoding='utf-8')
        reviewed, blocked = inventory(report)
        for step, name in [('1', 'Step 1, application code'), ('2', 'Step 2, deployed systems')]:
            result = check_step(report, source, name, limited)
            if field(name).split(' · ')[0].strip('* ') != result:
                raise ValueError(f'Correct the summary for {name}.')
            if (step in reviewed | blocked) != (result not in EXCLUDED):
                raise ValueError(f'Match {name} to its inventory.')
            if (step in blocked) != (result in ('Partly checked', 'Not checked')):
                raise ValueError(f'Reconcile the blocked targets and areas for {name}.')
            if result == 'Not checked' and step in reviewed:
                raise ValueError(f'Explain the reviewed targets for {name}.')
        if field('Fact check').split(' · ')[0] != 'Done':
            raise ValueError('The independent fact check is outstanding.')
        if not re.fullmatch(r'Done · \S.*', field('Coverage review')):
            raise ValueError('Obtain an independent review of scope, omissions and all gaps.')
    except (OSError, ValueError) as error:
        return 'Draft', str(error) if isinstance(error, ValueError) else 'The report template is unavailable.'
    if blocked:
        return 'Partial audit', 'Some checks remain blocked. See the evidence and next steps below.'
    if limited:
        return 'Limited review', 'Coverage applies only to the requested scope.'
    return 'Full audit', 'The reviewer accounted for the requested scope. Findings may remain open.'


def table(lines):
    """The first row is the header. Each cell carries its heading for small screens."""
    head, *body = split_rows(lines)
    parts = [f'<table{" class=counts" if head == RATINGS else ""}><thead><tr>',
             *(f'<th data-label="{html.escape(cell)}">{inline(cell)}</th>' for cell in head), '</tr></thead><tbody>']
    for row in body:
        cells = zip_longest(row, head[:len(row)], fillvalue='')
        parts += ['<tr>', *(f'<td data-label="{html.escape(name)}"><div>{inline(cell)}</div></td>' for cell, name in cells), '</tr>']
    return ''.join(parts) + '</tbody></table>'


def render(report, status, reason):
    """Support headings, tables, lists, bold and code. Show the rest as plain text."""
    tone = {'Full audit': 'done', 'Draft': 'draft'}.get(status, 'partly-checked')
    parts = [f'<p class="status {tone}"><strong>{status}</strong> · {html.escape(reason)}</p>']
    for kind, lines in blocks(report):
        found = [KINDS[kind].fullmatch(line) for line in lines]
        if kind == 'table':
            parts.append(table(lines))
        elif kind == 'heading':
            level = len(found[0][1])
            parts.append(f'<h{level}>{inline(found[0][2])}</h{level}>')
        elif kind == 'facts':
            rows = []
            for fact in found:
                name, value = fact.groups()
                label, sep, detail = value.partition(' · ')
                if status != 'Full audit' and name in ('Fact check', 'Coverage review') and label.strip('* ') == 'Done':
                    checked = 'Findings reviewed' if name == 'Fact check' else 'Scope reviewed'
                    value = 'Review required' if name == 'Coverage review' and status == 'Draft' else checked + sep + detail
                rows.append(f'<tr><th scope="row">{inline(name)}</th><td>{inline(value)}</td></tr>')
            parts.append(f'<table class="facts"><tbody>{"".join(rows)}</tbody></table>')
        elif kind in ('ul', 'ol'):
            parts.append(f'<{kind}>' + ''.join(f'<li>{inline(item[1])}</li>' for item in found) + f'</{kind}>')
        else:
            parts.append(f'<p>{inline(lines[0])}</p>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            f'<title>Security audit</title><style>{STYLE}</style></head><body><main>\n'
            + '\n'.join(parts) + '\n</main></body></html>\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path, help='path to report.md')
    parser.add_argument('--final', action='store_true', help='Check readiness for handover after saving the page.')
    args = parser.parse_args()
    path = args.report
    try:
        report = path.read_text(encoding='utf-8-sig', errors='replace')
        counted = recount(report)
        page = path.with_suffix('.html')
        status, reason = handover(report)
        # Omitted counts are added on the page. Contradictory counts must be fixed in both copies.
        wrong = [new for old, new in zip(report.splitlines(), counted.splitlines())
                 if old not in (new, re.sub(r' · \d+ of \d+ areas fully checked', '', new))]
        if wrong:
            status, reason = 'Draft', 'Correct the step summaries in the source report.'
        page.write_text(render(counted, status, reason), encoding='utf-8')
    except OSError as error:
        parser.error(f'Cannot read the report or save the page: {error}')
    unfilled = report.count('{{')
    if unfilled:
        print(f'Note: {unfilled} template fields are still empty.', file=sys.stderr)
    if wrong:
        print('Note: the page shows these results from their tables. Correct report.md too:', *wrong, sep='\n', file=sys.stderr)
    print(page)
    if args.final:
        print(f'{status} · {reason}', file=sys.stderr)
        return {'Draft': 1, 'Partial audit': 3}.get(status, 0)


if __name__ == '__main__':
    sys.exit(main())
