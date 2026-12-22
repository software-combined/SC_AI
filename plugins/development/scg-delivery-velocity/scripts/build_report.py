"""Rate a delivery velocity run against the benchmark and build its report.

Usage:  python3 -I build_report.py results.json --metrics [--benchmarks FILE] > metrics.json
        python3 -I build_report.py results.json report.html [--benchmarks FILE]

Reads results.json (written by the agent) and a benchmark file: the copy the
owner edited, or the one shipped with the skill. It works out each metric and
its band from the weekly counts, so the numbers in the report never depend on
an agent's arithmetic. Each metric and each signal is one card, in the groups
the benchmark names. Earlier runs for the same team are read from the sibling
run folders and shown as the trend. The page holds its own style and needs no
network. Standard library only. It never changes results.json; a file whose
totals do not add up stops the build with a clear error.

When results.json says "names": "anonymised", people show as Developer A, B
and so on. The build stops if any text in results.json, or in summary.md beside
it, still holds a part of a person's name or an email address.
"""
import argparse
import datetime
import html
import json
import pathlib
import re
import statistics
import sys
import unicodedata
from collections import Counter

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from trends import export, review  # noqa: E402

# This script sits in <plugin-root>/scripts; the skill folder holds the benchmark and the style.
SKILL = pathlib.Path(__file__).resolve().parent.parent / "skills" / "delivery-velocity"
# The fields an agent writes as prose, plus the names: the only text an anonymised report is checked for.
RETIRED = {"independent-review"}  # signals removed from the shipped benchmark; older owner copies still list them
PROSE = ("team", "scope", "summary", "overall", "people", "production", "sources", "actions", "signals",
         "topChanges", "peopleTop", "notChecked", "verification", "audit")
LETTERS = re.compile(r"[^\W\d_]+")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
TAG = {"good": "Good", "average": "Average", "bad": "Bad", "none": "No benchmark set", "not-measured": "Not checked"}
COLOUR = {"good": "green", "average": "amber", "bad": "red", "none": "na", "not-measured": "na"}
# Why a metric has its band, in words a reader who is not an engineer can follow. The tag already says when
# no benchmark is set, so that card adds nothing here.
BAND_LINE = {"good": "This meets the Good level.", "average": "This is between the Good level and the Bad level.",
             "bad": "This is worse than the Bad level.", "none": "",
             "not-measured": "The data for this number was not available."}
RECENT = 4  # weeks in the second line on a card, beside the value for the whole window
# These two are rated for each product, then the middle product is taken: a sum hides a product that never ships.
PER_PRODUCT = {"releases": "releasesPerWeek", "production-deployments": "deploymentsToProductionPerWeek"}
# These two are medians. merge.py works out one median over every record in the window, and the card shows that
# number. A median of the weekly medians is a different number, and is used only for the last weeks.
POOLED = {"pr-cycle-hours": ("code", "medianHoursOpen"), "lead-time-days": ("code", "medianLeadTimeDays")}
e = html.escape


def fail(message):
    print("build_report: " + message, file=sys.stderr)
    sys.exit(1)


def get(record, *keys):
    for key in keys:
        record = record.get(key) if isinstance(record, dict) else None
    return record


def total(mapping, field=None):
    return sum((v[field] if field else v) for v in (mapping or {}).values())


def check_counts(week, label, names):
    deployments, tickets, code = week.get("deployments"), week.get("tickets"), week.get("code")
    if deployments and (deployments["total"] != total(deployments.get("byEnvironment"))
                        or deployments["production"] > deployments["total"]):
        fail(f"{label}: deployments.total must equal the sum of byEnvironment and be at least production.")
    if tickets and not tickets["completed"] == total(tickets.get("byType")) == total(tickets.get("byPerson")):
        fail(f"{label}: tickets.completed must equal the sum of byType and the sum of byPerson.")
    if code and (code["added"] != total(code.get("byPerson"), "added")
                 or code["removed"] != total(code.get("byPerson"), "removed")):
        fail(f"{label}: code.added and code.removed must equal the sums of byPerson.")
    for name in [*(get(tickets, "byPerson") or {}), *(get(code, "byPerson") or {})]:
        if name not in names and not name.startswith("("):
            fail(f"{label}: '{name}' is not in 'people'. Use the exact name, or '(others)' or '(unassigned)'.")


