"""Render the lead's plain Markdown offline and check the exact review files."""
import argparse
import hashlib
import html
import re
from datetime import date
from pathlib import Path


STYLE = """
:root { color-scheme: light dark; --ink: #17171b; --paper: white; --rule: #d8d8dc;
        --accent: #b0104f; --panel: #fff4f8; }
@media (prefers-color-scheme: dark) {
  :root { --ink: #fafafa; --paper: #19191e; --rule: #55555c;
          --accent: #ff92bc; --panel: #34212a; }
}
body { margin: 0; border-top: 6px solid #ff2178; background: var(--paper);
       color: var(--ink); font: 1.125rem/1.6 Inter, Arial, sans-serif; }
main { max-width: 40rem; margin: auto; padding: 3rem 1.25rem; overflow-wrap: anywhere; }
header { color: var(--accent); font-size: .8rem; font-weight: 700;
         letter-spacing: .08em; text-transform: uppercase; }
h1, h2, h3 { font-family: "Space Grotesk", Inter, Arial, sans-serif;
             letter-spacing: -.02em; line-height: 1.2; break-after: avoid; }
h1 { font-size: clamp(1.875rem, 5vw, 2.5rem); margin: .6rem 0 1.5rem; }
h2 { border-top: 1px solid var(--rule); padding-top: 1.5rem; margin-top: 2rem;
     font-size: 1.5rem; }
h3 { font-size: 1.2rem; margin: 1.5rem 0 .5rem; }
h1 + h2 { background: var(--panel); border: 0; border-left: 4px solid #ff2178;
          padding: .75rem 1rem; margin-top: 0; }
ul { padding-left: 1.4rem; }
li { margin: .6rem 0; }
li::marker { color: var(--accent); }
@media print {
  body { background: white; color: black; font-size: 12pt; }
  header, li::marker { color: black; }
  main { max-width: none; padding: 0; }
  h1 + h2 { background: white; }
}
"""


def records(note, label, fields):
    """Read the few structured lines in otherwise private Markdown notes."""
    for line in note.splitlines():
        parts = [part.strip() for part in line.split('|')]
        if parts[0] == label:
            if len(parts) != fields + 1 or not all(parts) or '{{' in line:
                raise ValueError(f'Complete each {label} row in the private notes.')
            yield parts[1:]


def assessment(scope, evidence):
    """Reconcile planned technical work separately from approval of the writing."""
    modes = {'Code only': {'C'}, 'Systems only': {'S'}, 'Code and systems': {'C', 'S'}}
    scopes = [row[0] for row in records(scope, 'Scope', 1)]
    if len(scopes) != 1 or scopes[0] not in modes:
        raise ValueError('Record the approved scope once before assessing coverage.')
    mode = scopes[0]
    planned = set()
    for key, target, question in records(scope, 'Check', 3):
        if not re.fullmatch(r'[CS][1-9][0-9]*', key) or key in planned:
            raise ValueError('Give each technical check a unique C or S number.')
        planned.add(key)
    if {key[0] for key in planned} != modes[mode]:
        raise ValueError('Plan technical checks for each requested area.')

    results = {}
    for key, kind, reference, outcome in records(evidence, 'Result', 4):
        if key not in planned or key in results:
            raise ValueError('Match each result to a single planned check.')
        if kind == 'Code' and key.startswith('C'):
            if not re.fullmatch(r'\S+ .+:[1-9][0-9]*', reference):
                raise ValueError('Cite the revision and source file with its line number.')
        elif kind == 'Settings' and key.startswith('S'):
            day, _, capture = reference.partition(' ')
            try:
                date.fromisoformat(day)
            except ValueError:
                raise ValueError('Date each settings capture as YYYY-MM-DD.') from None
            if not capture.strip():
                raise ValueError('Cite the settings capture after the date.')
        elif kind != 'Blocked':
            raise ValueError('Use applicable Code or Settings evidence, or record the blocker.')
        results[key] = kind != 'Blocked'
    if planned != results.keys() or not all(results.values()):
        raise ValueError('Continue the assessment or give a progress update. No audit report yet.')

    code = 'Complete' if 'C' in modes[mode] else 'Not requested'
    systems = 'Complete' if 'S' in modes[mode] else 'Not requested'
    return f'Step 1 (application code) — {code} · Step 2 (deployed systems) — {systems}', planned


