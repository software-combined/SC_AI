"""Count the lane records into weekly numbers for the delivery velocity audit.

Usage:  python3 -I merge.py <output folder>

Reads results.json (the run settings: team, timeZone, window and people) and
the lane files beside it: delivery.json, work.json, code.json and the
code_stats.py files that code.json names. Writes 'weeks', 'afterWindow' and
'facts' into results.json and leaves every other field as it was. Every number
and every share in the report comes from here, so nobody adds up by hand.

A record counts once: two records with the same id must be identical. A lane
file that is absent gives null for its numbers, never zero, and so does a week
before a lane's 'coveredFrom' date. Records dated after the window are counted
apart. Python 3.9 or later, standard library only. Time zone names need time zone data: a Python with no
system zone data, as on many Windows hosts, needs the 'tzdata' package.
"""
import datetime
import json
import os
import pathlib
import statistics
import sys
from collections import Counter

# python3 -I leaves the script's own folder off the import path; add only that folder.
sys.dont_write_bytecode = True  # leave no cache folder in the installed plugin
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from code_stats import zone  # noqa: E402
from audit import Audit  # noqa: E402

WEEK = datetime.timedelta(days=7)
TYPES = ("bug", "feature", "task", "other")
KINDS = ("meaningful", "upkeep", "trivial")
AFTER = "after"


def fail(message):
    print("merge: " + message, file=sys.stderr)
    sys.exit(1)


def read(path, needed=False):
    if not path.is_file():
        if needed:
            fail(f"{path.name} is missing.")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        fail(f"{path.name} is not valid JSON: {error}")


def median(values):
    return round(statistics.median(values), 1) if values and None not in values else None


def percent(part, whole):
    return round(100 * part / whole, 1) if whole else None


def unique(lane, name):
    """A lane's records, each id once. A tracker queried twice returns the same record twice."""
    seen = {}
    for record in lane.get("records", []):
        ident = record.get("id")
        if not ident:
            fail(f"{name}.json: every record needs an 'id'.")
        for key in FLAGS:  # the text "false" would read as true: a flag is a JSON true or false, or absent
            if record.get(key) is not None and not isinstance(record[key], bool):
                fail(f"{name}.json: record '{ident}' has '{key}' that is not true or false.")
        if seen.setdefault(ident, record) != record:
            fail(f"{name}.json: two different records share the id '{ident}'. Keep the right one.")
    return list(seen.values())