def load(path, benchmark, need_summary):
    try:
        results = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        fail(f"cannot read {path}: {error}")
    for field in ("team", "generatedAt", "timeZone", "people", "weeks") + (("summary",) if need_summary else ()):
        if not results.get(field) and not (field == "people" and results.get("teamOnly") and results.get(field) == []):
            fail(f"results.json needs '{field}'.")
    verdict = results.get("overall")
    if need_summary and not (isinstance(verdict, dict) and verdict.get("band") in ("good", "average", "bad", "not-measured")
                             and verdict.get("line")):
        fail("results.json needs 'overall': a 'band' of good, average, bad or not-measured, and a reason in 'line'. "
             "Decide it from the cards that most affect customers and risk, not from a count of cards.")
    try:
        if instant(results["generatedAt"]).tzinfo is None:
            raise ValueError
    except (TypeError, ValueError):
        fail("generatedAt must be a date and time with a time zone offset, such as 2026-11-30T09:00:00+11:00.")
    try:
        names = [person["name"] for person in results["people"]]
        if len(set(names)) != len(names):
            fail("each person needs a different 'name'.")
        if need_summary and not results.get("teamOnly") and not all(person.get("context") for person in results["people"]):
            fail("each person needs a 'context' line that helps a reader judge their numbers.")
        for week in results["weeks"]:
            if datetime.date.fromisoformat(week["weekStart"]).weekday() != 0:
                fail(f"weekStart '{week['weekStart']}' must be a Monday.")
            check_counts(week, "week " + week["weekStart"], names)
        if results.get("afterWindow"):
            check_counts(results["afterWindow"], "afterWindow", names)
        credited = [name for item in results.get("topChanges", []) for name in item.get("people", [])]
        credited += [entry.get("person") for entry in results.get("peopleTop", [])]
        if not set(credited) <= set(names):
            fail(f"topChanges and peopleTop may name only people in 'people': {sorted(set(credited) - set(names))}.")
    except (KeyError, TypeError, ValueError) as error:
        fail(f"a person or a weekly record is missing a field or holds the wrong type: {error!r}.")
    if results.get("names", "named") not in ("named", "anonymised"):
        fail("'names' must be named or anonymised.")
    starts = [week["weekStart"] for week in results["weeks"]]
    if len(set(starts)) != len(starts):
        fail("each week may appear once in 'weeks'.")
    results["weeks"].sort(key=lambda week: week["weekStart"])
    known = {signal["id"] for signal in benchmark["signals"]}
    # A run written before a signal was retired may still rate it, or name it in an action: leave it out, never stop.
    results["signals"] = [signal for signal in results.get("signals", []) if signal.get("id") not in RETIRED]
    for action in results.get("actions", []):
        action["cardIds"] = [card_id for card_id in action.get("cardIds", []) if card_id not in RETIRED]
    for signal in results["signals"]:
        if signal.get("id") not in known or signal.get("band") not in ("good", "average", "bad", "not-measured"):
            fail(f"signal '{signal.get('id')}' needs an id from the benchmark and a band of good, average, bad or not-measured.")
        if not signal.get("line"):
            fail(f"signal '{signal['id']}' needs a plain one-line reason in 'line'.")
    cards = known | {rule["id"] for rule in benchmark["metrics"]}
    actions = results.get("actions", [])
    if len(actions) > 3 or not all(action.get("title") and action.get("firstStep")
                                   and set(action.get("cardIds", [])) <= cards for action in actions):
        fail("'actions' holds at most 3 actions. Each needs a 'title', a 'firstStep' and 'cardIds' from the benchmark.")
    if len(results.get("topChanges", [])) > 10:
        fail("topChanges holds at most 10 changes.")
    for entry in results.get("peopleTop", []):
        weeks = [item.get("week") for item in entry.get("changes", [])]
        by_week = results.get("topChangesByWeek") is True
        if by_week and None in weeks:  # a change with no week cannot be shown under its week
            fail(f"with 'topChangesByWeek': true, every change in peopleTop needs a 'week': {entry.get('person')}.")
        if max(map(weeks.count, weeks), default=0) > 3 if by_week else len(weeks) > 3:
            fail(f"peopleTop holds at most 3 changes for {entry.get('person')} over the window. With "
                 "'topChangesByWeek': true it holds at most 3 for each week.")
    if results.get("teamOnly"):
        results["names"] = "anonymised"
        results["peopleTop"] = []
        for item in results.get("topChanges", []):
            item.pop("people", None)
    if results.get("names") != "anonymised":
        return results
    summary = pathlib.Path(path).with_name("summary.md")
    if need_summary and not summary.is_file():
        fail("an anonymised report needs summary.md beside results.json, so it can be checked for names too.")
    return hide_names(results, summary.read_text(encoding="utf-8") if summary.is_file() else "")


def texts(value):
    """Every text value in a JSON structure, except machine values the agent cannot reword (dates and commit IDs).
    Field names are ours, so they are not checked."""
    if isinstance(value, dict):
        value = [item for key, item in value.items() if key not in ("week", "weekStart", "commit", "aliases")]
    if isinstance(value, list):
        return [text for item in value for text in texts(item)]
    return [value] if isinstance(value, str) else []


