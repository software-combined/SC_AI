#!/usr/bin/env python3
"""Show where a repository's CI time and money go, and which fix pays most.

  ci_audit.py ci.json --cpu-minute-price 0.002

Reads one file and uses no network. ci_collect.py writes that file for GitHub Actions and Azure
Pipelines. For another provider, write the same JSON yourself (references/audit.md describes it).
"""
import argparse
import collections
import datetime
import json
import math
import re
import statistics
import sys

DAY = 86400
FAILED = ("failure", "timed_out")


def seconds(text):
    if not text:
        return None
    part = re.search(r"\.\d+", text)  # Azure gives seven decimals, which older Python versions cannot read
    whole = re.sub(r"\.\d+", "", text).replace("Z", "+00:00")
    return datetime.datetime.fromisoformat(whole).timestamp() + float(part.group() if part else 0)


def quantile(values, share):
    ordered = sorted(values)
    if share == .5 and ordered:
        return statistics.median(ordered)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)] if ordered else float("nan")


class Audit:
    def __init__(self, data, price, default_cpu=2, round_to=60, target=120, setup=40, since=""):
        self.price, self.default_cpu, self.round_to, self.target = price, default_cpu, round_to, target
        jobs, seen, self.halted = collections.defaultdict(list), {}, {}
        for job in sorted(data["jobs"], key=lambda job: job["attempt"]):
            start, end = seconds(job["started"]), seconds(job["completed"])
            row = (job["run"], job["name"], start, end)
            if not start or not end or end <= start or job["conclusion"] == "skipped":
                continue
            if seen.setdefault(row, job["attempt"]) < job["attempt"]:
                continue  # a partial repeat lists the earlier passes again
            if job["conclusion"] == "cancelled":
                self.halted[job["run"]] = min(end, self.halted.get(job["run"], end))
                if job.get("steps") == []:
                    continue  # cancelled before a machine took it
            steps = [seconds(step["completed"]) - seconds(step["started"]) for step in job.get("steps") or []
                     if step.get("started") and step.get("completed")]
            work = max(steps) if steps else max(0, end - start - setup)
            jobs[job["run"]].append({**job, "start": start, "end": end, "length": end - start, "work": work,
                                     "cpu": job.get("cpu") or default_cpu, "sized": bool(job.get("cpu"))})
        self.runs = [{**run, "at": seconds(run["created"]), "closed": seconds(run.get("change_closed")),
                      "jobs": jobs[run["id"]]}
                     for run in data["runs"] if jobs[run["id"]] and run["created"] >= since]
        if not self.runs:
            raise SystemExit("No runs with finished jobs in this file.")
        self.runs.sort(key=lambda run: run["at"])
        last = max(job["end"] for run in self.runs for job in run["jobs"])
        self.days = max(1, (last - self.runs[0]["at"]) / DAY)
        self.total = self.spend(self.runs)
        self.late = [run for run in self.runs if run["closed"] and run["at"] >= run["closed"]]
        late = {run["id"] for run in self.late}
        self.useful = [run for run in self.runs if run["id"] not in late]
        self.changed = sorted((row["at"], row["title"]) for row in data.get("setup_changes") or [])
        self.commits = collections.defaultdict(list)
        for run in self.useful:
            self.commits[run["commit"]].append(run)
        firsts = [(runs, min((run for run in runs if run["conclusion"] == "success"), key=self.end, default=None))
                  for runs in self.commits.values()]
        self.passes = [(run, (self.end(run) - runs[0]["at"]) / 60) for runs, run in firsts if run]

    def cost(self, job, length=None):
        length = job["length"] if length is None else length
        rate = job["cpu"] * self.price if job.get("minute_price") is None else job["minute_price"]
        return math.ceil(max(0, length) / self.round_to) * self.round_to / 60 * rate

    def spend(self, runs):
        return sum(self.cost(job) for run in runs for job in run["jobs"])

    def end(self, run, last=math.inf):
        return max(job["end"] for job in run["jobs"] if job["attempt"] <= last)

    def repeated(self):
        """Cost of repeated jobs in runs that then passed, and the minutes that each pass waited for them."""
        again = [run for run in self.useful if run["conclusion"] == "success"]
        cost = sum(self.cost(job) for run in again for job in run["jobs"] if job["attempt"] > 1)
        first = {run["id"]: min(job["attempt"] for job in run["jobs"]) for run in again}
        return cost, [(self.end(run) - self.end(run, first[run["id"]])) / 60 for run, _ in self.passes]

    def restarts(self):
        """Runs that were cancelled although the same commit then started again."""
        return [run for runs in self.commits.values() for run in runs[:-1] if run["conclusion"] == "cancelled"]

    def repeats(self):
        """Cost of jobs that had already passed on the same source tree with at least half the work."""
        passed, wasted = collections.defaultdict(list), 0
        for run in self.useful:
            for job in run["jobs"]:
                before = passed[run.get("tree"), job["name"]]
                if run.get("tree") and any(done <= job["start"] and 2 * work >= job["work"] for done, work in before):
                    wasted += self.cost(job)
                if run["conclusion"] == job["conclusion"] == "success":
                    before.append((self.end(run), job["work"]))
        return wasted

    def failures(self):
        """First failure of each run, the cost after it, and how many passed when run again."""
        reasons, after, rescued = collections.Counter(), 0, 0
        for run in self.useful:
            first = [job for job in run["jobs"] if job["attempt"] == 1]
            failed = [job for job in first if job["conclusion"] in FAILED]
            broken = min(failed, key=lambda job: job["end"], default=None)
            passed = run["conclusion"] == "success"
            if not broken or self.halted.get(run["id"], math.inf) <= broken["end"] or passed and first == run["jobs"]:
                continue  # it may fail, or it closes a run that was cancelled: neither is a failure of the run
            step = next((step["name"] for step in broken.get("steps") or [] if step["conclusion"] in FAILED), "unknown")
            reasons[f"{broken['name']}: {step}"] += 1
            after += sum(self.cost(job) - self.cost(job, broken["end"] - job["start"])
                         for job in first if job["end"] > broken["end"])
            rescued += passed
        return reasons, after, rescued

    def stages(self, run):
        """Jobs that ran side by side, in groups. The group that holds most of the wait comes first."""
        groups, end, first = [], None, min(job["attempt"] for job in run["jobs"])
        for job in sorted((job for job in run["jobs"] if job["attempt"] == first), key=lambda job: job["start"]):
            if end is None or job["start"] >= end:
                groups.append([])
            groups[-1].append(job)
            end = max(end or 0, job["end"])
        return sorted(groups, key=lambda group: max(j["end"] for j in group) - group[0]["start"], reverse=True)

    def sliced(self, run):
        """Minutes saved, and the cost, if the longest step of every job were cut into equal parts."""
        saved, cost = 0, 0
        for group in self.stages(run):
            ends = []
            for job in group:
                parts = max(1, math.ceil(job["work"] / self.target))
                length = job["length"] - job["work"] + job["work"] / parts
                ends.append(job["start"] + length)
                cost += parts * self.cost(job, length)
            saved += max(job["end"] for job in group) - max(ends)
        return saved / 60, cost

    def demand(self, size=lambda job: job["cpu"]):
        """What is in use over time, in CPUs or jobs: average, busy level, peak and idle share."""
        jobs = [job for run in self.runs for job in run["jobs"]]
        changes = sorted([(job["start"], size(job)) for job in jobs] + [(job["end"], -size(job)) for job in jobs])
        level, before, held = 0, changes[0][0], collections.Counter()
        for at, change in changes:
            held[level] += at - before
            level, before = level + change, at
        whole, seen, busy = sum(held.values()), 0, 0
        for busy in sorted(level for level in held if level > 0):
            seen += held[busy]
            if seen >= 0.95 * (whole - held[0]):
                break
        average = sum(level * time for level, time in held.items()) / whole
        return {"average": average, "busy": busy, "peak": max(held), "idle": held[0] / whole}


