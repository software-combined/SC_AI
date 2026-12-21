"""Build the codebase AI readiness report as one self-contained HTML file.

Usage:  python3 -I build_report.py results.json report.html [--require-targets]

Reads results.json (written by the agent) and the skill's framework.json.
The page holds its own style, needs no network, and works in light and dark
mode, on a phone and in print. Standard library only. It never changes
results.json; an invalid file stops the build with a clear error.
"""
import argparse
import datetime
import html
import json
import pathlib
import re
import sys

# Isolated Python omits the script directory. Load only the bundled helper.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from report_targets import (  # noqa: E402
    SKILL, checklist, load_framework, progress_summary, related_findings, valid_score, validate_target,
)

COLOUR = {1: "red", 2: "red", 3: "amber", 4: "green", 5: "green"}
WORD = {"red": "Red", "amber": "Amber", "green": "Green", "na": "Not applicable", "nc": "Not checked"}
e = html.escape


def fail(message):
    print("build_report: " + message, file=sys.stderr)
    sys.exit(1)


def validate_interface_review(review):
    if not isinstance(review, dict) or not all(isinstance(review.get(key), str) for key in ("scope", "coverage")):
        fail("interfaceReview needs scope and coverage text.")
    findings = review.get("findings")
    if not isinstance(findings, list):
        fail("interfaceReview needs a findings list.")
    for finding in findings:
        if not isinstance(finding, dict) or not all(
            isinstance(finding.get(key), str) for key in ("title", "evidence", "fix")
        ):
            fail("Each interfaceReview finding needs title, evidence and fix text.")
        if finding.get("severity") not in ("High", "Medium", "Low"):
            fail("Each interfaceReview finding needs a severity of High, Medium or Low.")


def validate_findings(findings, codes):
    if not isinstance(findings, list):
        fail("findings must be a list.")
    seen = set()
    for finding in findings:
        if not isinstance(finding, dict) or not all(
            isinstance(finding.get(key), str) and finding[key].strip()
            for key in ("id", "title", "evidence", "status", "plan", "doneWhen")
        ):
            fail("Each findings entry needs id, title, evidence, status, plan and doneWhen text.")
        if finding["id"] in seen:
            fail("findings needs a unique id for each entry.")
        seen.add(finding["id"])
        related = finding.get("itemCodes")
        if not isinstance(related, list) or not related or not all(
            isinstance(code, str) and code in codes for code in related
        ):
            fail("Each findings entry needs one or more valid question codes.")
        if finding["status"] not in ("open", "blocked", "verified"):
            fail("Each findings entry needs a status of open, blocked or verified.")
        if not re.fullmatch(r"plans/(?:[a-z0-9-]+/){2}[0-9]{3}-[a-z0-9-]+\.md", finding["plan"]):
            fail("Each findings plan must follow plans/domain/subdomain/NNN-name.md.")