def plain(text):
    """Lower case with accents removed, so 'Álex' and 'alex' compare equal."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).casefold()


def leaks(text, people):
    """What could still identify a person: a full name, any part of a name of two letters or more, a listed
    alias such as a login, and anything shaped like an email address. Each must stand as a whole word."""
    text, terms = plain(text), set()
    for person in people:
        terms.add(plain(person["name"]))
        terms.update(part for part in LETTERS.findall(plain(person["name"])) if len(part) >= 2)
        terms.update(plain(alias) for alias in person.get("aliases", []) if len(alias) >= 2)
    found = [term for term in sorted(terms)
             if re.search(r"(?<![^\W_])" + r"\s+".join(map(re.escape, term.split())) + r"(?![^\W_])", text)]
    return found + (["an email address"] if EMAIL.search(text) else [])


def hide_names(results, summary):
    """Replace each person's name with Developer A, B and so on, and stop if any text could still identify someone.
    Only prose and names are checked: a time zone or a commit ID can hold a name by accident and cannot be reworded."""
    people = [dict(person) for person in results["people"]]
    names = [person["name"] for person in people]
    label = {name: "Developer " + (chr(65 + index) if index < 26 else str(index + 1)) for index, name in enumerate(names)}

    def relabel(value):
        if isinstance(value, dict):
            return {label.get(key, key): relabel(item) for key, item in value.items()}
        if isinstance(value, list):
            return [relabel(item) for item in value]
        return label.get(value, value) if isinstance(value, str) else value

    results.pop("identities", None)
    for commit in get(results, "facts", "code", "largeCommits") or []:
        commit.pop("subject", None)  # a commit message can name its author
    if get(results, "facts", "delivery"):
        results["facts"]["delivery"].pop("releaseDaysByPerson", None)  # may name a person outside the team
    results = relabel(results)
    code, delivery = (get(results, "facts", lane) or {} for lane in ("code", "delivery"))
    prose = [results.get(field) for field in PROSE] + [code.get("largeCommits"), code.get("repositoriesLeftOut"),
                                                         get(results, "facts", "notRead"),
                                                         get(results, "facts", "notAvailable")]
    # The report also prints these names, which come from the platform: an environment can be 'alex-sandbox'.
    printed = [delivery.get("releasesByProduct"), delivery.get("productionRunsByTrigger")]
    for week in [*results["weeks"], results.get("afterWindow") or {}]:
        printed += [get(week, "deployments", "byEnvironment"), get(week, "tickets", "byType")]
    labels = [str(key) for names in printed for key in (names or {})]
    for where, text in (("results.json", "\n".join(texts(prose) + labels)), ("summary.md", summary)):
        found = leaks(text, people)
        if found:
            fail(f"an anonymised report must not identify anyone, but {where} still holds: {', '.join(found)}. "
                 "Rewrite that text, and remove a link or a scope line that holds a name. If the name is in an "
                 "environment or a product, give that a neutral name in the lane file and run merge.py again.")
    return results


def mean(values):
    return sum(values) / len(values)


def share(pairs):
    part, whole = sum(p for p, _ in pairs), sum(w for _, w in pairs)
    return 100 * part / whole if whole else None


def bugs(week, people):
    tickets = week.get("tickets")
    return (tickets["byType"].get("bug", 0), tickets["completed"]) if tickets else None


def failures(week, people):
    failed = get(week, "deployments", "failed")
    return None if failed is None else (failed, week["deployments"]["production"])


def team_only(part, count):
    """A per-person rate over the people on the team: work under '(others)' or '(unassigned)' is left out."""
    def pick(week, people):
        mine = get(week, part, "byPerson")
        return None if mine is None or not people else sum(count(v) for name, v in mine.items() if not name.startswith("(")) / people
    return pick


# Each metric: what to read from one week (None when that week has no data), and how to join the weeks.
METRICS = {
    "production-deployments": (lambda w, n: get(w, "deployments", "production"), mean),
    "releases": (lambda w, n: w.get("releases"), mean),
    "all-deployments": (lambda w, n: get(w, "deployments", "total"), mean),
    "tickets-per-person": (team_only("tickets", lambda done: done), mean),
    "bug-share": (bugs, share),
    "lines-changed-per-person": (team_only("code", lambda lines: lines["added"] + lines["removed"]), mean),
    "lead-time-days": (lambda w, n: w.get("leadTimeDays"), statistics.median),
    "change-failure-rate": (failures, share),
    "pr-cycle-hours": (lambda w, n: w.get("prCycleHours"), statistics.median),
}


def instant(stamp):
    return datetime.datetime.fromisoformat(stamp)


def band(rule, value):
    if value is None:
        return "not-measured"
    if rule.get("good") is None or rule.get("bad") is None:
        return "none"
    if rule["higherIsBetter"]:
        return "good" if value >= rule["good"] else "bad" if value < rule["bad"] else "average"
    return "good" if value <= rule["good"] else "bad" if value > rule["bad"] else "average"


def rate(results, benchmark):
    """Every benchmark metric for one run, over the whole window: the same period as the tables in the report.
    'recent' is the same number for the last few weeks. 'basis' says what the value is: 'window' for the team,
    'product' for the middle product, or 'sum' when the products are not listed."""
    delivery = get(results, "facts", "delivery") or {}
    rated = []
    for rule in benchmark["metrics"]:
        if rule["id"] not in METRICS:
            fail(f"the benchmark names an unknown metric '{rule['id']}'.")
        pick, join = METRICS[rule["id"]]
        size = 0 if results.get("teamOnly") and not results.get("rosterVerified") else len(results["people"])
        weekly = [pick(week, size) for week in results["weeks"]]
        values = [v for v in weekly if v is not None]
        value = join(values) if values else None
        # The last calendar weeks of the window, not the last weeks that have data: a week with no value stays out.
        latest = [v for v in weekly[-RECENT:] if v is not None]
        recent = join(latest) if latest and len(weekly) > RECENT else None
        item = {"id": rule["id"], "name": rule["name"], "unit": rule["unit"], "weeks": len(values), "basis": "window"}
        if rule["id"] in PER_PRODUCT:
            field = PER_PRODUCT[rule["id"]]
            rates = [product[field] for product in (delivery.get("releasesByProduct") or {}).values()
                     if product.get(field) is not None]
            listed = delivery.get("releasesByProduct")
            item["basis"] = "product" if rates else "sum"
            if listed and not rates:  # products are listed, but none could be read: not measured, never the sum
                value, recent, item["basis"] = None, None, "product"
            if rates:  # median_low is a rate that one product has: an average of two middle rates is a rate none reached
                value, recent = statistics.median_low(rates), None
                item.update(weeks=delivery.get("weeksCovered"), products=len(rates))
        pooled = get(results, "facts", *POOLED.get(rule["id"], ("",)))
        if value is not None and pooled is not None:
            value = pooled  # the median of every record in the window, the number the card's evidence quotes
        item.update(value=None if value is None else round(value, 2), band=band(rule, value),
                    recent=None if recent is None else round(recent, 2))
        rated.append(item)
    return rated


def earlier_runs(path, results, benchmark):
    """Earlier runs for the same team, oldest first, read from the sibling run folders."""
    runs = []
    here = pathlib.Path(path).resolve()
    for other in sorted(here.parent.parent.glob("*/results.json")):
        if other.resolve() == here:
            continue
        try:
            run = json.loads(other.read_text(encoding="utf-8"))
            if run.get("team") != results["team"] or not instant(run["generatedAt"]) < instant(results["generatedAt"]):
                continue
            if not run["weeks"]:  # a run that stopped before counting has no trend to show
                continue
            run["weeks"].sort(key=lambda week: week["weekStart"])
            run["rated"] = rate(run, benchmark)
            runs.append(run)
        except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
            print(f"build_report: skipped an earlier run that could not be read: {other.parent.name}", file=sys.stderr)
    return sorted(runs, key=lambda run: instant(run["generatedAt"]))


def num(value, unit=""):
    if value is None:
        return "n/a"
    if abs(value) >= 100 or float(value).is_integer():
        text = f"{value:,.0f}"
    elif abs(value) >= 10:
        text = f"{value:,.1f}"
    else:
        text = f"{value:,.2f}"
    return text + ("%" if unit == "%" else f" {unit}" if unit else "")


def when(stamp):
    """Show an ISO date or timestamp as '23 Nov 2026'."""
    try:
        moment = datetime.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return str(stamp)
    return f"{moment.day} {moment:%b %Y}"


def eastern(stamp):
    """Show a timestamp in Australian Eastern time, as '30 November 2026, 09:00 AEDT'."""
    moment = instant(stamp)
    try:
        import zoneinfo
        moment = moment.astimezone(zoneinfo.ZoneInfo("Australia/Sydney"))
        return f"{moment.day} {moment:%B %Y, %H:%M} {moment.tzname()}"
    except Exception:  # a host with no time zone data: show the time with its own offset
        return f"{moment.day} {moment:%B %Y, %H:%M} (UTC{moment:%z})"


def tag(name):
    return f'<span class="tag tag-{COLOUR[name]}">{TAG[name]}</span>'


def link(url, text):
    safe = isinstance(url, str) and url.startswith(("https://", "http://"))
    return f'<a href="{e(url)}" rel="noreferrer">{e(text)}</a>' if safe else e(text)


def spread(counts):
    """Counts as text, largest first: 'dev 60, test 24, production 2'."""
    return ", ".join(f"{e(name)} {num(count)}" for name, count in sorted((counts or {}).items(), key=lambda item: -item[1]))


def tally(weeks, part, split):
    totals = Counter()
    for week in weeks:
        totals.update(get(week, part, split) or {})
    return spread(totals)


def fact_lines(results):
    """The counts and shares from merge.py, as plain lines for the evidence of the card each one supports."""
    facts = results.get("facts") or {}
    delivery, work, code = (facts.get(name) or {} for name in ("delivery", "work", "code"))
    kinds, checks = work.get("kindSharePercent") or {}, delivery.get("prChecks") or {}
    production = results.get("production") or {}
    lines = {}

    def add(card_ids, line):
        for card_id in card_ids.split():
            lines.setdefault(card_id, []).append(line)

    if production.get("rule"):
        add("production-deployments releases",
            f'Production means: {e(production["rule"])} ({e(production.get("confidence", "Unverified"))}).')
    environments = tally(results["weeks"], "deployments", "byEnvironment")
    if environments:
        add("all-deployments", f"Deployments by environment: {environments}.")
    ticket_types = tally(results["weeks"], "tickets", "byType")
    if ticket_types:
        add("bug-share", f"Tickets done by type: {ticket_types}.")
    products = delivery.get("releasesByProduct") or {}
    if products:  # each product, with zero for one that did not reach customers: the number a sum would hide
        def each(field):  # a product that could not be read has no number: it says so, and is never zero
            known = spread({name: product[field] for name, product in products.items() if product[field] is not None})
            unread = [f"{e(name)} not checked" for name, product in products.items() if product[field] is None]
            return ", ".join(filter(None, [known, *unread])) + "."
        add("releases release-cadence-gap", "Releases for each product in the window: " + each("releases"))
        add("production-deployments", "Deployments to production for each product in the window: "
            + each("deploymentsToProduction"))
    if delivery.get("productionRunsByTrigger"):
        add("production-deployments release-concentration",
            f'Deployments to production, by how they started: {spread(delivery["productionRunsByTrigger"])}.')
    if delivery.get("releaseDaysByPerson"):
        add("release-concentration", f'Releases, by the person who started them: {spread(delivery["releaseDaysByPerson"])}.')
    if code.get("mergedNotYetInProduction") is not None:
        add("lead-time-days release-cadence-gap",
            f'Merged pull requests not in production by the end of the window: {num(code["mergedNotYetInProduction"])}.')
    if code.get("leadTimeNotMeasured"):
        add("lead-time-days", f'Pull requests with no product, so no lead time: {num(code["leadTimeNotMeasured"])}.')
    if code.get("withoutOtherApprovalSharePercent") is not None:
        add("pr-cycle-hours",
            f'Pull requests merged with no approval from a second person: {num(code["withoutOtherApproval"])} '
            f'({num(code["withoutOtherApprovalSharePercent"], "%")}). They stayed open for a median of '
            f'{num(code["medianHoursOpenWithoutOtherApproval"], "hours")}. The median for all pull requests is '
            f'{num(code["medianHoursOpen"], "hours")}.')
    if checks.get("failedSharePercent") is not None:
        add("pr-validation", f'Checks on pull requests: {num(checks["runs"])} ran and {num(checks["failed"])} failed '
                             f'({num(checks["failedSharePercent"], "%")}).')
    if work.get("completed"):
        add("reopen-rate", f'Tickets reopened: {num(work["reopened"])} of {num(work["completed"])} tickets done '
                           f'({num(work["reopenedSharePercent"], "%")}).')
        add("estimation", f'Tickets with an estimate: {num(work["withEstimate"])} of {num(work["completed"])} tickets done '
                          f'({num(work["estimateSharePercent"], "%")}).')
    if work.get("medianDaysWaitingForTesting") is not None:
        add("qa-hand-off", f'Median time that a ticket waits for testing: {num(work["medianDaysWaitingForTesting"], "days")}.')
    if any(share is not None for share in kinds.values()):
        add("ticket-granularity",
            f'Tickets judged meaningful: {num(kinds.get("meaningful"), "%")}. Upkeep: {num(kinds.get("upkeep"), "%")}. '
            f'Trivial: {num(kinds.get("trivial"), "%")}. Not judged: {num(work["byKind"]["notJudged"])}.')
    for commit in code.get("largeCommits", []):
        add("lines-changed-per-person",
            f'Large commit, included in the count: {e(commit.get("repository", ""))} {e(commit.get("commit", ""))}, '
            f'week from {e(when(commit.get("weekStart")))}, {e(commit.get("person", ""))}, +{num(commit.get("added"))} / '
            f'-{num(commit.get("removed"))}. {e(commit.get("subject", ""))}')
    for repository in code.get("repositoriesLeftOut", []):
        add("lines-changed-per-person", f'Repository not counted: {e(repository.get("name", ""))}. {e(repository.get("why", ""))}')
    for gap in (facts.get("notRead") or {}).get("code", []):
        if gap.get("repository"):
            add("lines-changed-per-person", f'Repository not checked, so its lines are not in the count: {e(gap["repository"])}.')
    return lines


def limits(rule):
    """The benchmark for a metric, in one or two plain sentences."""
    if rule.get("good") is None or rule.get("bad") is None:
        return "To rate this number, put your limits in the benchmark file."
    more, less = ("or more", "less than") if rule["higherIsBetter"] else ("or less", "more than")
    return f'Good: {num(rule["good"], rule["unit"])} {more}. Bad: {less} {num(rule["bad"], rule["unit"])}.'


def benchmark_table(benchmark):
    """Every metric's limits and their source in one place, so the owner can see what each band rests on."""
    sources = {source["id"]: source.get("name", source["id"]) for source in benchmark.get("sources", [])}
    rows = []
    for rule in benchmark["metrics"]:
        more, less = ("or more", "less than") if rule.get("higherIsBetter") else ("or less", "more than")
        unset = rule.get("good") is None or rule.get("bad") is None
        good = "Set your own" if unset else f'{num(rule["good"], rule["unit"])} {more}'
        bad = "Set your own" if unset else f'{less} {num(rule["bad"], rule["unit"])}'
        source = "None: set your own limits" if unset else sources.get(rule.get("basis"), rule.get("basis", ""))
        rows.append(f'<tr><th scope="row">{e(rule["name"])}</th><td>{e(good)}</td><td>{e(bad)}</td>'
                    f'<td>{e(source)}</td></tr>')
    return ('<section><div class="dim-head"><h2>Benchmarks used</h2></div><p class="dim-summary">Edit the limits in '
            'your copy of the benchmark file. A value between good and bad is average.</p><div class="scroll"><table>'
            '<thead><tr><th scope="col">Metric</th><th scope="col">Good</th><th scope="col">Bad</th>'
            f'<th scope="col">Source</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>')


