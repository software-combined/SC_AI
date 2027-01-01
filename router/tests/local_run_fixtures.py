"""A small repository, a stand-in for GitHub and the real command, for the tests of the local run."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from tests.loading import ROOT

SCRIPT = ROOT.parent / 'plugins/development/scg-optimise-ci/scripts/ci_local.py'
# Answers like the real command, from a real Git repository. Anything else that it is asked to do is an error.
GH = '''import json, pathlib, subprocess, sys
hub, words = pathlib.Path(sys.argv[1]), sys.argv[2:]
def git(*args):
    done = subprocess.run(["git", "--git-dir", hub / "code.git", *args], capture_output=True, encoding="utf-8")
    return done.stdout if done.returncode == 0 else sys.exit("gh: Not Found (HTTP 404)")
def pull(number):
    row = json.loads((hub / "pulls.json").read_text())[number]
    return {**row, "number": int(number), "headRefOid": git("rev-parse", "refs/heads/" + row.pop("from")).strip()}
sent = hub / "sent.json"
rows = json.loads(sent.read_text())
path = next((word for word in words if word.startswith("repos/o/n/")), "")[10:]
if words[:2] == ["repo", "view"]:
    print(json.dumps({"nameWithOwner": "o/n", "url": "https://git.invalid/o/n", "defaultBranchRef": {"name": "main"}}))
elif words[:2] == ["pr", "view"]:
    print(json.dumps(pull(words[2])))
elif words[:2] == ["pr", "list"]:
    print(json.dumps([pull("7")]))
elif path.startswith("git/ref/heads/"):
    print(git("rev-parse", "refs/heads/" + path[14:]))
elif path.startswith("compare/"):
    print(git("merge-base", *path[8:].split("...")))
elif path.startswith("contents/"):
    name, ref = path[9:].split("?ref=")
    print(git("show", ref + ":" + name))
elif path.startswith("commits/"):
    newest = {row["context"]: row for row in rows if row["commit"] == path[8:48]}
    print(json.dumps({"statuses": list(newest.values())}))
elif path.startswith("statuses/") and "POST" in words:
    mode = (hub / "mode").read_text()
    row = dict(word.split("=", 1) for word in words if word.startswith(("state=", "context=", "description=")))
    if mode != "lost":
        sent.write_text(json.dumps([*rows, {**row, "commit": path[9:]}]))
    (hub / "tries").open("a").write("x")
    exec((hub / "posting.py").read_text())
    sys.exit("gh: HTTP 502" if mode else 0)
else:
    sys.exit(f"gh: the tool must not ask for {words}")
'''
# Like most tests, it leaves a file in its temporary folder.
ACT = ('import os, pathlib, tempfile\nhub = pathlib.Path(os.environ["HUB"])\ntempfile.mkstemp()\n'
       'exec((hub / "act.py").read_text())\n')
PULL = {'from': 'work', 'title': 'A change', 'state': 'OPEN', 'isDraft': False, 'isCrossRepository': False,
        'baseRefName': 'main', 'mergeable': 'MERGEABLE'}


class LocalRunCase(unittest.TestCase):
    def setUp(self):
        self.hub = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for name in ('home', 'bin', 'tmp'):
            (self.hub / name).mkdir()
        (self.hub / 'gh.py').write_text(GH)
        gh = self.hub / 'bin/gh'
        gh.write_text(f'#!/bin/sh\nexec "{sys.executable}" -I -S "{self.hub}/gh.py" "{self.hub}" "$@"\n')
        gh.chmod(0o755)
        (self.hub / 'gitconfig').write_text(
            f'[url "{self.hub}/code.git"]\n\tinsteadOf = https://git.invalid/o/n.git\n'
            '[user]\n\tname = x\n\temail = x@example.invalid\n[init]\n\tdefaultBranch = main\n')
        self.env = {'PATH': f'{self.hub}/bin{os.pathsep}{os.environ["PATH"]}', 'HOME': str(self.hub / 'home'),
                    'TMPDIR': str(self.hub / 'tmp'),
                    'GIT_CONFIG_GLOBAL': str(self.hub / 'gitconfig'), 'GIT_CONFIG_NOSYSTEM': '1',
                    'HUB': str(self.hub), 'GH_TOKEN': 'made-up', 'AWS_SECRET_ACCESS_KEY': 'made-up'}
        for name, text in {'sent.json': '[]', 'mode': '', 'posting.py': '', 'tries': ''}.items():
            (self.hub / name).write_text(text)
        self.git('init', '-q', '--bare', str(self.hub / 'code.git'), at=self.hub)
        self.git('init', '-q', str(self.hub / 'clone'), at=self.hub)
        self.settings = {'branch': 'main', 'check': 'local tests', 'run': [sys.executable, 'act.py'], 'keep': ['HUB']}
        self.save('main', {'ci-local.json': json.dumps(self.settings), 'act.py': ACT})
        self.head = self.save('work', {'code.txt': 'new'})
        self.pull()
        self.act('')
        self.tool('on')

    def tearDown(self):
        self.assertEqual(self.left(), [], 'however a run ends, nothing of it stays in the temporary folder')

    def left(self):
        return list((self.hub / 'tmp').iterdir())

    def git(self, *args, at=None):
        return subprocess.run(['git', *args], cwd=at or self.hub / 'clone', env=self.env, check=True,
                              capture_output=True, encoding='utf-8').stdout.strip()

    def save(self, branch, files):
        """Add a commit with these files to the newest one, push it as this branch, and return it."""
        self.git('checkout', '-q', '-B', branch)
        for name, text in files.items():
            (self.hub / 'clone' / name).write_text(text)
        self.git('add', '-A')
        self.git('commit', '-q', '--allow-empty', '-m', 'x')
        self.git('push', '-q', '-f', str(self.hub / 'code.git'), branch)
        return self.git('rev-parse', 'HEAD')

    def pull(self, **changes):
        (self.hub / 'pulls.json').write_text(json.dumps({'7': {**PULL, **changes}}))

    def act(self, text):
        """What the test command does. It also counts how often it ran."""
        (self.hub / 'act.py').write_text(f'(hub / "ran").open("a").write("x")\n{text}\n')

    def start(self, *words):
        return subprocess.Popen([sys.executable, '-B', SCRIPT, *map(str, words)], cwd=self.hub / 'clone', env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8',
                                start_new_session=True)

    def tool(self, *words):
        process = self.start(*words)
        text = process.communicate(timeout=60)[0]
        return process.returncode, text

    def refused(self, reason, *words):
        code, text = self.tool(*(words or ('run', 7, self.head)))
        self.assertEqual(code, 2, text)
        self.assertRegex(text.splitlines()[-1], rf'{reason}.*: \S.*', 'the last line says what to do next')
        return text

    def sent(self):
        return [(row['commit'], row['state']) for row in json.loads((self.hub / 'sent.json').read_text())]

    def ran(self):
        return len((self.hub / 'ran').read_text()) if (self.hub / 'ran').exists() else 0

    def until(self, name):
        end = time.monotonic() + 30
        while not (self.hub / name).exists():
            self.assertLess(time.monotonic(), end, f'{name} never came')
            time.sleep(0.02)

    def worker(self):
        """The process that does the newest run."""
        newest = max((self.hub / 'home/.local/state/ci-local').glob('[0-9]*.json')).stem
        return int(subprocess.check_output(['pgrep', '-f', f'ci_local.py work {newest}']))
