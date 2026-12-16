"""Render the lead's plain Markdown offline and check the exact review files."""
import argparse
import hashlib
import html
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
    args = parser.parse_args()
    if args.folder.is_symlink() or not args.folder.is_dir():
        parser.error('Use a private version directory.')
    try:
        files = [read_file(args.folder / name) for name in ('scope.md', 'evidence.md', 'report.md')]
        output = args.folder / 'report.html'
        if args.check is None:
            page = render(files[-1].decode('utf-8'))
            if len(page) > 4_000_000:
                parser.error('Report exceeds 4 MB. Shorten it before checking.')
            with output.open('xb') as stream:
                stream.write(page)
        files.append(read_file(output))
    except FileExistsError:
        parser.error('Report already exists. Use --check or a fresh version directory.')
    except (OSError, ValueError):
        parser.error('Check private folder access and non-empty regular files up to 4 MB. Use UTF-8.')
    digest = hashlib.sha256(b''.join(hashlib.sha256(data).digest() for data in files)).hexdigest()
    if args.check is not None and args.check != digest:
        parser.error('Review files changed. Check a new version independently.')
    print(digest)


if __name__ == '__main__':
    main()