def card(name, band, value, line, descriptor, evidence):
    """One card, in the shape of the readiness report: name, band, reason, benchmark, and evidence behind a control.
    'value' is a number and the period it covers, for a metric."""
    proof = "".join(f"<p>{item}</p>" for item in evidence if item) or "<p>No evidence was recorded.</p>"
    number, period = value or ("", "")
    score = (f'<span class="value">{number}</span>' if number else "") + tag(band)
    # A card that was not checked shows no benchmark line: a "Good:" limit there reads as if it had been rated.
    limit = f'<p class="level-text muted">{descriptor}</p>' if band != "not-measured" else ""
    return (f'<article class="card card-{COLOUR[band]}"><h3>{e(name)}</h3><div class="score">{score}</div>'
            + (f'<p class="muted">{period}</p>' if period else "")
            + f'<p>{line}</p>{limit}<details><summary>Evidence</summary>{proof}</details></article>')


def metric_card(item, rule, source, previous, facts):
    before = next((m for m in previous["rated"] if m["id"] == item["id"]), None) if previous else None
    evidence = [before and (f'Earlier run ({e(when(previous["generatedAt"]))}): {num(before["value"], item["unit"])}, '
                            f'{TAG[before["band"]]}.'),
                *facts,
                source.get("name") and (f'Benchmark source: {link(source.get("url"), source["name"])}'
                                        + (f', checked {e(when(source["checked"]))}.' if source.get("checked") else ".")
                                        + (f' {e(source["howChecked"])}' if source.get("howChecked") else "")),
                e(rule.get("note", ""))]
    how, value = "", None
    if item["value"] is not None:  # every value says which weeks it covers, so a card and a table can be compared
        weeks = f'{item["weeks"]} week' + ("" if item["weeks"] == 1 else "s")
        period = f'Whole window: {weeks} with data.'
        if item["basis"] == "product":
            how = (f'We rank {item["products"]} product rates and use the middle one. '
                   'For an even number, we use the lower middle rate. See the deployment table for team totals.'
                   if item["products"] > 1 else "This is the rate of the one product that was checked.")
            period = f'Middle product, whole window: {weeks}.'
        elif item["basis"] == "sum":
            how = "This is the sum for all products. It is not rated for each product."
        if item.get("recent") is not None:
            period += f' Last {RECENT} weeks: {num(item["recent"], item["unit"])}.'
        value = (num(item["value"], item["unit"]), period)
    line = " ".join(filter(None, [e(rule.get("meaning", "")), how, BAND_LINE[item["band"]]]))
    title = rule["name"] + (" per product" if item["basis"] == "product" and item.get("products", 0) > 1 else "")
    return card(title, item["band"], value, line, e(limits(rule)), evidence)


