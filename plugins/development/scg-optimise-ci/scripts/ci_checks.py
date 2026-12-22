#!/usr/bin/env python3
"""Run a repository's checks side by side in equal parts, and prove that every one of them ran and passed.

  ci_checks.py plan --setup 40                           the wait and machine time for each number of parts
  ci_checks.py run  --part 1 --of 12 --results results   on each machine
  ci_checks.py gate --results results                    once, after all the parts

Works with any language and any CI. Needs Python 3.9 or later and Git. A check is one test file, or one
command. Every machine works out the same split from the commit, so no planning job runs first and only
the results pass between machines. Parts may count from 0 or from 1. The settings are in ci-checks.json:
references/split.md explains them.
"""
import argparse
import collections
import concurrent.futures
import contextlib
import functools
import hashlib
import itertools
import json
import os
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree

GLOB = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
GOOD = {"run", "completed", "passed", "pass", "ok", "success", "succeeded"}  # what runners call a test that passed


def git(*args):
    done = subprocess.run(["git", *args], capture_output=True)
    if done.returncode:
        raise SystemExit(f"git {args[0]} failed: {done.stderr.decode()[:200]}")
    return done.stdout


def state():
    """The commit, then what differs from it, and the new files that Git does not ignore."""
    return os.fsdecode(git("rev-parse", "HEAD") + git("status", "--porcelain", "--untracked-files=normal")).splitlines()


def place(path, folder="."):
    """This path from the top folder, as Git writes it."""
    where, name = os.path.split(os.path.join(folder, path))
    with contextlib.suppress(ValueError):  # Windows: this place is on another drive
        path = os.path.relpath(os.path.join(os.path.realpath(where), name), os.path.realpath("."))
    return path.replace(os.sep, "/")


def seen_from(folder, file):
    """The file as a command in this folder needs it. A name that starts with - must not look like an option."""
    path = os.path.relpath(os.path.join(os.path.realpath("."), file), os.path.realpath(folder)).replace(os.sep, "/")
    return f"./{path}" if path.startswith("-") else path


def writes_report(suite):
    return "{report}" in "".join(suite["run"])


def shown(problems):
    return [*problems[:50], *([f"and {len(problems) - 50} more"] if len(problems) > 50 else [])]


def match(paths, patterns):
    """The paths that fit the patterns. A pattern that starts with ! takes paths away again."""
    found = {}
    for pattern in [patterns] if isinstance(patterns, str) else patterns:
        bits = re.split(r"(\*\*/|\*\*|\*|\?)", pattern.lstrip("!"))
        rule = re.compile("".join(GLOB.get(bit, re.escape(bit)) for bit in bits), re.DOTALL)
        for path in filter(rule.fullmatch, paths):
            found[path] = not pattern.startswith("!")
    return sorted(path for path, wanted in found.items() if wanted)