def validate_audit(results, answers, folder, framework):
    for field in ("measurementVersion", "fileSelection"):
        if not isinstance(results.get(field), str) or not results[field].strip():
            fail(f"New audits need {field}.")
    if results["measurementVersion"] != framework["measurementVersion"]:
        fail("Remeasure with the current skill. The measurementVersion does not match.")
    if results.get("frameworkId") != framework["id"]:
        fail("Use the current frameworkId.")
    for code, answer in answers.items():
        for field in ("reason", "evidence"):
            if not isinstance(answer.get(field), str) or not answer[field].strip():
                fail(f"question {code} needs {field}.")
        if answer["answer"]["kind"] == "unanswered" and not answer["evidence"].startswith("Not checked:"):
            fail(f"question {code} needs a Not checked: reason.")
    for finding in results["findings"]:
        path = folder / finding["plan"]
        if not path.is_file() or path.resolve() != path or not path.stat().st_size:
            fail(f"Missing, linked or empty plan for {finding['id']}.")
    review = results.get("verification")
    if not isinstance(review, dict) or review.get("checkedBy") not in ("self", "subagent"):
        fail("Record who checked the scores in verification.")
    required = {c for c, a in answers.items() if a["answer"].get("level") in (1, 2)}
    for key in ("changed", "rejected"):
        changes = review.get(key, [])
        if not isinstance(changes, list):
            fail(f"Record {key} as a list.")
        for change in changes:
            code = change.get("itemCode") if isinstance(change, dict) else None
            if not isinstance(code, str) or code not in answers:
                fail(f"Unknown question in {key}.")
            required.add(code)
    actions = results.get("actions")
    if not isinstance(actions, list) or len(actions) != 3:
        fail("Supply three actions for the second check.")
    for action in actions:
        codes = action.get("itemCodes") if isinstance(action, dict) else None
        if not isinstance(codes, list) or not codes or not all(isinstance(c, str) and c in answers for c in codes):
            fail("Each action needs valid question codes.")
        required.update(codes)
    second = review.get("secondCheck")
    if not isinstance(second, dict):
        fail("Record the second check or why it was skipped.")
    if "skipped" in second:
        if not isinstance(second["skipped"], str) or not second["skipped"].strip() or "questions" in second:
            fail("Record a reason for skipping the second check.")
        if any("review" in a.get("target", {}) for a in answers.values()):
            fail("Leave target confirmation pending after a skipped second check.")
        return
    questions = second.get("questions")
    if (not isinstance(questions, list) or not all(isinstance(c, str) and c in answers for c in questions)
            or len(set(questions)) != len(questions) or type(second.get("held")) is not int
            or not 0 <= second["held"] <= len(questions)):
        fail("Record the second check questions and held count.")
    if not required.issubset(questions):
        fail("Second check must cover low scores, contested questions and top actions.")


def load(results_path, require_targets=False):
    framework, items = load_framework()
    results = json.loads(pathlib.Path(results_path).read_text(encoding="utf-8"))
    listed = [a.get("itemCode") for a in results.get("answers", [])]
    repeated = sorted({c for c in listed if listed.count(c) > 1}, key=str)
    if repeated:
        fail(f"each question needs one answer. Repeated: {repeated}.")
    answers = {a.get("itemCode"): a for a in results.get("answers", [])}
    codes = list(items)
    missing = [c for c in codes if c not in answers]
    extra = [c for c in answers if c not in codes]
    if missing or extra:
        fail(f"answers must match the framework. Missing: {missing or 'none'}. Unknown: {extra or 'none'}.")
    for code, answer in answers.items():
        state = answer.get("answer", {})
        if state.get("kind") == "scored" and not valid_score(state.get("level")):
            fail(f"question {code} needs a level from 1 to 5.")
        if state.get("kind") not in ("scored", "not-applicable", "unanswered"):
            fail(f"question {code} must be scored, not-applicable or unanswered.")
        if state.get("kind") == "not-applicable" and not items[code].get("naAllowed"):
            fail(f"question {code} does not allow not-applicable.")
    for field in ("repository", "commit", "assessedAt", "summary"):
        if not results.get(field):
            fail(f"results.json needs '{field}'.")
    if "interfaceReview" in results:
        validate_interface_review(results["interfaceReview"])
    if "findings" in results:
        validate_findings(results["findings"], items)
    require_targets = require_targets or "measurementVersion" in results or "fileSelection" in results
    if require_targets or any("target" in a for a in answers.values()):
        if "findings" not in results:
            fail("target checklists require a findings list.")
        for code, answer in answers.items():
            problem = validate_target(answer, results, items[code])
            if problem:
                fail(f"question {code}: {problem}.")
    if require_targets:
        validate_audit(results, answers, pathlib.Path(results_path).resolve().parent, framework)
    return framework, results, answers


def when(stamp):
    """Show an ISO timestamp as '23 November 2026, 11:08 (UTC+11:00)'."""
    try:
        moment = datetime.datetime.fromisoformat(stamp)
    except ValueError:
        return stamp
    offset = moment.strftime("%z")
    zone = f" (UTC{offset[:3]}:{offset[3:]})" if offset else ""
    return f"{moment.day} {moment:%B %Y, %H:%M}{zone}"