def signal_card(rule, signal, facts):
    if signal is None:
        return card(rule["name"], "not-measured", None, "This card was not rated.", f'Good: {e(rule["good"])}', facts)
    level = signal["band"] if signal["band"] in ("good", "average", "bad") else "good"
    evidence = [e(signal.get("evidence", "")), *facts,
                signal.get("confidence") and f'Confidence: {e(signal["confidence"])}.']
    return card(rule["name"], signal["band"], None, e(signal["line"]), f'{TAG[level]}: {e(rule[level])}', evidence)


def checked_cell(value, text=None):
    """A table cell. A source that could not be read for the week says so, and never shows as zero."""
    return f'<td>{"not checked" if value is None else text or num(value)}</td>'


def week_cells(week):
    tickets, code = week.get("tickets"), week.get("code")
    bug_share = share([(tickets["byType"].get("bug", 0), tickets["completed"])]) if tickets else None
    cells = [get(week, "deployments", "total"), get(week, "deployments", "production"), week.get("releases"),
             get(week, "tickets", "completed")]
    lines = [get(week, "code", "added"), get(week, "code", "removed"), code["added"] - code["removed"] if code else None]
    return ("".join(map(checked_cell, cells)) + checked_cell(tickets, num(bug_share, "%"))
            + "".join(map(checked_cell, lines)))