def validate_report(report, progress):
    """Check the structure of assets/report-template.md before creating any file."""
    lines = [line.strip() for line in report.splitlines() if line.strip()]
    if '{{' in report or '}}' in report or len(lines) < 6:
        raise ValueError('Replace all fields in the mandatory report template.')
    title, result, impact, steps, gap, heading = lines[:6]
    if steps != progress:
        raise ValueError(f'Use the coverage supported by the check records: {progress}')
    if (not title.startswith('# ') or not result.startswith('## ')
            or impact.startswith(('#', '- ', 'Main gap —')) or not gap.startswith('Main gap — ')
            or heading != '### What to do first' or lines.count(heading) != 1):
        raise ValueError('Complete the report template in order. Include the impact and main gap.')

    sections = [i for i, line in enumerate(lines[6:], 6) if line.startswith(('# ', '## '))]
    if [lines[i] for i in sections] != ['## Findings and checks', '## Evidence and limits']:
        raise ValueError('Keep both detail sections in template order.')
    details, evidence = sections
    words = ' '.join(lines[:details]).split()
    if sum(any(char.isalnum() for char in word) for word in words) > 80:
        raise ValueError('Keep the opening through the actions to 80 words or fewer.')
    actions = lines[6:details]
    if actions != ['No action proposed.']:
        if not 1 <= len(actions) <= 3:
            raise ValueError('Give up to three actions or write "No action proposed."')
        for line in actions:
            owner, _, action = line[2:].partition(' — ')
            if not line.startswith('- ') or not owner.strip() or not action.strip():
                raise ValueError('Give each action as "- Owner — Action".')

    if not any(not line.startswith('#') for line in lines[details + 1:evidence]):
        raise ValueError('Give findings and checks or a scoped statement of no findings.')
    statuses = ('Checked', 'Partial', 'Blocked', 'Not checked', 'Not applicable')
    for index, source in enumerate(('Source control', 'Infrastructure', 'Issue tracking'), evidence + 1):
        line = lines[index] if index < len(lines) else ''
        prefix = f'- {source} · '
        status, _, reason = line.removeprefix(prefix).partition(' — ')
        if not line.startswith(prefix) or status not in statuses or not reason.strip():
            raise ValueError(f'Give {source} coverage, status and reason in template order.')


def validate_review(reply, digest, planned):
    """Check the record. The lead must still verify independence and substance."""
    lines = [line.strip() for line in reply.splitlines() if line.strip()]
    if len(lines) != 4 + len(planned) or lines[0] != f'Report {digest}' or '{{' in reply or '}}' in reply:
        raise ValueError('Expected this report fingerprint and three independent review results.')
    for line, check in zip(lines[1:], ('Evidence', 'ASD-STE100', 'Cognitive load')):
        if not line.startswith(f'{check} — Pass — '):
            raise ValueError(f'{check} needs an independent pass with a reason.')
    verified = {key for key, reason in records(reply, 'Verified', 2)}
    if verified != planned:
        raise ValueError('Require independent evidence for every planned check, including controls that failed.')


def render(report):
    """Keep unsupported syntax literal. Only the template can introduce markup."""
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             '<meta http-equiv="Content-Security-Policy" '
             'content="default-src \'none\'; style-src \'unsafe-inline\'">',
             f'<title>Security audit</title><style>{STYLE}</style></head>',
             '<body><main><header>Private · Security audit</header>']
    in_list = False
    for raw in report.splitlines():
        line = html.escape(raw.strip())
        if line.startswith('- '):
            if not in_list:
                parts.append('<ul>')
                in_list = True
            parts.append(f'<li>{line[2:]}</li>')
            continue
        if in_list:
            parts.append('</ul>')
            in_list = False
        if line:
            prefix, _, title = line.partition(' ')
            if prefix in ('#', '##', '###') and title:
                level = len(prefix)
                parts.append(f'<h{level}>{title}</h{level}>')
            else:
                parts.append(f'<p>{line}</p>')
    if in_list:
        parts.append('</ul>')
    parts.append('</main></body></html>')
    return '\n'.join(parts).encode('utf-8')


def read_file(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Expected a regular file.')
    with path.open('rb') as stream:
        data = stream.read(4_000_001)
    if not data.strip() or len(data) > 4_000_000:
        raise ValueError('Expected a non-empty file of at most 4 MB.')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--check', help='Compare with the fingerprint sent for independent review.')
    parser.add_argument('--review', type=Path, help='Independent review reply for --check.')
    args = parser.parse_args()
    if (args.check is None) != (args.review is None):
        parser.error('Use --check and --review together for the final check.')
    if args.folder.is_symlink() or not args.folder.is_dir():
        parser.error('Use a private version directory.')
    try:
        files = [read_file(args.folder / name) for name in ('scope.md', 'evidence.md', 'report.md')]
        report = files[-1].decode('utf-8')
        progress, planned = assessment(files[0].decode('utf-8'), files[1].decode('utf-8'))
        validate_report(report, progress)
        output = args.folder / 'report.html'
        if args.check is None:
            page = render(report)
            if len(page) > 4_000_000:
                parser.error('Report exceeds 4 MB. Shorten it before checking.')
            with output.open('xb') as stream:
                stream.write(page)
        files.append(read_file(output))
        digest = hashlib.sha256(b''.join(hashlib.sha256(data).digest() for data in files)).hexdigest()
        if args.check is not None:
            if args.check != digest:
                parser.error('Review files changed. Check a new version independently.')
            validate_review(read_file(args.review).decode('utf-8'), digest, planned)
    except FileExistsError:
        parser.error('Report already exists. Use --check with --review or a fresh version directory.')
    except (OSError, UnicodeError):
        parser.error('Check private folder access and non-empty regular files up to 4 MB. Use UTF-8.')
    except ValueError as error:
        parser.error(str(error))
    print(digest)


if __name__ == '__main__':
    main()
