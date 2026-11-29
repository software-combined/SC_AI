"""Count lines added and removed per week and per author for the delivery velocity audit.

Usage:  python3 -I code_stats.py <clone> --since YYYY-MM-DD --until YYYY-MM-DD --tz <zone>
                                 [--branch <ref>]... [--exclude <glob>]... [--credit FILE]
                                 [--skip-commit <sha>]... [--large LINES] [--out code-<owner>-<repo>.json]

Reads commit history only and prints JSON, or writes it as UTF-8 to the --out file. --since is the Monday the window
starts; --until is the first day after it. --tz is the team's time zone as a
name, such as Australia/Sydney. Weeks start on Monday in that zone and a commit
belongs to the week of its commit date. Only commits reachable from the named
branches count, each once. Merge commits, robot commits, binary files,
lockfiles, vendored folders and generated files are left out and reported
apart. A commit that repeats an earlier commit's exact change, as a rebase
merge or a cherry-pick does, is left out by its patch ID. --skip-commit leaves
out one commit by its full ID, for a squash merge that repeats work already
counted on another branch: its patch differs, so it must be named. --credit names a JSON
file of {full commit ID: person name}: those commits go to that person, for a
squash merge whose commit author did not write the change. Authors that share
an email or a name are joined into one person. A commit that changes --large
lines or more (default 5000) is still counted, and listed so a reader can
discount it. The clone must hold full history: a shallow clone that cuts
history inside the window stops the run, because git would report every file
at the cut as new. It runs git with no network access, no external diff
program and no repository hook. Python 3.9 or later, standard library only. Time zone names need time zone
data: a Python with no system zone data, as on many Windows hosts, needs the 'tzdata' package.
"""
import argparse
import datetime
import fnmatch
import json
import os
import pathlib
import re
import subprocess
import sys

ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="none")
SAFE = ["-c", "core.fsmonitor=false", "-c", "protocol.allow=never", "-c", "core.quotePath=false",
        "-c", "log.showSignature=false", "-c", "log.showRoot=true"]
MARK = "\x01"
SAFE_REF = re.compile(r"[A-Za-z0-9._/-]+")
FULL_ID = re.compile(r"[0-9a-f]{40}([0-9a-f]{24})?")
LOCKFILE = re.compile(r"(^|/)(package-lock\.json|npm-shrinkwrap\.json|go\.sum|gradle\.lockfile|[^/]*-lock\.[^/]*|[^/]*\.lockb?)$", re.I)
VENDORED = re.compile(r"(^|/)(node_modules|vendor|third[-_]party|bower_components|Pods)/", re.I)
GENERATED = re.compile(r"(^|/)(dist|coverage|__snapshots__|obj|target|\.next)/"
                       r"|\.min\.(js|css)$|\.map$|\.snap$|\.generated\.|\.gen\.|\.g\.cs$|\.designer\.cs$|\.pb\.go$|_pb2(_grpc)?\.py$", re.I)
RULES = (("lockfile", LOCKFILE), ("vendored", VENDORED), ("generated", GENERATED))
# Matched against "<name> <email>". Jenkins counts only as the whole name or the whole mailbox: it is also a surname.
BOT = re.compile(r"\[bot\]|dependabot|renovate|github-actions|build service|gitlab-bot|(project|group)_?\d+_bot"
                 r"|^jenkins \S*$| jenkins@", re.I)
# A placeholder name says nothing about who the author is, so it never joins two identities.
GENERIC = {"root", "your name", "unknown", "user", "admin", "administrator", "none", "developer"}
NOREPLY = re.compile(r"^\d+\+(?=[^@]+@users\.noreply\.github\.com$)")
RENAME = re.compile(r"\{[^{}]* => ([^{}]*)\}")


def fail(message):
    print("code_stats: " + message, file=sys.stderr)
    sys.exit(2)


def find_git():
    """Git from an absolute PATH folder only, never a program in the current or audited folder."""
    names = ("git.exe", "git") if os.name == "nt" else ("git",)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        if not os.path.isabs(folder):
            continue
        for name in names:
            path = os.path.join(folder, name)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    fail("git was not found in an absolute PATH folder.")


def zone(text):
    """A named zone only: a fixed offset such as +10:00 puts commits in the wrong week across daylight saving."""
    try:
        import zoneinfo
        if "/" not in str(text) and text != "UTC":  # 'EST' and '+10:00' are fixed offsets; 'UTC' has no daylight saving
            raise ValueError
        return zoneinfo.ZoneInfo(text)
    except Exception:  # an offset, an unknown name, or a host with no time zone data
        fail(f"time zone '{text}' is not usable here. Use a zone name such as Australia/Sydney. "
             "On a host with no time zone data, install the Python package 'tzdata' for all users, from an "
             "administrator shell: a copy in the user's own folder is not seen when Python runs with -I.")


def day(text):
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        fail(f"'{text}' is not a date. Use YYYY-MM-DD.")


def full_id(text, what):
    text = str(text).strip().lower()
    if not FULL_ID.fullmatch(text):
        fail(f"{what} '{text}' must be a full commit ID: a short one can match the wrong commit.")
    return text