def weekly_table(results, runs):
    """One row for each week. Weeks that only an earlier run holds come first, so the table shows the trend."""
    own = {week["weekStart"] for week in results["weeks"]}
    older = {}
    for run in runs:  # a later run replaces an earlier run's count for the same week
        older.update({week["weekStart"]: week for week in run["weeks"] if week["weekStart"] not in own})
    rows, last = [], None
    for week in sorted([*older.values(), *results["weeks"]], key=lambda week: week["weekStart"]):
        day = datetime.date.fromisoformat(week["weekStart"])
        if last and (day - last).days > 7:
            rows.append(f'<tr class="gap"><td colspan="9">No data for {(day - last).days // 7 - 1} weeks</td></tr>')
        mark = "" if week["weekStart"] in own else ' <span class="muted">(earlier run)</span>'
        rows.append(f'<tr><th scope="row">{e(when(week["weekStart"]))}{mark}</th>{week_cells(week)}</tr>')
        last = day
    part = results.get("afterWindow")
    if part:  # counted apart and never rated: the last week may not be complete
        span = f'{e(when(part.get("from")))} to {e(when(part.get("through")))}'
        rows.append(f'<tr class="partial"><th scope="row">After the window: {span}</th>{week_cells(part)}</tr>')
    head = "".join(f'<th scope="col">{name}</th>' for name in (
        "Week from", "Deployments", "Deployments to production", "Releases", "Tickets done", "Bug share",
        "Lines added", "Lines removed", "Net lines"))
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def people_table(results):
    """One row for each person, with the context that changes what the numbers mean, and one row for the team."""
    weeks = results["weeks"]
    done = [get(week, "tickets", "byPerson") for week in weeks if week.get("tickets")]
    code = [get(week, "code", "byPerson") for week in weeks if week.get("code")]
    other = {identity.get("person"): identity.get("aliases", []) for identity in results.get("identities", [])}

    def row(label, names, css=""):
        tickets = sum(found.get(name, 0) for found in done for name in names) if done else None
        added = sum(found.get(name, {}).get("added", 0) for found in code for name in names) if code else None
        removed = sum(found.get(name, {}).get("removed", 0) for found in code for name in names) if code else None
        cells = [tickets, None if tickets is None else tickets / len(done), added, removed,
                 None if added is None else added - removed]
        return f'<tr{css}><th scope="row" class="who">{label}</th>{"".join(map(checked_cell, cells))}</tr>'

    rows, everyone = [], set()
    for person in results["people"]:
        names = ", ".join(other.get(person["name"], []))
        also = f' <span class="muted">Other names in the code: {e(names)}.</span>' if names else ""
        label = f'<span class="person">{e(person["name"])}</span><span class="muted">{e(person["context"])}</span>{also}'
        rows.append(row(label, [person["name"]]))
        everyone.add(person["name"])
    extra = sorted({name for found in [*done, *code] for name in found} - everyone)  # '(others)', '(unassigned)'
    rows += [row(e(name), [name]) for name in extra]
    rows.append(row("Team", [*everyone, *extra], ' class="total"'))
    head = "".join(f'<th scope="col">{name}</th>' for name in (
        "Person", "Tickets done", "Tickets done each week", "Lines added", "Lines removed", "Net lines"))
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def change(item, people=True):
    """One change in a list. The team list names the people. A person's own list names the week, when it has one."""
    if people:
        note = e(", ".join(item.get("people", [])))
    else:
        note = f'week from {e(when(item["week"]))}' if item.get("week") else ""
    return (f'<li><strong>{link(item.get("url"), item.get("title", ""))}</strong>'
            + (f' <span class="muted">({note})</span>' if note else "") + f'<p>{e(item.get("reason", ""))}</p></li>')