def card(item, answer, findings):
    state = answer["answer"]
    level = state.get("level") if state["kind"] == "scored" else None
    colour = COLOUR[level] if state["kind"] == "scored" else "nc" if state["kind"] == "unanswered" else "na"
    descriptor = next((d["text"] for d in item["descriptors"] if d["level"] == level), "")
    dots = "".join(f'<span class="dot{" on" if level and n <= level else ""}"></span>' for n in range(1, 6))
    score = (f'<div class="score"><span class="dots" aria-hidden="true">{dots}</span>'
             f'<span>Level {level} of 5</span><span class="tag tag-{colour}">{WORD[colour]}</span></div>'
             if level else f'<div class="score"><span class="tag tag-na">{WORD[colour]}</span></div>')
    return (f'<article class="card card-{colour}"><h3><span class="code">{e(item["code"])}</span>{e(item["subCapability"])}</h3>'
            f'{score}<p>{e(answer.get("reason", ""))}</p>'
            + (f'<p class="level-text muted">{e(descriptor)}</p>' if descriptor else "")
            + related_findings(item["code"], findings)
            + checklist(item, answer.get("target"))
            + f'<details><summary>Evidence</summary><p>{e(answer.get("evidence", ""))}</p></details></article>')


def checked(verification):
    """The score check from results.json: who checked, what held, and each change or rejected suggestion."""
    if not isinstance(verification, dict):
        return '<div class="panel"><h3>Score check</h3><p>No score check was recorded.</p></div>'
    who = "A second agent" if verification.get("checkedBy") == "subagent" else "The scoring agent itself"
    changed, rejected = verification.get("changed") or [], verification.get("rejected") or []
    rows = [f'<li>{e(str(c.get("itemCode", "")))}: level {e(str(c.get("from", "")))} to {e(str(c.get("to", "")))}. '
            f'{e(str(c.get("why", "")))}</li>' for c in changed]
    rows += [f'<li>{e(str(r.get("itemCode", "")))}: suggestion not accepted. '
             f'{e(str(r.get("why", "")))}</li>' for r in rejected]
    return (f'<div class="panel"><h3>Score check</h3><p>{who} checked the scores against the evidence: '
            f'{e(str(verification.get("held", "?")))} held, {len(changed)} changed, '
            f'{len(rejected)} suggestions not accepted.</p>'
            + (f'<ul class="notes">{"".join(rows)}</ul>' if rows else "") + f'<p>{second(verification)}</p></div>')


def second(verification):
    check = verification.get("secondCheck")
    if not isinstance(check, dict):
        return "No second check was recorded."
    if check.get("skipped"):
        return "The second check did not run: " + e(str(check["skipped"]))
    asked = check.get("questions") or []
    return (f"A second check looked again at {len(asked)} questions ({e(', '.join(map(str, asked)))}): "
            f"{e(str(check.get('held', '?')))} held.")


def interface_review(review):
    if review is None:
        return ""
    rows = "".join(
        f'<li><strong>{e(finding["severity"])} · {e(finding["title"])}</strong>'
        f'<p>{e(finding["evidence"])}</p><p>{e(finding["fix"])}</p></li>'
        for finding in review["findings"]
    )
    findings = f'<ul class="notes">{rows}</ul>' if rows else '<p>No actionable findings in the reviewed scope.</p>'
    return (
        f'<section class="panel"><h2>Interface review</h2><p>{e(review["scope"])}</p>'
        f'<p class="muted">{e(review["coverage"])}</p>{findings}</section>'
    )