def table(head, rows):
    return ["| " + " | ".join(map(str, row)) + " |" for row in [head, ["---"] * len(head), *rows]] + [""]


def fixes(audit, after):
    """(name, cost saved, typical minutes saved, slowest 5% minutes saved, basis)."""
    waits = [wait for _, wait in audit.passes]
    first = [run for run, _ in audit.passes]
    gain = lambda saved: [quantile(waits, at) - quantile([w - s for w, s in zip(waits, saved)], at) for at in (.5, .95)]
    slices = [audit.sliced(run) for run in first]
    base = sum(audit.cost(job) for run in first for job in run["jobs"] if job["attempt"] == 1)
    extra = (sum(cost for _, cost in slices) - base) / max(1, len(slices)) * len(audit.useful)
    again, lost = audit.repeated()
    return [
        ("Stop runs that start after the change is closed", audit.spend(audit.late), 0, 0, "measured"),
        ("Stop cancelling and restarting the same commit", audit.spend(audit.restarts()), 0, 0, "measured"),
        ("Stop a run at its first failure", after, 0, 0, "measured"),
        ("Fix tests that pass only when repeated", again, *gain(lost), "upper limit"),
        ("Reuse a pass when the source tree is the same", audit.repeats(), 0, 0, "estimate"),
        (f"Cut long jobs into {audit.target / 60:g}-minute slices", -extra, *gain([saved for saved, _ in slices]),
         "best case"),
    ]