class Checks:
    """Every check in the commit, and the seconds that each one needs."""

    def __init__(self, args):
        if not os.path.exists(".git"):
            raise SystemExit("Run this from the top folder of the repository")
        text, tree = pathlib.Path(args.config).read_bytes(), git("ls-tree", "-r", "-z", "HEAD")
        self.id = hashlib.sha256(git("rev-parse", "HEAD") + text).hexdigest()  # the commit and these settings
        self.paths = {row.partition("\t")[2]: None for row in os.fsdecode(tree).split("\0") if row}
        self.same_name = collections.defaultdict(list)
        for path in self.paths:
            self.same_name[path.rpartition("/")[2]].append(path)
        self.config = json.loads(text)
        self.settings = {**os.environ, **self.config.get("set", {})}
        self.suites = {suite["name"]: suite for suite in self.config["suites"]}
        self.times_file = pathlib.Path(args.config).with_name("ci-times.json")
        known = json.loads(self.times_file.read_text()) if self.times_file.exists() else {}
        odd = set(self.config) - {"tests", "set", "needs", "suites", "notes"}
        for suite in self.config["suites"]:
            odd |= set(suite) - {"name", "in", "files", "needs", "run", "each", "jobs", "skips", "notes"}
        unique = len(self.suites) == len(self.config["suites"]) > 0 and not set(":,") & set("".join(self.suites))
        if odd or "tests" not in self.config or not unique:
            raise SystemExit(f"Set tests, give each suite its own name (no : or ,) and correct settings: {sorted(odd)}")
        every = {f"{name}:{file}": (name, file) for name, suite in self.suites.items()
                 for file in (match(self.paths, suite["files"]) if "files" in suite else [""])}
        empty = set(self.suites) - {name for name, _ in every.values()}
        stray = set(match(self.paths, self.config["tests"])) - {file for _, file in every.values()}
        if empty or stray:
            raise SystemExit("\n".join([f"Suites without a file: {sorted(empty)}. Test files in no suite: {len(stray)}",
                                        *shown(sorted(stray))]))
        wanted = set(self.suites) if args.suites is None else set(args.suites.split(","))
        if not wanted <= set(self.suites):
            raise SystemExit(f"There is no such suite: {sorted(wanted - set(self.suites))}")
        self.all = {check: about for check, about in every.items() if about[0] in wanted}
        self.left_out = sorted(set(self.suites) - wanted)
        self.files = {file for _, file in every.values()}
        self.times = {check: seconds for check, seconds in known.get("seconds", {}).items() if check in every}
        speed = known.get("speed", {})
        self.speed = {name: speed.get(name, suite.get("jobs", 1)) for name, suite in self.suites.items()}
        usual = statistics.median(self.times.values()) if self.times else 1
        # Whole milliseconds, so that every machine works out exactly the same split. A suite that works on four
        # files at once has a speed of 4: each of its checks then adds only a quarter of its own time to the wait.
        self.alone = {check: max(1, round(1000 * self.times.get(check, usual))) for check in self.all}
        self.cost = {check: max(1, round(self.alone[check] / self.speed[self.all[check][0]])) for check in self.all}

    def split(self, count, costs):
        """Put each long check where it adds no time, or else in the part that stays shortest. Then add the short ones
        in order: neighbours often share code. A suite never needs less time than its longest check in that part."""
        fair = sum(costs.values()) // count
        parts = [{"time": 0, "checks": [], "suites": {}} for _ in range(count)]

        def add(part, check):
            longest, total = part["suites"].get(self.all[check][0], (0, 0))
            new = max(longest, self.alone[check]), total + costs[check]
            return part["time"] - max(longest, total) + max(new), new

        part = parts[0]
        for check in sorted(costs, key=lambda check: max(self.alone[check], fair // 10), reverse=True):
            if self.alone[check] > fair // 10 or add(part, check)[0] > fair + costs[check] // 2:
                part = min(parts, key=lambda part: (add(part, check)[0] > part["time"], add(part, check)[0]))
            part["time"], part["suites"][self.all[check][0]] = add(part, check)
            part["checks"].append(check)
        return parts


def plan(checks, args):
    """Compare numbers of parts. More than one part needs a second machine start, for the gate."""
    if not checks.times:
        raise SystemExit("No check has a measured time yet. Save the times first: run, and then gate --learn")
    longest, rows = max(checks.alone, key=checks.alone.get), []
    for count in range(1, min(len(checks.all), 128) + 1):
        times, starts = [part["time"] / 1000 for part in checks.split(count, checks.cost)], 1 if count == 1 else 2
        rows.append((count, max(times), starts * args.setup + max(times),
                     (count + starts - 1) * args.setup + sum(times)))
        if max(times) <= checks.alone[longest] / 1000:
            break
    shortest = min(row[2] for row in rows)
    count, _, wait, machine = next(row for row in rows if row[2] <= 1.1 * shortest)
    print("parts  longest part      wait  machine time   (seconds)")
    for at, row in enumerate(rows):
        if at < 3 or row[2] < min(fewer[2] for fewer in rows[:at]):
            print("{:5}{:14.0f}{:10.0f}{:14.0f}".format(*row))
    print(f"Use {count} parts, the fewest within 10% of the shortest wait. That is {wait / rows[0][2]:.0%} of the wait "
          f"of one part, for {machine / rows[0][3]:.1f} times its machine time." if count > 1 else
          "Keep one part. A split does not pay.")
    print(f"No part can be shorter than the longest of the {len(checks.all)} checks, "
          f"{checks.alone[longest] / 1000:.0f} s: {longest}")
    guessed = len(set(checks.all) - set(checks.times))
    if guessed:
        print(f"{guessed} checks have no measured time yet, and count as typical ones")


def tests_in(reports, checks, folder, files):
    """Count the tests of each file. A name in a report counts only if it can mean no other file."""
    ends = tuple(file.rpartition("/")[2] for file in files if file)
    kinds = {os.path.splitext(file)[1] for file in files}

    @functools.lru_cache(maxsize=None)
    def meant(name):
        name = name.replace(os.sep, "/")
        path = place(name, folder)
        found = [path] if path in checks.paths else [
            other for other in checks.same_name.get(name.rpartition("/")[2], ()) if f"/{other}".endswith(f"/{name}")]
        if len(found) != 1:  # a module, such as tests.test_a.TestCase, from this folder or else from the top folder
            starts = [start + kind for start in itertools.accumulate(name.split("."), "{}/{}".format) for kind in kinds]
            found = ([place(start, folder) for start in starts if place(start, folder) in checks.paths]
                     or [start for start in starts if start in checks.paths])
        return found[0] if len(found) == 1 else None

    count = collections.defaultdict(collections.Counter)
    groups = [group for report in reports for group in ElementTree.parse(report).iter()]
    for group, test in [(group, test) for group in groups for test in group.findall("testcase")]:
        title, inside = test.get("name") or "", " ".join(part.tag for part in test).lower()
        words = f"{test.get('status', '')} {test.get('result', '')}".lower().split()
        end = ("failed" if re.search("fail|error", f"{inside} {words}") else
               "skipped" if re.search("skip|disable", inside) or set(words) - GOOD else "passed")
        if end == "passed" and title.endswith(ends) and place(title, folder) in files:
            continue  # the file itself: with --test, Node reports this for a file without any test
        why = " ".join(part.get("message") or "" for part in test if re.search("skip|fail|error", part.tag))
        why = " ".join(f"{title}: {why}".rstrip(": ").split() if end == "failed" else why.split())[:150]
        names = [test.get("file"), group.get("file"), test.get("classname"), group.get("name")]
        names += [title] if end != "passed" else []  # pytest names a file that was skipped whole here
        owners = list(filter(None, map(meant, filter(None, names))))
        file = next((owner for owner in owners if owner in files), owners[0] if owners else None)
        for owner in (file, ""):  # "" counts the whole report, and None the tests without a known file
            count[owner][end] += 1
            count[owner][end + " why"] = count[owner][end + " why"] or why
            count[owner]["seconds"] += float((test.get("time") or "0").replace(",", ""))
    if not count[""]["failed"] and any(
            re.search("[1-9]", group.get(total) or "") for group in groups for total in ("failures", "errors")):
        count[None]["failed"] = count[""]["failed"] = 1  # the report counts a failure that none of its tests shows
    return count


def start(checks, suite, command, **more):
    """Run a command of this suite, in its folder and with the settings."""
    folder, name = suite.get("in", "."), command[0]
    if os.name == "nt":  # Windows looks for npx.exe only, not for npx.cmd, and ignores this folder and these settings
        found = shutil.which(os.path.join(folder, name) if os.path.dirname(name) else name,
                             path=checks.settings.get("PATH"))
        command = [os.path.abspath(found) if found else name, *command[1:]]
    return subprocess.run(command, cwd=folder, env=checks.settings, stdin=subprocess.DEVNULL, **more)


def lacks(checks, suite):
    """What this suite needs and this machine does not have, such as Docker or Python 3.12."""
    for what, command in {**checks.config.get("needs", {}), **suite.get("needs", {})}.items():
        try:
            start(checks, suite, command, capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            return what
    return None


def execute(checks, suite, files):
    """Run one command for these files. For each check: what is wrong, tests skipped, tests passed, and seconds."""
    folder, name, alone = suite.get("in", "."), suite["name"], suite.get("each") or files == [""]
    title = f"{name}: {files[0] or 'one command' if len(files) == 1 else f'{len(files)} files'}\n"
    several = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT} if suite.get("jobs", 1) > 1 else {}
    print(f"Started {title}", end="", flush=True)
    with tempfile.TemporaryDirectory() as box:
        report = pathlib.Path(box, "report.xml")  # a new place each time, so that an old report never counts
        command = [word.replace("{report}", str(report)) for word in suite["run"]]
        begin = time.monotonic()
        command += [seen_from(folder, file) for file in files if file]
        try:
            ended = start(checks, suite, command, **several)
            spent, code = time.monotonic() - begin, ended.returncode
            if several:  # commands that run side by side show their text in one piece
                sys.stdout.write(f"\nOutput of {title}{ended.stdout.decode(errors='replace')}")
            reports = report.rglob("*.xml") if report.is_dir() else [report] if report.exists() else []
            count = tests_in(reports, checks, folder, files)
        except (OSError, ElementTree.ParseError) as error:
            wrong = f"its command cannot start, or its report is damaged: {error}"
            return {f"{name}:{file}": [wrong, 0, 0, 0] for file in files}
    # A command for one file may have a report without names, but never one with tests of another test file.
    strange = [owner or "no known file" for owner in count if owner not in (*files, "") and (
        not alone or suite.get("each") and owner in checks.files)]
    count = {file: count["" if alone else file] for file in files}
    failed = any(mine["failed"] for mine in count.values())  # this explains the exit code, so blame no other file
    idle = max(0, spent - sum(mine["seconds"] for mine in count.values())) / len(files)
    done = {}
    for file, mine in count.items():
        wrong = (f"a test failed ({mine['failed why']})" if mine["failed"] else
                 f"its command ended with {code}" if code and not failed else
                 f"its report has a test of {strange[0]}. See each in the guide" if strange else
                 f"none of its tests ran ({mine['skipped why'] or 'it has none'})"
                 if writes_report(suite) and not mine["passed"] else "")
        done[f"{name}:{file}"] = [wrong, mine["skipped"], mine["passed"], round(mine["seconds"] + idle, 3)]
    return done


def run(checks, args):
    before = state()
    hidden = [os.fsdecode(row) for row in git("ls-files", "-v").splitlines() if row[:2] != b"H "]  # Git skips these
    differs = [*before[1:], *hidden, *([] if place(args.config) in checks.paths else [args.config])]
    note = ("The gate will not accept this run. These differ from the commit, and new files among them do not run: "
            f"{differs[:5]}\n") if differs else ""
    print(note, end="", flush=True)
    result = pathlib.Path(args.results, f"{args.part}-{time.time_ns()}.json")  # a repeat never replaces a failure
    part, done, speed, lack = checks.split(args.of, checks.cost)[args.part % args.of]["checks"], {}, {}, {}

    def save():
        known = {"id": "" if differs else checks.id, "checks": done, "speed": speed, "lacks": lack}
        result.parent.mkdir(parents=True, exist_ok=True)
        draft = result.with_suffix(".draft")
        draft.write_text(json.dumps(known))
        draft.replace(result)

    for name, suite in checks.suites.items():
        mine, jobs = [check for check in part if checks.all[check][0] == name], suite.get("jobs", 1)
        what = lacks(checks, suite) if mine else None
        if what is not None or not mine:
            lack.update(dict.fromkeys(mine, what))
            continue
        begin, batches = time.monotonic(), [{"checks": [check]} for check in mine]
        if writes_report(suite) and not suite.get("each"):  # one command can take many files
            batches = checks.split(jobs, {check: checks.alone[check] for check in mine})
        files = [[checks.all[check][1] for check in batch["checks"]] for batch in batches if batch["checks"]]
        # Windows allows about 32,000 characters in one command.
        files = [batch[at:at + 250] for batch in files for at in range(0, len(batch), 250)]
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            for states in pool.map(functools.partial(execute, checks, suite), files):
                done.update(states)
        speed[name] = max(1, round(sum(done[check][3] for check in mine) / (time.monotonic() - begin), 2))
        new = [] if differs else sorted(set(state()) ^ set(before))
        if new:  # what follows would test other code
            wrong = f"the commit, or a file that Git does not ignore, changed while its suite ran: {new[:3]}"
            done.update(dict.fromkeys(mine, [wrong, 0, 0, 0]))
            break
        if any(state[0] for state in done.values()):
            save()  # if this machine stops later, these failures still count
    save()
    wrong = [f"FAILED {check}: {state[0]}" for check, state in done.items() if state[0]]
    wrong += [f"DID NOT RUN {check}: this machine does not have {what}" for check, what in lack.items()]
    passed = sum(not state[0] for state in done.values())
    print("\n".join(["", *shown(wrong), f"Part {args.part}: {passed} of {len(part)} checks passed"]))
    print(note, end="")
    return passed == len(part)


def gate(checks, args):
    """Every check needs its own pass from this exact code and these settings. A failure stays a failure."""
    found, speed, lack, passes, drafts = {}, {}, {}, set(), 0
    for path in pathlib.Path(args.results).rglob("[0-9]*.json"):
        try:
            result = json.loads(path.read_text())
        except ValueError:
            raise SystemExit(f"{path} is not a complete result") from None
        drafts += isinstance(result, dict) and result.get("id") == ""
        if isinstance(result, dict) and result.get("id") == checks.id:
            speed.update({name: max(fast, speed.get(name, 1)) for name, fast in result["speed"].items()})
            lack.update(result["lacks"])
            for check in set(result["checks"]) & set(checks.all):
                now = result["checks"][check]
                found[check] = max(now, found.get(check, now))  # a failure first, then the most skips
                passes |= set() if now[0] else {check}
    problems = [f"{check}: {found[check][0]}" + (". It passed in another run of this commit" if check in passes else "")
                for check in checks.all if check in found and found[check][0]]
    missing = collections.defaultdict(list)
    for check in checks.all:
        if check not in found:
            missing[lack.get(check, "")].append(check)
    problems += [f"{len(names)} checks {f'need {what}, which no machine had' if what else 'have no result'}, "
                 f"such as {', '.join(names[:3])}" for what, names in missing.items()]
    if missing and drafts:
        problems.append("Some results are from files or settings that are not committed. Commit them, and run again")
    for name, suite in checks.suites.items():
        if name in checks.left_out:
            continue
        mine = [state for check, state in found.items() if checks.all[check][0] == name]
        skipped, passed = sum(state[1] for state in mine), sum(state[2] for state in mine)
        tests = f"{passed} tests passed, {skipped} skipped" if writes_report(suite) else "no report, only an exit code"
        print(f"{name}: {len(mine)} checks, {tests}")
        if skipped > suite.get("skips", 0):
            problems.append(f"{name} skipped {skipped} tests. Its settings allow {suite.get('skips', 0)}")
    skipped, passed = sum(state[1] for state in found.values()), sum(state[2] for state in found.values())
    print("\n".join(["NOT PROVEN", *shown(problems)]) if problems else
          f"All {len(checks.all)} checks passed. Tests counted: {passed} passed, {skipped} skipped")
    if checks.left_out:
        print(f"Suites left out on request: {', '.join(checks.left_out)}")
    new = {check: state[3] for check, state in found.items() if not state[0]}
    if args.learn and new:
        both = {"seconds": {**checks.times, **new}, "speed": {**checks.speed, **speed}}
        checks.times_file.write_text(json.dumps(both, indent=1, sort_keys=True) + "\n")
        print(f"Saved the times of {len(new)} checks in {checks.times_file}")
    return not problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    for name, action in (("plan", plan), ("run", run), ("gate", gate)):
        each = actions.add_parser(name)
        each.set_defaults(action=action)
        each.add_argument("--config", default="ci-checks.json")
        each.add_argument("--suites", help="only these suites, separated by commas. Give run and gate the same list")
        if name != "plan":
            each.add_argument("--results", required=True, help="a folder that Git ignores, or outside the repository")
    actions.choices["plan"].add_argument("--setup", type=float, required=True, help="seconds before its first check")
    actions.choices["run"].add_argument("--part", type=int, required=True)
    actions.choices["run"].add_argument("--of", type=int, required=True)
    actions.choices["gate"].add_argument("--learn", action="store_true", help="save the times for the next split")
    args = parser.parse_args()
    if args.action is run and not 0 <= args.part <= args.of > 0:
        raise SystemExit("The part number is larger than the number of parts")
    sys.exit(args.action(Checks(args), args) is False)


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")  # a Windows log cannot hold every character
    main()