def new_path(path):
    """The path after a rename: 'src/{old => new}/a.py' and 'old.py => new.py' both give the new name."""
    if " => " not in path:
        return path
    return RENAME.sub(r"\1", path).replace("//", "/") if "{" in path else path.split(" => ", 1)[1]


def excluded(path, globs):
    for name, rule in RULES:
        if rule.search(path):
            return name
    return "custom" if any(fnmatch.fnmatch(path, glob) for glob in globs) else None


class People:
    """Join author identities that share an email or a name."""

    def __init__(self):
        self.parent, self.seen = {}, {}

    def find(self, key):
        while self.parent.setdefault(key, key) != key:
            key = self.parent[key]
        return key

    def add(self, name, email):
        email = NOREPLY.sub("", email.strip().lower())
        plain = " ".join(name.lower().split())
        keys = ["e:" + email] if email else []
        if plain and (plain not in GENERIC or not email):
            keys.insert(0, "n:" + plain)
        keys = keys or ["n:unknown"]
        for other in keys[1:]:
            self.parent[self.find(other)] = self.find(keys[0])
        self.seen.setdefault(keys[0], []).append((name.strip(), email))
        return keys[0]

    def groups(self):
        """One id per person, in a stable order: {root key: (id, names, emails)}."""
        merged = {}
        for key, pairs in self.seen.items():
            names, emails = merged.setdefault(self.find(key), (set(), set()))
            names.update(name for name, _ in pairs if name)
            emails.update(email for _, email in pairs if email)
        ordered = sorted(merged.items(), key=lambda item: sorted(item[1][0]) + sorted(item[1][1]))
        return {root: (f"a{number}", sorted(names), sorted(emails))
                for number, (root, (names, emails)) in enumerate(ordered, 1)}


def git_bytes(git, repo, *args, feed=None):
    done = subprocess.run([git, *SAFE, "-C", repo, *args], capture_output=True, env=ENV, input=feed)
    if done.returncode != 0:
        fail(f"git {args[0]} failed: " + done.stderr.decode("utf-8", "replace").strip()[:300])
    return done.stdout


def git_text(git, repo, *args, feed=None):
    return git_bytes(git, repo, *args, feed=None if feed is None else feed.encode()).decode("utf-8", "replace")


def cut_commits(git, repo):
    """Commits where a shallow clone cuts history. Git shows each as if it added every file."""
    path = os.path.join(git_text(git, repo, "rev-parse", "--absolute-git-dir").strip(), "shallow")
    if not os.path.isfile(path):
        return set()
    with open(path, encoding="utf-8") as handle:
        return set(handle.read().split())


def select(git, args, since, until, tz, left_out):
    """The commits to count. Git lists every commit on the branches and the dates are compared here:
    git's own --since stops at the first older commit, so it drops newer commits behind one with an early date."""
    credit = {}
    if args.credit:
        try:
            with open(args.credit, encoding="utf-8") as handle:
                credit = {full_id(key, "--credit key"): str(value) for key, value in json.load(handle).items()}
        except (OSError, ValueError, AttributeError) as error:
            fail(f"cannot read the --credit file: {error}")
    skip = {full_id(commit, "--skip-commit") for commit in args.skip_commit}
    cut = cut_commits(git, args.repo)
    people, commits, known = People(), {}, set()
    log = git_text(git, args.repo, "log", "--format=%H%x09%P%x09%ct%x09%aN%x09%aE%x09%s", *args.branch, "--")
    for line in filter(None, log.splitlines()):
        sha, parents, stamp, name, email, subject = (line.split("\t", 5) + [""] * 5)[:6]
        known.add(sha)
        when = datetime.datetime.fromtimestamp(int(stamp), tz)
        if len(parents.split()) > 1 or not since <= when < until:  # no merge commits
            continue
        if sha in cut:
            fail(f"the clone is shallow and cuts history at commit {sha[:10]}, inside the window. "
                 "Git would count every file in it as new. Use a full clone.")
        if sha in skip:
            left_out["skippedCommits"] += 1
            continue
        if sha in credit:
            name, email = credit[sha], ""
        elif BOT.search(name + " " + email):  # a robot's commits are counted apart and never join a person
            left_out["botCommits"] += 1
            continue
        commits[sha] = {"commit": sha[:10], "who": people.add(name, email), "added": 0, "removed": 0,
                        "week": (when.date() - datetime.timedelta(days=when.weekday())).isoformat(),
                        "subject": subject[:120], "at": int(stamp)}
    unknown = sorted((set(credit) | skip) - known)
    if unknown:  # a mistyped ID would otherwise leave the copy in, or the credit with the wrong person
        fail("these --credit or --skip-commit IDs are not on the counted branches: " + ", ".join(unknown))
    return people, commits