def report(audit):
    def money(amount):
        amount *= 30 / audit.days
        return f"{amount:,.0f}" if amount >= 0 else f"costs {-amount:,.0f} more"

    def share(part, whole=audit.total):
        return f"{100 * part / whole:.0f}%" if whole else "0%"

    def wait(at):
        return f"{quantile(waits, at):.1f} minutes" if waits else "unknown"

    waits = [minutes for _, minutes in audit.passes]
    reasons, after, rescued = audit.failures()
    stopped = [run for run in audit.useful if run["conclusion"] == "cancelled"]
    rows = fixes(audit, after)
    head = ["Fix", "Cost saved a month", "Typical wait saved", "Slowest 5% saved", "Basis"]
    show = lambda rows: table(head, [[name, money(cost), f"{mid:.1f} min", f"{tail:.1f} min", basis]
                                     for name, cost, mid, tail, basis in rows])
    last = collections.Counter(max(audit.stages(run)[0], key=lambda job: job["end"])["name"] for run, _ in audit.passes)
    lanes, actors, events = collections.defaultdict(list), collections.Counter(), collections.Counter()
    for run in audit.runs:
        actors[run["actor"]] += audit.spend([run])
        events[run["event"]] += audit.spend([run])
        for job in run["jobs"]:
            lanes[job["name"]].append(job)
    costly = sorted(lanes.items(), key=lambda item: -sum(map(audit.cost, item[1])))[:12]
    use, slots = audit.demand(), audit.demand(lambda job: 1)
    changes = len({run["change"] for run in audit.runs})
    guessed = share(sum(not job["sized"] for jobs in lanes.values() for job in jobs), sum(map(len, lanes.values())))
    return "\n".join([
        f"# CI audit: {len(audit.runs)} runs for {changes} changes over {audit.days:.0f} days", "",
        f"Cost at list price: about {money(audit.total)} a month. Typical wait from push to pass, with repeats: "
        f"{wait(.5)}. Slowest 5%: {wait(.95)} or more. "
        f"({len(waits)} commits that passed)",
        f"Machine size was unknown for {guessed} of jobs, which count as {audit.default_cpu} CPUs.",
        *[f"The CI setup changed during this time, last on {at[:16]} UTC: {title}. Older runs describe the old setup. "
          f"Run the report again with --since {at[:16]}." for at, title in audit.changed[-1:]], "",
        "## Fixes that save money", "",
        *show(sorted((row for row in rows if row[1] > 0), key=lambda row: -row[1])),
        "## Fixes that save waiting time", "",
        *show(sorted((row for row in rows if max(row[2:4]) > 0.05), key=lambda row: -max(row[2:4]))),
        "Check each fix against today's setup first: it may already be live. Do not add these together: model the",
        "combined change. Slices ignore builds that each part must repeat. Reuse for each check usually saves far",
        "more than reuse for the whole tree (references/reuse.md).", "",
        "## What sets the wait", "",
        *table(["Job", "Runs", "Typical min", "Slowest 5%", "Outside longest step", "Cost share", "Sets the wait"],
               [[name, len(jobs), f"{quantile([job['length'] for job in jobs], .5) / 60:.1f}",
                 f"{quantile([job['length'] for job in jobs], .95) / 60:.1f}",
                 f"{quantile([job['length'] - job['work'] for job in jobs], .5):.0f} s",
                 share(sum(map(audit.cost, jobs))), share(last[name], len(audit.passes))] for name, jobs in costly]),
        "## Why runs fail", "",
        f"{sum(reasons.values())} runs failed at the first attempt. {rescued} of them passed when run again on the "
        f"same commit: suspect unreliable tests. {len(stopped)} more were cancelled ({share(audit.spend(stopped))} of "
        f"the cost). In {len(audit.restarts())} of these, the same commit then started again: look for edits or bots, "
        "not new code.", "",
        *table(["First failure", "Runs"], reasons.most_common(8)),
        "## Who starts runs", "",
        *table(["Started by", "Cost share"], [[name, share(cost)] for name, cost in actors.most_common(6)]),
        *table(["Event", "Cost share"], [[name, share(cost)] for name, cost in events.most_common(6)]),
        "## Runner demand", "",
        f"Average {use['average']:.1f} CPUs in use, {use['peak']} at the peak. Nothing runs {share(use['idle'], 1)} "
        f"of the time. While work runs, {use['busy']} CPUs are enough for 95% of the time.",
        f"An always-on machine of that size would do useful work {share(use['average'], use['busy'])} of the time.",
        f"Jobs at once: {slots['busy']} are enough for 95% of the busy time, {slots['peak']} at the peak. If your "
        "provider sells parallel jobs instead of minutes, this number sets the bill.", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data")
    parser.add_argument("--cpu-minute-price", type=float, required=True, help="list price of one CPU for one minute")
    parser.add_argument("--default-cpu", type=int, default=2, help="CPUs of a job whose size is unknown")
    parser.add_argument("--round-seconds", type=int, default=60, help="billing step; 1 for billing by the second")
    parser.add_argument("--slice-seconds", type=int, default=120)
    parser.add_argument("--setup-seconds", type=int, default=40, help="set-up time of a job that has no step times")
    parser.add_argument("--since", default="", help="ignore runs before this date, to see only today's setup")
    options = parser.parse_args()
    with open(options.data, encoding="utf-8") as source:
        data = json.load(source)
    print(report(Audit(data, options.cpu_minute_price, options.default_cpu, options.round_seconds,
                       options.slice_seconds, options.setup_seconds, options.since)))


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")  # a Windows log cannot hold every character
    main()