def not_checked(results):
    facts = results.get("facts") or {}
    notes = [e(note) for note in results.get("notChecked", [])]
    notes += [f"The {e(lane)} data was not available." for lane in facts.get("missingLanes", [])]
    notes += [f"The {e(lane)} data starts on {e(when(day))}. The weeks before that date are not checked."
              for lane, day in (facts.get("notCoveredBefore") or {}).items()]
    for lane, gaps in (facts.get("notRead") or {}).items():  # one product or one repository that could not be read
        notes += [f'{e(gap.get("what") or gap.get("product") or gap.get("repository") or "One source")}: '
                  + (f'the {e(lane)} query stopped at its limit, so the data is incomplete.' if gap.get("why") == "limit"
                     else f'the {e(lane)} data could not be read.') for gap in gaps]
    for lane, gaps in (facts.get("notAvailable") or {}).items():  # a thing the platform does not hold
        notes += [f'{e(gap.get("what") or gap.get("product") or gap.get("repository") or "One item")}: '
                  f'the platform does not hold this, so the {e(lane)} data leaves it out.' for gap in gaps]
    return "".join(f"<li>{note}</li>" for note in notes)


def checked(verification, sources):
    """The fact check from results.json: who checked, what held, and each change or rejected suggestion."""
    items = "".join(f'<li>{e(s.get("lane", ""))}: {link(s.get("url"), s.get("platform", ""))}, read through {e(s.get("route", ""))}. '
                    f'{e(s.get("scope", ""))}</li>' for s in sources)
    read = f'<p>The data came from these sources.</p><ul class="notes">{items}</ul>' if items else ""
    if not isinstance(verification, dict):
        return f'<div class="panel"><h3>Fact check</h3><p>No fact check was recorded.</p>{read}</div>'
    who = "A second agent" if verification.get("checkedBy") == "subagent" else "The agent that collected the data"
    changed, rejected = verification.get("changed") or [], verification.get("rejected") or []
    rows = [f'<li>{e(str(c.get("item", "")))}: {e(str(c.get("from", "")))} to {e(str(c.get("to", "")))}. '
            f'{e(str(c.get("why", "")))}</li>' for c in changed]
    rows += [f'<li>{e(str(r.get("item", "")))}: suggestion not accepted. {e(str(r.get("why", "")))}</li>' for r in rejected]
    return (f'<div class="panel"><h3>Fact check</h3><p>{who} checked {e(str(verification.get("checked", "?")))} facts '
            f'against the source: {e(str(verification.get("held", "?")))} held, {len(changed)} changed, '
            f'{len(rejected)} suggestions not accepted.</p>'
            + (f'<ul class="notes">{"".join(rows)}</ul>' if rows else "") + read + "</div>")