def drop_copies(git, repo, commits, left_out):
    """Leave out later copies of a commit. A rebase merge or a cherry-pick repeats the same change under a new ID,
    so two counted branches would count it twice. Copies share a patch ID; the earliest commit is kept."""
    if not commits:
        return
    # ponytail: holds every patch in the window in memory; stream through a pipe when that grows too large.
    patches = git_bytes(git, repo, "log", "--no-walk=unsorted", "--stdin", "-p", "--no-ext-diff", "--no-textconv",
                        feed=("\n".join(commits) + "\n").encode())
    first = {}
    for line in git_bytes(git, repo, "patch-id", "--stable", feed=patches).decode("ascii", "replace").splitlines():
        patch, sha = line.split()
        if sha in commits:
            kept = first.setdefault(patch, sha)
            if kept != sha:
                older, newer = sorted((kept, sha), key=lambda one: (commits[one]["at"], one))
                first[patch] = older
                del commits[newer]
                left_out["copiedCommits"] += 1


def measure(args):
    tz = zone(args.tz)
    first, end = day(args.since), day(args.until)
    if first.weekday() != 0 or end <= first:
        fail("--since must be a Monday and --until must be a later date.")
    since = datetime.datetime.combine(first, datetime.time(), tz)
    until = datetime.datetime.combine(end, datetime.time(), tz)
    git = find_git()
    left_out = {"files": 0, "added": 0, "removed": 0, "binaryFiles": 0, "botCommits": 0, "skippedCommits": 0,
                "copiedCommits": 0, "filesByRule": {}}
    people, commits = select(git, args, since, until, tz, left_out)
    drop_copies(git, args.repo, commits, left_out)
    # Second pass: line counts for the chosen commits only. An empty list would make git read HEAD.
    diffs = git_text(git, args.repo, "log", "--no-walk=unsorted", "--stdin", "--numstat", "-M", "--no-ext-diff",
                     "--no-textconv", f"--format={MARK}%H", feed="\n".join(commits) + "\n") if commits else ""
    for block in diffs.split(MARK)[1:]:
        sha, *lines = block.splitlines()
        commit = commits[sha.strip()]
        for line in filter(None, lines):
            added, removed, path = (line.split("\t", 2) + ["", ""])[:3]
            if added == "-":
                left_out["binaryFiles"] += 1
                continue
            rule = excluded(new_path(path), args.exclude)
            if rule:
                left_out["files"] += 1
                left_out["added"] += int(added)
                left_out["removed"] += int(removed)
                left_out["filesByRule"][rule] = left_out["filesByRule"].get(rule, 0) + 1
            else:
                commit["added"] += int(added)
                commit["removed"] += int(removed)
    return report(args, people, list(commits.values()), left_out, first, end)


def report(args, people, commits, left_out, first, end):
    groups = people.groups()
    for commit in commits:
        commit["who"] = groups[people.find(commit["who"])][0]
    weeks = {}
    start = first
    while start < end:
        weeks[start.isoformat()] = {"weekStart": start.isoformat(), "commits": 0, "added": 0, "removed": 0, "byAuthor": {}}
        start += datetime.timedelta(days=7)
    for commit in commits:
        week = weeks[commit["week"]]
        person = week["byAuthor"].setdefault(commit["who"], {"commits": 0, "added": 0, "removed": 0})
        for target in (week, person):
            target["commits"] += 1
            target["added"] += commit["added"]
            target["removed"] += commit["removed"]
    large = sorted((c for c in commits if c["added"] + c["removed"] >= args.large), key=lambda c: -(c["added"] + c["removed"]))
    return {
        "branches": args.branch or ["HEAD"], "since": first.isoformat(), "until": end.isoformat(), "timeZone": args.tz,
        "rules": "No merge commits, no robot commits and no later copy of the same patch. Commit date decides the week. "
                 "Left out: binary files, lockfiles, vendored folders, generated files, --exclude globs and "
                 "--skip-commit commits.",
        "leftOut": left_out,
        "authors": [{"id": ident, "names": names, "emails": emails}
                    for ident, names, emails in sorted(groups.values(), key=lambda g: int(g[0][1:]))],
        "weeks": list(weeks.values()),
        "largeCommits": [{"commit": c["commit"], "author": c["who"], "weekStart": c["week"], "added": c["added"],
                          "removed": c["removed"], "subject": c["subject"]} for c in large],
    }


def main():
    parser = argparse.ArgumentParser(description="Lines added and removed per week and per author.")
    parser.add_argument("repo")
    parser.add_argument("--since", required=True)
    parser.add_argument("--until", required=True)
    parser.add_argument("--tz", required=True)
    parser.add_argument("--branch", action="append", default=[])
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--skip-commit", action="append", default=[])
    parser.add_argument("--credit")
    parser.add_argument("--large", type=int, default=5000)
    parser.add_argument("--out", help="write the result to this file as UTF-8 (a PowerShell 5.1 '>' writes UTF-16)")
    args = parser.parse_args()
    for branch in args.branch:  # a branch name comes from the code host, so it is checked before git sees it
        if not SAFE_REF.fullmatch(branch) or branch.startswith("-") or ".." in branch:
            fail(f"branch name {branch!r} is refused. A name may hold letters, digits, '.', '_', '/' and '-' only, "
                 "must not start with '-' and must not hold '..'. Always pass it to the shell in single quotes.")
    text = json.dumps(measure(args), indent=1) + "\n"
    if args.out:
        pathlib.Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
