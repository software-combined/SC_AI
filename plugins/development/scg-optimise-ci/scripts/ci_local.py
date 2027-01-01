#!/usr/bin/env python3
"""Run the tests of a pull request on your own computer, and report the result for that exact commit to GitHub.

  ci_local.py status                   is the tool on, and what runs or ran last
  ci_local.py list                     the open pull requests into the protected branch
  ci_local.py plan 12                  what a run would do. It starts nothing
  ci_local.py run 12 <full commit>     test the commit that you reviewed, report it, and wait for the result
  ci_local.py wait 12 <full commit>    wait for that run again, for example after its terminal closed
  ci_local.py on | off                 the owner's switch. Off also stops a run and its report

Run it in a clone of the repository, on macOS or Linux. It needs Python 3.9 or later, Git, and the command gh, signed
in. It asks no questions. Exit code 0: passed, or shown. Exit code 2: refused, failed or no result, and the last line
says what to do next. The settings are in ci-local.json: references/local.md explains them.
"""
import argparse
import contextlib
import json
import os
import pathlib
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from urllib import parse

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

SETTINGS = "ci-local.json"
STATE = pathlib.Path.home() / ".local/state/ci-local"
FIELDS = "number,title,state,isDraft,isCrossRepository,baseRefName,mergeable,headRefOid"
SIGN_INS = re.compile("GH_|GITHUB_|AWS_|AZURE_|ARM_|GOOGLE_|CLOUDSDK_")
PASSED_ON = {"PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "TZ"}


class Refused(Exception):
    """Not a pass. The text says what to do next."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refused(f"{message}: see `ci_local.py --help` for the commands")


def call(*words, timeout=60, **more):
    try:
        done = subprocess.run(words, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                              stdin=subprocess.DEVNULL, **more)
        problem = " ".join(done.stderr.split())[-300:] if done.returncode else None
    except FileNotFoundError:
        problem = "it is not installed"
    except subprocess.TimeoutExpired:
        problem = "it gave no answer in time"
    if problem is not None:
        raise Refused(f"{' '.join(words[:3])} failed ({problem}): check the connection and `gh auth status`, "
                      "then start again")
    return done.stdout


def api(job, path, *more):
    return call("gh", "api", "--hostname", job["host"], f"repos/{job['repo']}/{path}", *more)


def hold(name, how):
    """Lock this file until it is closed, or until its last holder ends. None if somebody else holds it."""
    file = open(STATE / name, "a")
    try:
        fcntl.flock(file, how)
    except BlockingIOError:
        file.close()
        return None
    return file


def session():
    """A new name each time that the tool is switched on, and nothing while it is off."""
    with contextlib.suppress(FileNotFoundError):
        return (STATE / "switch").read_text()
    return ""


def still_on(job):
    if session() != job["session"]:
        raise Refused("The tool was switched off during the run: ask the owner of this computer before you go on")


def target():
    """This repository and its protected branch. Only its default branch can name another one, never the caller."""
    seen = json.loads(call("gh", "repo", "view", "--json", "nameWithOwner,url,defaultBranchRef"))
    job = {"repo": seen["nameWithOwner"], "url": seen["url"], "host": parse.urlsplit(seen["url"]).netloc,
           "branch": seen["defaultBranchRef"]["name"]}
    return {**job, "branch": settings_of(job, job["branch"])["branch"]}


def look(job):
    return json.loads(call("gh", "pr", "view", str(job["pr"]), "--repo", f"{job['host']}/{job['repo']}",
                           "--json", FIELDS))


def objection(pull, branch):
    """Why this pull request may not run. Empty if it may."""
    return next((text for wrong, text in (
        (pull["state"] == "MERGED", "is already merged: nothing is left to do"),
        (pull["state"] != "OPEN", "is not open: choose one from `ci_local.py list`"),
        (pull["isDraft"], "is a draft: mark it as ready for review first"),
        (pull["isCrossRepository"], "comes from a fork, and code from outside must not run here: use a hosted runner"),
        (pull["baseRefName"] != branch,
         f"goes into {pull['baseRefName']}, not into {branch}: choose one from `ci_local.py list`"),
        (pull["mergeable"] == "CONFLICTING", f"conflicts with {branch}: merge {branch} into it, and review again"),
    ) if wrong), "")


def settings_of(job, place):
    """The settings at this place of a protected branch. Those in the pull request never count."""
    where = f"{SETTINGS} on {job['branch']}"
    path = f"contents/{SETTINGS}?ref={parse.quote(place)}"
    try:
        text = api(job, path, "-H", "Accept: application/vnd.github.raw+json")
    except Refused as problem:
        if "HTTP 404" not in str(problem):
            raise
        raise Refused(f"There is no {where}: merge one first, as references/local.md shows") from None
    with contextlib.suppress(ValueError, AttributeError, TypeError):
        found = json.loads(text)
        run, keep = found.get("run"), found.get("keep", [])
        words = [found.get("branch"), found.get("check"), *run, *keep]
        if (not set(found) - {"branch", "check", "run", "minutes", "history", "keep", "notes"}
                and isinstance(run, list) and run and isinstance(keep, list) and found.get("minutes", 60) > 0
                and all(word and isinstance(word, str) for word in words) and not any(map(SIGN_INS.match, keep))):
            return found
    raise Refused(f"{where} is not valid: correct it as references/local.md shows, and merge that first")


def check(job):
    """The newest commit of the protected branch, and its settings, if this commit may pass right now."""
    number, branch, pull = job["pr"], job["branch"], look(job)
    wrong, head = objection(pull, branch), pull["headRefOid"]
    if wrong:
        raise Refused(f"Pull request {number} {wrong}")
    if head != job["commit"]:
        raise Refused(f"Pull request {number} is now at commit {head}: review that one, and give its full name")
    base = api(job, f"git/ref/heads/{parse.quote(branch)}", "--jq", ".object.sha").strip()
    # A commit that contains the newest target commit has no conflict, and a merge changes none of its files.
    if api(job, f"compare/{base}...{head}", "--jq", ".merge_base_commit.sha").strip() != base:
        raise Refused(f"Pull request {number} does not contain the newest commit of {branch}: merge {branch} into it, "
                      "push, and review the new commit")
    settings = settings_of(job, base)
    if settings["branch"] != branch:
        raise Refused(f"{SETTINGS} on {branch} names {settings['branch']}: correct its branch, and merge that first")
    return base, settings


def shown(job, base, name, state):
    """Does GitHub show this result, for this commit and this commit of the protected branch?"""
    rows = json.loads(api(job, f"commits/{job['commit']}/status?per_page=100"))["statuses"]
    return any((row["context"], row["state"]) == (name, state) and base in (row["description"] or "") for row in rows)


def report(job, base, name, state):
    """Send the result once. If the answer is lost, look for the result, and never send it again blindly."""
    try:
        return api(job, f"statuses/{job['commit']}", "--method", "POST", "-f", f"state={state}",
                   "-f", f"context={name}", "-f", f"description=Local run: {state}. Target branch at {base}")
    except Refused as problem:
        for pause in (0, 2):
            time.sleep(pause)
            with contextlib.suppress(Refused):
                if shown(job, base, name, state):
                    return None
        raise Refused(f"The tests ended with {state}, but it is uncertain if GitHub has the report: use `run` again, "
                      f"which looks first and tests again only if no pass is there ({problem})") from None


def clean(settings, empty, temp):
    """An environment without sign-ins. Programs that look for one find an empty place, or a key that opens nothing."""
    names = PASSED_ON | set(settings.get("keep", []))
    # Without a token here, gh would ask the key store of the computer for one.
    return {**{name: value for name, value in os.environ.items() if name in names}, "CI": "true",
            "TMPDIR": temp, "TMP": temp, "TEMP": temp,
            "GH_CONFIG_DIR": empty, "GH_TOKEN": "removed", "GH_ENTERPRISE_TOKEN": "removed",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "",
            "AWS_CONFIG_FILE": os.devnull, "AWS_SHARED_CREDENTIALS_FILE": os.devnull, "AZURE_CONFIG_DIR": empty,
            "CLOUDSDK_CONFIG": empty, "KUBECONFIG": os.devnull}


def fetch(job, base, settings, code, env):
    """Put this exact commit in a new folder, beside the protected branch as origin/<branch>."""
    git = ("git", f"--git-dir={code}/.git", f"--work-tree={code}")
    call("git", "init", "-q", code, env=env)
    call(*git, "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential", "fetch", "-q",
         "--no-tags", *([] if settings.get("history") else ["--depth=1"]), f"{job['url']}.git", job["commit"],
         f"{base}:refs/remotes/origin/{job['branch']}", timeout=3600,
         env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": ""})
    call(*git, "checkout", "-q", "--detach", job["commit"], timeout=3600, env=env, cwd=code)


def execute(job, settings, code, env):
    """Run the test command. Stop it, and all that it started, when its time is over or the tool is switched off."""
    still_on(job)
    print(f"Started: {shlex.join(settings['run'])}", flush=True)
    try:
        tests = subprocess.Popen(settings["run"], cwd=code, env=env, stdin=subprocess.DEVNULL, start_new_session=True)
    except OSError as problem:
        raise Refused(f"The test command cannot start ({problem}): install what it needs, then run again") from None
    end = time.monotonic() + 60 * settings.get("minutes", 60)
    try:
        while tests.poll() is None and time.monotonic() < end and session() == job["session"]:
            time.sleep(0.2)
        late = tests.poll() is None
    finally:  # also if this process itself is asked to end
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(tests.pid, signal.SIGKILL)
        ended = tests.wait()
    return "" if ended == 0 else "it needed too long" if late else f"it ended with code {ended}"


def remove(record):
    """Remove the box that this link names, and then the link. Until the box is gone, each new run tries again."""
    box = os.readlink(record)
    shutil.rmtree(box, ignore_errors=True)
    try:
        if os.path.lexists(box):  # tests can leave read-only folders, which cannot be emptied as they are
            for *_, folder in os.fwalk(box):  # follows no link
                os.fchmod(folder, 0o700)
            shutil.rmtree(box)
        record.unlink()
    except OSError as problem:
        print(f"Could not remove {box} ({problem}): the next run tries again", flush=True)


def test(job):
    """Test, check everything again, and report. Only this function can lead to a pass."""
    base, settings = check(job)
    name = settings["check"]
    if shown(job, base, name, "success"):
        return "GitHub already has a pass for this commit, so nothing ran."
    box = tempfile.mkdtemp(prefix="ci-")
    record = STATE / f"{os.path.basename(box)}.box"
    record.symlink_to(box)  # only this names a box as ours, also after a forced end
    try:
        # Tests put sockets in the temporary folder "t", and macOS allows a socket only about 104 characters of path.
        code, empty, temp = os.path.join(os.path.realpath(box), "code"), f"{box}/empty", f"{box}/t"
        os.mkdir(empty)
        os.mkdir(temp)
        env = clean(settings, empty, temp)
        fetch(job, base, settings, code, env)
        wrong = execute(job, settings, code, env)
    finally:
        remove(record)
    if check(job)[0] != base:
        raise Refused(f"{job['branch']} moved during the run: use `plan`, then run the commit that it names")
    with hold("switch.lock", fcntl.LOCK_EX):  # "off" waits for this, so nothing is reported after it returns
        still_on(job)
        report(job, base, name, "failure" if wrong else "success")
    if wrong:
        raise Refused(f"The test command failed, {wrong}: find the cause in the log, and push a new commit")
    return "GitHub has the pass for this commit."


def read(name):
    """This run, and whether it can still change. A run that ended without a result did not pass."""
    lock = hold("run.lock", fcntl.LOCK_SH | fcntl.LOCK_NB)  # look at this before the result
    over = lock or name != runs()[0]  # a newer run starts only when this one has ended
    job = json.loads((STATE / f"{name}.json").read_text())
    if lock:
        lock.close()
    if over and job["passed"] is None:
        job.update(passed=False, text="The run stopped before it had a result: start it again with `run`")
    return job


def save(name, job):
    draft = STATE / f"{name}.draft"
    draft.write_text(json.dumps(job))
    draft.replace(STATE / f"{name}.json")


def runs():
    return sorted((path.stem for path in STATE.glob("[0-9]*.json")), reverse=True)


def follow(name):
    """Wait for this run. It counts only if GitHub still shows its pass, for today's protected branch."""
    try:
        while read(name)["passed"] is None:
            time.sleep(0.2)
    except KeyboardInterrupt:
        raise Refused("You stopped waiting, but the run goes on: use `ci_local.py wait` for its result") from None
    job, log = read(name), STATE / f"{name}.log"
    if not job["passed"]:
        print(*log.read_text(errors="replace").splitlines()[-30:], f"Log: {log}", sep="\n", flush=True)
        raise Refused(job["text"])
    base, settings = check(job)
    if not shown(job, base, settings["check"], "success"):
        raise Refused(f"This pass is old, or GitHub does not show it for the newest {job['branch']}: use `run` again")
    print(f"PASSED: pull request {job['pr']} of {job['repo']} at {job['commit']}. {job['text']}")


def run(args):
    mine = session()
    if not mine:
        raise Refused("The tool is off: ask the owner of this computer to switch it on")
    job = {**target(), "pr": args.pr, "commit": args.commit, "session": mine, "passed": None}
    for _ in range(20):  # a run that has just ended needs a moment to let go
        held = hold("run.lock", fcntl.LOCK_EX | fcntl.LOCK_NB)
        if held:
            break
        time.sleep(0.1)
    else:
        raise Refused("Another run is active on this computer: see `ci_local.py status`, and try again when it ends")
    for path in [path for old in runs()[20:] for path in STATE.glob(f"{old}.*")]:
        path.unlink()
    name = str(time.time_ns())
    save(name, job)
    with held, open(STATE / f"{name}.log", "wb") as log:  # the new process keeps the lock until it ends
        subprocess.run([sys.executable, os.path.abspath(__file__), "work", name], cwd=STATE,
                       stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
                       pass_fds=[held.fileno()])
    print(f"Started. If this command stops, the run goes on: use `ci_local.py wait {args.pr} {args.commit}`",
          flush=True)
    follow(name)


def work(args):
    """The run itself, in a process that no terminal can end."""
    if os.fork():  # without its parent, it is no longer among the programs that an agent's tool ends with its own
        os._exit(0)
    for name in (signal.SIGINT, signal.SIGQUIT, signal.SIGTERM, signal.SIGHUP):
        # A background shell ignores these. The tests may need them, and this process must stop its tests.
        signal.signal(name, lambda *_: sys.exit(2))
    job = json.loads((STATE / f"{args.name}.json").read_text())
    for record in STATE.glob("*.box"):  # no other run is active, so nobody needs these
        remove(record)
    try:
        passed, text = True, test(job)
    except Refused as problem:
        passed, text = False, str(problem)
    save(args.name, {**job, "passed": passed, "text": text})


def wait(args):
    wanted = {**target(), "pr": args.pr, "commit": args.commit}
    for name in runs():
        job = read(name)
        if all(job[key] == wanted[key] for key in ("host", "repo", "pr", "commit")):
            return follow(name)
    raise Refused(f"This computer has no run of pull request {args.pr} at that commit: start it with `run`")


def status(args):
    print("The tool is on." if session() else "The tool is off. Only the owner of this computer switches it on.")
    for name in runs()[:1]:
        job = read(name)
        state = {None: "RUNNING", True: "PASSED at that time", False: "NOT PASSED"}[job["passed"]]
        print(f"Newest run: pull request {job['pr']} of {job['repo']} at {job['commit']}. {state}. "
              f"{job.get('text', '')}\nLog: {STATE / name}.log")


def show(args):
    job = target()
    print(f"Open pull requests of {job['repo']} into {job['branch']}:")
    for pull in json.loads(call("gh", "pr", "list", "--repo", f"{job['host']}/{job['repo']}", "--state", "open",
                                "--base", job["branch"], "--limit", "200", "--json", FIELDS)):
        title = "".join(sign for sign in pull["title"] if sign.isprintable())
        print(f"{pull['number']} {pull['headRefOid']} {title} [{objection(pull, job['branch']) or 'ready to review'}]")


def plan(args):
    job = {**target(), "pr": args.pr}
    job["commit"] = look(job)["headRefOid"]
    base, settings = check(job)
    print(f"Pull request {args.pr} of {job['repo']} at {job['commit']}, which contains {job['branch']} at {base}",
          "GitHub already has a pass for it, so a run would test nothing"
          if shown(job, base, settings["check"], "success") else
          f"A run would report as \"{settings['check']}\", and start in a fresh copy: {shlex.join(settings['run'])}",
          f"Nothing started. Review that commit, then use `ci_local.py run {args.pr} {job['commit']}`", sep="\n")


def switch(args):
    with hold("switch.lock", fcntl.LOCK_EX):
        if args.command == "off":
            (STATE / "switch").unlink(missing_ok=True)
        elif not session():
            (STATE / "switch").write_text(uuid.uuid4().hex)
    status(args)


def commit(text):
    if not re.fullmatch("[0-9a-f]{40}", text):
        raise Refused("Give the full commit of 40 characters that you reviewed: `ci_local.py plan` shows it")
    return text


def main(words=None):
    parser = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    for name, action in (("status", status), ("list", show), ("plan", plan), ("run", run), ("wait", wait),
                         ("on", switch), ("off", switch), ("work", work)):
        each = commands.add_parser(name)
        each.set_defaults(action=action)
        if name in ("plan", "run", "wait"):
            each.add_argument("pr", type=int)
        if name in ("run", "wait"):
            each.add_argument("commit", type=commit)
    commands.choices["work"].add_argument("name")
    try:
        if fcntl is None:
            raise Refused("This tool does not support Windows: use macOS, Linux or a hosted runner")
        args = parser.parse_args(words)
        STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
        args.action(args)
    except Refused as problem:
        print(problem, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