def render(results, benchmark, rated, runs):
    rules = {rule["id"]: rule for rule in benchmark["metrics"]}
    sources = {source["id"]: source for source in benchmark["sources"]}
    signals = {signal["id"]: signal for signal in results.get("signals", [])}
    names = {rule["id"]: rule["name"] for rule in [*benchmark["metrics"], *benchmark["signals"]]}
    facts, previous = fact_lines(results), runs[-1] if runs else None
    bands = [m["band"] for m in rated] + [s["band"] for s in signals.values()]
    whole = results["overall"]["band"]  # a judgement with a reason: a count of cards hides the few that matter most
    tiles = (f'<div class="tile tile-{COLOUR[whole]}">'
             f'<span class="tile-number">{TAG[whole]}</span><span class="tile-label">Overall</span></div>'
             + "".join(f'<div class="tile tile-{COLOUR[name]}"><span class="tile-number">{bands.count(name)}</span>'
                       f'<span class="tile-label">{TAG[name]}</span></div>' for name in ("good", "average", "bad")))
    actions = "".join(
        f'<li><strong>{e(a.get("title", ""))}</strong> '
        f'<span class="muted">({e(", ".join(names[card] for card in a.get("cardIds", [])))})</span>'
        f'<p>{e(a.get("firstStep", ""))}</p></li>' for a in results.get("actions", []))
    groups = ""
    for group in benchmark["groups"]:
        cards = [metric_card(m, rules[m["id"]], sources.get(rules[m["id"]]["basis"], {}), previous, facts.get(m["id"], []))
                 for m in rated if rules[m["id"]]["group"] == group["name"]]
        cards += [signal_card(rule, signals.get(rule["id"]), facts.get(rule["id"], []))
                  for rule in benchmark["signals"] if rule["group"] == group["name"]]
        groups += (f'<section><div class="dim-head"><h2>{e(group["name"])}</h2></div>'
                   f'<p class="dim-summary">{e(group["summary"])}</p><div class="cards">{"".join(cards)}</div></section>')
    top = "".join(change(item) for item in results.get("topChanges", []))
    per_person = "".join(f'<article class="card card-na"><h3>{e(p.get("person", ""))}</h3><ol>'
                         f'{"".join(change(item, people=False) for item in p.get("changes", []))}</ol></article>'
                         for p in results.get("peopleTop", []))
    each = "Top 3 for each person in each week" if results.get("topChangesByWeek") is True else "Top 3 for each person"
    notes = not_checked(results)
    first = datetime.date.fromisoformat(results["weeks"][0]["weekStart"])
    last = datetime.date.fromisoformat(results["weeks"][-1]["weekStart"]) + datetime.timedelta(days=6)
    window = f'Full weeks from {when(first.isoformat())} to {when(last.isoformat())} ({len(results["weeks"])} weeks)'
    shown = "Names hidden" if results.get("names") == "anonymised" else "Names shown"
    style = (SKILL / "assets" / "report.css").read_text(encoding="utf-8")
    people = '' if results.get("teamOnly") else (
        '<section><div class="dim-head"><h2>People</h2></div><p class="dim-summary">These numbers show activity. '
        'They do not show the value of a person’s work.</p>' + people_table(results) + '</section>')
    return f"""<!doctype html>
<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Delivery: {e(results["team"])}</title><style>{style}</style>
<script>document.documentElement.dataset.theme=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'</script></head>
<body><a class="skip" href="#results">Skip to results</a><div class="shell">
<header><div class="mast"><span>Software Combined</span><button type="button" onclick="var r=document.documentElement;r.dataset.theme=r.dataset.theme==='dark'?'light':'dark'">Light or dark</button></div>
<h1>Delivery: {e(results["team"])}</h1><p class="lead">{e(results["summary"])}</p><p><strong>Overall: {TAG[whole]}.</strong> {e(results["overall"]["line"])}</p>
<p class="context"><span>{e(window)}</span><span>Time zone: {e(results["timeZone"])}</span>{f'<span>{e(results["scope"])}</span>' if results.get("scope") else ''}<span>Report made: {e(eastern(results["generatedAt"]))}</span><span>{shown}</span></p></header>
<main id="results">{review(results.get("audit"))}<div class="tiles">{tiles}</div>
{f'<div class="panel actions-panel"><h3>Top actions</h3><ol class="actions">{actions}</ol></div>' if actions else ''}
{groups}
<section><div class="dim-head"><h2>Week by week</h2></div><p class="dim-summary">A deployment puts a version into one environment. A release is one product that reaches production on one day.</p>{weekly_table(results, runs)}</section>
{people}
{f'<section><div class="dim-head"><h2>Top 10 changes</h2></div><div class="panel"><ol class="actions">{top}</ol></div></section>' if top else ''}
{f'<section><div class="dim-head"><h2>{each}</h2></div><div class="cards">{per_person}</div></section>' if per_person else ''}
{benchmark_table(benchmark)}
{f'<div class="panel"><h3>Not checked</h3><ul class="notes">{notes}</ul></div>' if notes else ''}
{checked(results.get("verification"), results.get("sources", []))}
</main><footer>Each card shows Good, Average or Bad from the limits in the benchmark file. The overall band is a judgement from the cards that most affect customers and risk. Its reason is below the summary. Benchmark: {e(benchmark["id"])}, from the file {e(benchmark.get("file", "benchmarks.json"))}, updated {e(when(benchmark["updated"]))}.</footer></div></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description="Rate a delivery velocity run and build its report.")
    parser.add_argument("results")
    parser.add_argument("report", nargs="?")
    parser.add_argument("--metrics", action="store_true", help="print the rated metrics as JSON and build no report")
    parser.add_argument("--benchmarks", default=str(SKILL / "references" / "benchmarks.json"))
    args = parser.parse_args()
    if bool(args.report) == args.metrics:
        parser.error("give a report path, or --metrics, not both")
    try:
        benchmark = json.loads(pathlib.Path(args.benchmarks).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        fail(f"cannot read the benchmark file: {error}")
    # The footer names the file that set the bands: its folder and name, never the full path on this machine.
    benchmark["file"] = "/".join(pathlib.Path(args.benchmarks).resolve().parts[-2:])
    groups = {group.get("name") for group in benchmark.get("groups", [])}
    if any(rule.get("group") not in groups for rule in [*benchmark["metrics"], *benchmark["signals"]]):
        fail("each metric and signal in the benchmark file needs a 'group' that 'groups' lists. "
             "Copy 'groups' and each 'group' from the benchmark file shipped with the skill.")
    # A signal retired in a later version stays in an owner's older copy: leave it out, so no empty card shows.
    benchmark["signals"] = [rule for rule in benchmark.get("signals", []) if rule.get("id") not in RETIRED]
    # An owner's copy made before a plugin update can lack a newer metric or signal: say so, never drop its card.
    shipped = json.loads((SKILL / "references" / "benchmarks.json").read_text(encoding="utf-8"))
    missing = sorted({r["id"] for kind in ("metrics", "signals") for r in shipped[kind]}
                     - {r.get("id") for kind in ("metrics", "signals") for r in benchmark.get(kind, [])})
    if missing:
        fail("the benchmark file lacks " + ", ".join(missing) + ". Copy each one, with its 'group', from the "
             "benchmark file shipped with the skill, and keep your own limits.")
    results = load(args.results, benchmark, need_summary=not args.metrics)
    rated = rate(results, benchmark)
    runs = earlier_runs(args.results, results, benchmark)
    if args.metrics:
        earlier = [{"generatedAt": run["generatedAt"], "metrics": run["rated"]} for run in runs]
        json.dump({"benchmark": benchmark["id"], "benchmarkUpdated": benchmark["updated"], "metrics": rated,
                   "earlierRuns": earlier}, sys.stdout, indent=1)
        print()
        return 0
    path = pathlib.Path(args.report)
    page = render(results, benchmark, rated, runs)
    if results.get("audit"):
        export(path, results["audit"])
    path.write_text(page, encoding="utf-8")
    print("Wrote " + args.report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