class Window:
    """Places a time in its week. Times after the window share one bucket, and earlier times are dropped."""

    def __init__(self, settings):
        try:
            self.zone = zone(settings["timeZone"])
            self.first = datetime.date.fromisoformat(settings["window"]["from"])
            self.last = datetime.date.fromisoformat(settings["window"]["to"])
        except (KeyError, TypeError, ValueError):
            fail("results.json needs 'timeZone' and 'window' with 'from' and 'to' dates (YYYY-MM-DD).")
        if self.first.weekday() != 0 or self.last.weekday() != 6 or self.last < self.first:
            fail("the window must run from a Monday to a later Sunday.")
        self.keys = [(self.first + WEEK * n).isoformat() for n in range(((self.last - self.first).days + 1) // 7)]
        self.latest = None

    def local(self, stamp, what):
        try:
            moment = datetime.datetime.fromisoformat(stamp)
            if moment.tzinfo is None:
                raise ValueError
        except (TypeError, ValueError):
            fail(f"{what}: '{stamp}' must be a date and time with an offset, such as 2026-11-26T15:02:00+11:00.")
        return moment.astimezone(self.zone)

    def place(self, day):
        if day < self.first:
            return None
        if day > self.last:
            self.latest = max(self.latest or day, day)
            return AFTER
        return (day - datetime.timedelta(days=day.weekday())).isoformat()

    def group(self, records, field, lane, start):
        """Records by week, keeping only those inside or after the window and not before the lane's coverage starts."""
        groups = {}
        for record in records:
            what = f"{lane} record {record['id']}"
            moment = self.local(record.get(field), what)
            key = self.place(moment.date())
            if key and moment.date().isoformat() >= start:
                groups.setdefault(key, []).append(record)
        return groups


def coverage_start(lane, name):
    """The first Monday from which a lane's source holds whole weeks, or '' when it reaches the whole window.
    Weeks and records before it are unknown: they must not show as zero or feed the facts."""
    text = (lane or {}).get("coveredFrom")
    if not text:
        return ""
    try:
        day = datetime.date.fromisoformat(text)
    except (TypeError, ValueError):
        fail(f"{name}.json: coveredFrom '{text}' must be a date (YYYY-MM-DD).")
    return (day + datetime.timedelta(days=-day.weekday() % 7)).isoformat()


def inside(groups):
    return [record for key, records in groups.items() if key != AFTER for record in records]


def release_events(records, window):
    """One release for each product on each local day: {(product, day): who ran the first run}."""
    events = {}
    for record in sorted(records, key=lambda r: window.local(r["finishedAt"], "delivery record")):
        if record.get("production") and record.get("release") is not False:
            day = window.local(record["finishedAt"], "delivery record").date()
            events.setdefault((record.get("product") or "product", day), record.get("by") or "unknown")
    return events


def deliveries(records, window, checked):
    live = [r for r in records if r.get("production")]
    if checked:
        missing = [str(r.get("id")) for r in live if not isinstance(r.get("failed"), bool)]
        if missing:
            fail("delivery.json: 'failuresChecked' is true, but these production records have no true or false "
                 "'failed': " + ", ".join(missing) + ".")
    return {"deployments": {"total": len(records), "production": len(live),
                            "failed": sum(1 for r in live if r.get("failed")) if checked else None,
                            "byEnvironment": Counter(r.get("environment") or "unnamed" for r in records)},
            "releases": len(release_events(records, window))}


def tickets(records, names):
    def owner(record):
        who = record.get("person")
        return who if who in names else "(others)" if who else "(unassigned)"
    return {"tickets": {"completed": len(records), "byPerson": Counter(map(owner, records)),
                        "byType": Counter(r.get("type") if r.get("type") in TYPES else "other" for r in records)}}


def code_weeks(folder, code, names, window, settings):
    """Lines per week and person, added up over every repository's code_stats.py file."""
    weeks, large = {}, []
    repositories = code.get("repositories", [])
    files = [pathlib.Path(repository["file"]).name for repository in repositories]  # a file in this folder only
    shared = sorted({name for name in files if files.count(name) > 1})
    if shared:  # two repositories in one file: one is lost and the other counted twice
        fail("code.json: these files are named by more than one repository: " + ", ".join(shared)
             + ". Name each file code-<owner>-<repo>.json, so that each repository has its own file.")
    for repository, name in zip(repositories, files):
        stats = read(folder / name, needed=True)
        covers = (stats.get("since") == window.first.isoformat() and str(stats.get("until", "")) > window.last.isoformat()
                  and stats.get("timeZone") == settings["timeZone"])
        if not covers:
            fail(f"{name} was measured for another window or time zone (since {stats.get('since')}, until "
                 f"{stats.get('until')}, {stats.get('timeZone')}). Run code_stats.py again with this run's window and zone.")
        owner = repository.get("authors", {})
        for week in stats["weeks"]:
            key = window.place(datetime.date.fromisoformat(week["weekStart"]))
            people = weeks.setdefault(key, {})
            for author, lines in week["byAuthor"].items():
                who = owner.get(author) if owner.get(author) in names else "(others)"
                mine = people.setdefault(who, {"added": 0, "removed": 0})
                mine["added"] += lines["added"]
                mine["removed"] += lines["removed"]
        # Only a large commit inside the window is in the counts the report shows, so only those are listed.
        large += [dict(commit, repository=repository.get("name", ""), person=owner.get(commit["author"], "(others)"))
                  for commit in stats.get("largeCommits", [])
                  if window.first <= datetime.date.fromisoformat(commit["weekStart"]) <= window.last]
    return weeks, large


def code_total(people):
    return {"code": {"added": sum(p["added"] for p in people.values()), "removed": sum(p["removed"] for p in people.values()),
                     "byPerson": people}}


def hours(record, window):
    if record.get("openedAt") is None:
        return None
    opened, merged = window.local(record["openedAt"], "pull request"), window.local(record["mergedAt"], "pull request")
    if merged < opened:
        fail(f"pull request {record['id']} was merged before it was opened. Check its dates.")
    return (merged.timestamp() - opened.timestamp()) / 3600


def lead_times(pulls, live, window, products=()):
    """Days from first commit (or opened) to the next production deployment of the same product, by week shipped.
    With more than one product, a pull request with no product cannot be matched to its release: it is not measured."""
    weeks, waiting, unmatched = {}, 0, 0
    shipped = sorted((window.local(r["finishedAt"], "delivery record"), r.get("product")) for r in live)
    several = len({product for _at, product in shipped} | set(products)) > 1
    for pull in pulls:
        if (several and not pull.get("product")) or not (pull.get("firstCommitAt") or pull.get("openedAt")):
            unmatched += 1
            continue
        merged = window.local(pull["mergedAt"], "pull request")
        start = window.local(pull.get("firstCommitAt") or pull["openedAt"], "pull request")
        after = [at for at, product in shipped if at >= merged and pull.get("product") in (None, product)]
        if not after:
            waiting += 1
            continue
        weeks.setdefault(window.place(after[0].date()), []).append((after[0].timestamp() - start.timestamp()) / 86400)
    return weeks, waiting, unmatched


def by_product(delivery, live, window, weeks):
    """Releases and deployments to production for each product in scope: zero for a product that had none, and
    null for a product that could not be read. One total for all products hides a product that never reaches
    customers, so each product gets its own rate."""
    listed = delivery.get("products")
    if not listed:
        return None
    if not isinstance(listed, list) or not all(isinstance(name, str) and name for name in listed):
        fail("delivery.json: 'products' must be a list of product names.")
    # A record with no product, or a name spelt another way ('App' for 'app'), would become one more product
    # with its own rate and move the middle product.
    unknown = sorted({str(r.get("product") or "(no product)") for r in live} - set(listed))
    if unknown:
        fail("delivery.json: these production records name a product that 'products' does not list: "
             + ", ".join(unknown) + ". Give each production record a 'product' with the exact name in 'products'.")
    # A product whose deployments could not be read is unknown, not a product with no release: its numbers are
    # null, so it gets no rate and cannot pull the middle product down to zero.
    unread = unread_products(delivery)
    if unread - set(listed):
        fail("delivery.json: a gap names a product that 'products' does not list: " + ", ".join(sorted(unread - set(listed))))
    released = Counter(product for product, _day in release_events(live, window))
    deployed = Counter(r["product"] for r in live)
    blank = dict.fromkeys(("releases", "deploymentsToProduction", "releasesPerWeek", "deploymentsToProductionPerWeek"))
    return {name: blank if name in unread else
            {"releases": released[name], "deploymentsToProduction": deployed[name],
             "releasesPerWeek": round(released[name] / weeks, 2) if weeks else None,
             "deploymentsToProductionPerWeek": round(deployed[name] / weeks, 2) if weeks else None}
            for name in dict.fromkeys(listed)}


def unread_products(delivery):
    """Products whose deployments could not be read. A gap that names no product hides every listed product."""
    gaps = unreadable(delivery)
    if any(not gap.get("product") for gap in gaps):
        return set(delivery.get("products") or [])
    return {gap["product"] for gap in gaps}


FLAGS = ("production", "release", "failed", "reopened", "hasEstimate", "approvedByOther")
NOT_READ = ("unreadable", "limit")  # a query that stopped at its limit is as incomplete as one that failed


def absent(lane):
    """The gaps that say a platform does not hold a thing, such as a date. The report lists them too."""
    return [gap for gap in (lane or {}).get("gaps") or [] if isinstance(gap, dict) and gap.get("why") == "absent"]


def unreadable(lane):
    """The gaps a lane could not read in full, as records. A gap that only says a thing is absent is not one of them."""
    return [gap for gap in (lane or {}).get("gaps") or [] if isinstance(gap, dict) and gap.get("why") in NOT_READ]


def delivery_facts(delivery, live, window, weeks):
    checks = (delivery.get("signals") or {}).get("prValidation") or {}
    partial = bool(unreadable(delivery))  # runs from a source read in part are not the team's runs
    return {"weeksCovered": weeks, "releasesByProduct": by_product(delivery, live, window, weeks),
            "productionRunsByTrigger": None if partial else Counter(r.get("trigger") or "unknown" for r in live),
            "releaseDaysByPerson": None if partial else Counter(release_events(live, window).values()),
            "prChecks": {"runs": checks.get("runs"), "failed": checks.get("failed"),
                         "failedSharePercent": None if checks.get("failed") is None
                         else percent(checks["failed"], checks.get("runs"))}}


def work_facts(done):
    judged = [r["kind"] for r in done if r.get("kind") in KINDS]
    def share(field):
        """A ticket with no value for the field is unknown, so the share is unknown, not a confident 0%."""
        if any(not isinstance(r.get(field), bool) for r in done):
            return None, None
        count = sum(1 for r in done if r[field])
        return count, percent(count, len(done))
    estimated, estimate_share = share("hasEstimate")
    reopened, reopened_share = share("reopened")
    return {"completed": len(done),
            "withEstimate": estimated,
            "estimateSharePercent": estimate_share,
            "reopened": reopened,
            "reopenedSharePercent": reopened_share,
            "medianDaysWaitingForTesting": median([r["daysWaitingForTesting"] for r in done
                                                   if r.get("daysWaitingForTesting") is not None]),
            "byKind": dict(Counter(judged), notJudged=len(done) - len(judged)),
            "kindSharePercent": {kind: percent(judged.count(kind), len(judged)) for kind in KINDS}}


def code_facts(code, merged, large, window):
    known = [r for r in merged if r.get("approvedByOther") is not None]
    alone = [r for r in known if not r["approvedByOther"]]
    return {"pullRequests": len(merged), "medianHoursOpen": median([hours(r, window) for r in merged]),
            # A pull request with no approval record makes the share unknown, not a share of the ones recorded.
            "withoutOtherApproval": len(alone),
            "withoutOtherApprovalSharePercent": percent(len(alone), len(known)) if len(known) == len(merged) else None,
            "medianHoursOpenWithoutOtherApproval": median([hours(r, window) for r in alone]),
            "approvalNotRecorded": len(merged) - len(known),
            "largeCommits": large, "repositoriesLeftOut": code.get("repositoriesLeftOut", [])}


def merge(folder):
    path = folder / "results.json"
    results = read(path, needed=True)
    window = Window(results)
    try:
        names = [person["name"] for person in results["people"]]
    except (KeyError, TypeError):
        fail("results.json needs 'people', each with a 'name'.")
    lanes = {name: read(folder / f"{name}.json") for name in ("delivery", "work", "code")}
    for name, lane in lanes.items():  # a gap with another reason would be ignored and its data read as zero
        for gap in (lane or {}).get("gaps") or []:
            if not isinstance(gap, dict) or gap.get("why") not in (*NOT_READ, "absent"):
                fail(f"{name}.json: each gap needs \"why\": \"unreadable\", \"limit\" or \"absent\". Found: {gap!r}")
    delivery, work, code = lanes.values()
    try:
        if delivery and "period" in results:
            verified = (delivery.get("production") or {}).get("confidence") == "Verified"
            for record in delivery.get("records", []):
                if (not record.get("environment") or not record.get("product") or type(record.get("production")) is not bool
                        or record.get("outcome") != "success"
                        or not (record.get("version") or record.get("commit"))
                        or record["production"] and not verified):
                    fail("Check deployment evidence. Move unsuccessful or unverified runs to builds or gaps.")
            if not verified and "records" in delivery:
                delivery["gaps"] = [*(delivery.get("gaps") or []),
                                    {"why": "unreadable", "what": "Confirmation of the production environment"}]
        audit = Audit(results, window, lanes, unique, unreadable, lambda live: release_events(live, window))
        results["audit"] = audit.result()
        if "period" in results:
            for name, field in (("work", "doneAt"), ("code", "mergedAt"), ("delivery", "finishedAt")):
                if "records" in (lanes[name] or {}):
                    lanes[name]["records"] = [r for r in lanes[name].get("records", [])
                                              if window.local(r[field], name) < audit.end]
    except (TypeError, KeyError, ValueError, AttributeError) as error:
        fail(f"Check the audit records and dates. {error}")
    # A file can contain tests or history without a complete list of primary events.
    # Preserve its gap evidence, but do not give the legacy metrics an empty list.
    if "period" in results:
        delivery, work, code = (lane if "records" in (lane or {}) else None for lane in lanes.values())
    starts = {name: coverage_start(lane, name) for name, lane in lanes.items()}
    facts = {"missingLanes": [name for name, lane in lanes.items() if lane is None],
             "notCoveredBefore": {name: start for name, start in starts.items() if start},
             # What a lane could not read, such as one product or one repository: the report lists each one.
             "notRead": {name: unreadable(lane) for name, lane in lanes.items() if unreadable(lane)},
             # What a platform cannot give at all, such as the date an item entered a board column.
             "notAvailable": {name: absent(lane) for name, lane in lanes.items() if absent(lane)}}
    parts = {key: {} for key in [*window.keys, AFTER]}

    def add(lane, groups, build):
        """Count one lane's records into each week. A week the lane's source does not reach is null, not zero."""
        for key in parts:
            found = build(groups.get(key, []))
            covered = key == AFTER or key >= starts[lane]
            parts[key].update(found if covered else dict.fromkeys(found))

    live, blind = [], False
    if delivery is not None:
        groups = window.group(unique(delivery, "delivery"), "finishedAt", "delivery", starts["delivery"])
        listed = delivery.get("products") or []
        # A source not read hides deployments: with no product list, or with every listed product unread, the
        # weekly delivery numbers are unknown, not zero.
        blind = bool(unreadable(delivery)) and (not listed or set(listed) <= unread_products(delivery))
        # One product not read leaves failures for the others only: the failure count is then unknown.
        failures_known = delivery.get("failuresChecked") and not unreadable(delivery)
        add("delivery", groups, lambda records: (dict.fromkeys if blind else dict)(
            deliveries(records, window, failures_known)))
        live = [r for r in inside(groups) if r.get("production")]
        covered = sum(1 for key in window.keys if key >= starts["delivery"])
        facts["delivery"] = delivery_facts(delivery, live, window, covered)
    if work is not None:
        groups = window.group(unique(work, "work"), "doneAt", "work", starts["work"])
        partial = bool(unreadable(work))  # a ticket query that failed or stopped at its limit: counts unknown
        add("work", groups, lambda records: (dict.fromkeys if partial else dict)(tickets(records, names)))
        facts["work"] = (dict.fromkeys if partial else dict)(work_facts(inside(groups)))
    if code is not None:
        weeks, large = code_weeks(folder, code, names, window, results)
        repo_unread = any(gap.get("repository") for gap in unreadable(code))
        if code.get("repositories") and not repo_unread:  # a repository not read: lines unknown, not partial
            add("code", {key: [people] for key, people in weeks.items()}, lambda found: code_total(found[0] if found else {}))
        pulls = window.group(unique(code, "code"), "mergedAt", "code", starts["code"])
        # A pull request list not read in full gives unknown cycle times and shares, never figures from a part.
        pulls_unread = bool(unreadable(code))  # a repository or the list not read in full: pull requests are a part
        add("code", pulls, lambda records: (dict.fromkeys if pulls_unread else dict)(
            {"prCycleHours": median([hours(r, window) for r in records])}))
        facts["code"] = code_facts(code, inside(pulls), large, window)
        missing = sum(r.get("openedAt") is None for r in inside(pulls))
        if missing:
            facts["notAvailable"].setdefault("code", []).append({"what": f"Opening times for {missing} requests"})
        if pulls_unread:
            facts["code"].update(dict.fromkeys(("pullRequests", "medianHoursOpen", "withoutOtherApproval",
                                                "withoutOtherApprovalSharePercent",
                                                "medianHoursOpenWithoutOtherApproval", "approvalNotRecorded")))
        # Lead time needs every release and every pull request: an unread source would match a change to the wrong one.
        if delivery is not None and not blind and not pulls_unread:
            # A pull request merged before the delivery data starts cannot be matched to its own release.
            reach = max(starts["code"], starts["delivery"])
            hidden = unread_products(delivery)
            listed = delivery.get("products") or []
            stray = sorted({str(r["product"]) for r in inside(pulls) if r.get("product")} - set(listed)) if listed else []
            if stray:
                fail("code.json: these pull requests name a product that 'products' does not list: " + ", ".join(stray))
            matched = [r for r in inside(pulls) if r.get("product") not in hidden
                       and window.local(r["mergedAt"], "pull request").date().isoformat() >= reach]
            shipped, waiting, unmatched = lead_times(matched, live, window, delivery.get("products") or ())
            add("code", shipped, lambda days: {"leadTimeDays": median(days)})
            facts["code"]["medianLeadTimeDays"] = median([days for key, found in shipped.items() if key != AFTER
                                                          for days in found])
            facts["code"]["mergedNotYetInProduction"] = waiting
            facts["code"]["leadTimeNotMeasured"] = unmatched
    after = parts.pop(AFTER)
    results["weeks"] = [dict(weekStart=key, **parts[key]) for key in sorted(parts)]
    results["afterWindow"] = dict({"from": (window.last + datetime.timedelta(days=1)).isoformat(),
                                   "through": window.latest.isoformat()}, **after) if window.latest else None
    results["facts"] = facts
    path.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(results['weeks'])} weeks to {path.name}"
          + (f"; no file for: {', '.join(facts['missingLanes'])}" if facts["missingLanes"] else ""))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    merge(pathlib.Path(sys.argv[1]))