def findings_section(findings):
    if findings is None:
        return ""
    rows = "".join(
        f'<li id="finding-{n}"><strong>{e(item["id"])} · {e(item["title"])}</strong> '
        f'<span class="muted">{e(item["status"].capitalize())} · {e(", ".join(item["itemCodes"]))}</span>'
        f'<p>{e(item["evidence"])}</p><p><strong>Closure check</strong> {e(item["doneWhen"])}</p>'
        f'<p><a href="{e(item["plan"])}">Plan for {e(item["id"])}</a></p></li>'
        for n, item in enumerate(findings, 1)
    )
    body = f'<ul class="notes">{rows}</ul>' if rows else '<p>No confirmed issues in the reviewed scope.</p>'
    return f'<section class="panel" id="findings"><h2>Audit findings</h2>{body}</section>'


def render(framework, results, answers):
    levels = [int(a["answer"]["level"]) for a in answers.values() if a["answer"]["kind"] == "scored"]
    counts = {c: sum(1 for lv in levels if COLOUR[lv] == c) for c in ("green", "amber", "red")}
    average = f"{sum(levels) / len(levels):.2f}" if levels else "n/a"
    unchecked = sum(1 for a in answers.values() if a["answer"]["kind"] == "unanswered")
    tiles = (f'<div class="tile tile-overall"><span class="tile-number">{average}</span><span class="tile-label">Average out of 5'
             + (f', {unchecked} not checked' if unchecked else '') + '</span></div>'
             + "".join(f'<div class="tile tile-{c}"><span class="tile-number">{counts[c]}</span><span class="tile-label">{WORD[c]}</span></div>'
                       for c in ("green", "amber", "red")))
    actions = "".join(f'<li><strong>{e(a.get("title", ""))}</strong> <span class="muted">({e(", ".join(a.get("itemCodes", [])))})</span>'
                      f'<p>{e(a.get("firstStep", ""))}</p></li>' for a in results.get("actions", []))
    findings = results.get("findings", [])
    dimensions = "".join(
        f'<section><div class="dim-head"><h2>{e(d["name"])}</h2></div><p class="dim-summary">{e(d.get("summary", ""))}</p>'
        f'<div class="cards">{"".join(card(i, answers[i["code"]], findings) for i in d["items"])}</div></section>'
        for d in framework["dimensions"])
    notes = "".join(f"<li>{e(n)}</li>" for n in results.get("notChecked", []))
    check = checked(results.get("verification"))
    style = (SKILL / "assets" / "report.css").read_text(encoding="utf-8")
    return f"""<!doctype html>
<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI readiness: {e(results["repository"])}</title><style>{style}</style>
<script>document.documentElement.dataset.theme=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'</script></head>
<body><a class="skip" href="#results">Skip to results</a><div class="shell">
<header><div class="mast"><span>Software Combined</span><button type="button" onclick="var r=document.documentElement;r.dataset.theme=r.dataset.theme==='dark'?'light':'dark'">Light or dark</button></div>
<h1>AI readiness: {e(results["repository"])}</h1><p class="lead">{e(results["summary"])}</p>
<p class="context"><span>Unit: {e(results.get("unit", "repository"))}</span><span>Commit {e(results["commit"])}</span><span>Assessed {e(when(results["assessedAt"]))}</span><span>{e(framework["name"])}, {len(answers)} questions</span></p></header>
<main id="results"><div class="tiles">{tiles}</div>
{progress_summary(levels, results, framework["id"])}
{f'<div class="panel actions-panel"><h3>Top actions</h3><ol class="actions">{actions}</ol></div>' if actions else ''}
{dimensions}
{findings_section(results.get("findings"))}
{interface_review(results.get("interfaceReview"))}
{f'<div class="panel"><h3>Not checked</h3><ul class="notes">{notes}</ul></div>' if notes else ''}
{check}
</main><footer>Levels: 1 or 2 red, 3 amber, 4 or 5 green. Each score is based on the evidence shown under it.</footer></div></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results")
    parser.add_argument("report", type=pathlib.Path)
    parser.add_argument("--require-targets", action="store_true", help="Require checklists for a new audit.")
    args = parser.parse_args()
    framework, results, answers = load(args.results, args.require_targets)
    args.report.write_text(render(framework, results, answers), encoding="utf-8")
    print("Wrote " + str(args.report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
