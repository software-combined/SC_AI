"""Validate and show checklist progress. Run on the draft results file to identify the reviewed checks."""
import hashlib
from html import escape as e
import json
from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parent.parent / "skills" / "codebase-ai-readiness"


def load_framework():
    framework = json.loads((SKILL / "references" / "framework.json").read_text(encoding="utf-8"))
    items = {i["code"]: i for d in framework["dimensions"] for i in d["items"]}
    return framework, items


def valid_score(value):
    # Older results can represent a whole score as 4.0. A boolean is never a score.
    return type(value) in (int, float) and value in range(1, 6)


def checklist_id(results, answer, item):
    """Detect stale confirmation after an edit. The checker supplies the independent judgement."""
    target = answer["target"]
    scope = [results["repository"], results.get("unit", "repository"), results.get("frameworkId"),
             results["commit"], item, answer["answer"], answer.get("reason"), answer.get("evidence"),
             answer.get("mapIds"), target["level"], target["checks"]]
    if "measurementVersion" in results:
        scope.extend([results["measurementVersion"], results.get("fileSelection")])
    return hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()


def validate_target(answer, results, item):
    """Return a problem for this question, or None for a consistent checklist."""
    state = answer["answer"]
    if state["kind"] == "not-applicable":
        return "an inapplicable question cannot have a target" if "target" in answer else None
    target = answer.get("target")
    if not isinstance(target, dict) or "level" not in target:
        return "supply a target with level and checks"
    level = target["level"]
    scored = state["kind"] == "scored"
    if scored and (type(level) is not int or not 1 <= level <= 5):
        return "target level must be an integer from 1 to 5"
    if not scored and level is not None:
        return "a question awaiting evidence needs a null target level"

    checks = target.get("checks")
    if not isinstance(checks, list) or not checks:
        return "target needs a non-empty list of checks"
    seen = set()
    for check in checks:
        if not isinstance(check, dict) or not all(
            isinstance(check.get(k), str) and check[k].strip() for k in ("requirement", "evidence", "doneWhen")
        ):
            return "each target check needs requirement, evidence and doneWhen text"
        name = check["requirement"].strip().casefold()
        if name in seen:
            return "a target requirement is repeated"
        seen.add(name)
        status = check.get("status")
        if status not in ("met", "open", "blocked"):
            return "check status must be met, open or blocked"
        if not scored and status != "blocked":
            return "unanswered questions can only list blocked evidence checks"

    complete = all(c["status"] == "met" for c in checks)
    reached = scored and state["level"] >= level
    # Higher levels can use another approach, such as temporary previews instead of shared staging.
    if complete and not reached:
        return "checklist and assessed level disagree. Recheck the whole target descriptor"
    if "review" not in target:
        return None

    review = target["review"]
    verification = results.get("verification")
    if not complete or not isinstance(verification, dict) or verification.get("checkedBy") != "subagent":
        return "target confirmation requires the full level and an independent checker"
    if not isinstance(review, dict) or review.get("commit") != results["commit"] or (
        type(review.get("level")) is not int or review["level"] != state["level"]
    ):
        return "independent reassessment must match the audited commit and assessed level"
    if not isinstance(review.get("evidence"), str) or not review["evidence"].strip():
        return "target confirmation needs the independent checker's evidence"
    if review.get("checklistId") != checklist_id(results, answer, item):
        return "the question, target or checks differ from the independent reassessment"
    return None


def checklist(item, target):
    if not target:
        return ""
    level = target["level"]
    checks = target["checks"]
    met = sum(c["status"] == "met" for c in checks)
    label = f'Target {level} · {met} of {len(checks)} checks met' if level else 'Evidence needed'
    descriptor = next((d["text"] for d in item["descriptors"] if d["level"] == level), "")
    rows = "".join(
        f'<li><strong>{e(c["status"].capitalize())} · {e(c["requirement"])}</strong>'
        f'<p>{e(c["evidence"])}</p><p><strong>Done when</strong> {e(c["doneWhen"])}</p></li>'
        for c in checks
    )
    confirmation = ""
    if "review" in target:
        confirmation = f'<p><strong>Target confirmed</strong> · {e(target["review"]["evidence"])}</p>'
    elif met == len(checks):
        confirmation = '<p>Awaiting independent reassessment</p>'
    return (f'<details class="target"><summary>{label}</summary>'
            + (f'<p>{e(descriptor)}</p>' if descriptor else "")
            + f'<ul class="notes">{rows}</ul></details>{confirmation}')


def related_findings(code, findings):
    links = [
        f'<a href="#finding-{n}">{e(f["id"])} · {e(f["status"])}</a>'
        for n, f in enumerate(findings, 1) if code in f["itemCodes"]
    ]
    return '<div class="related">' + " ".join(links) + '</div>' if links else ""


def progress_summary(levels, results, framework_id):
    facts = []
    if levels:
        facts.append(f"{sum(levels)} points across {len(levels)} scored questions")
        comparison = results.get("comparison")
        if isinstance(comparison, dict) and isinstance(comparison.get("priorLevels"), dict):
            prior = comparison["priorLevels"]
            previous = {code: n for code, n in prior.items() if n is not None}
            current = {a["itemCode"] for a in results["answers"] if a["answer"]["kind"] == "scored"}
            commit = comparison.get("priorCommit")
            comparable = (
                isinstance(commit, str) and commit.strip()
                and comparison.get("priorRepository") == results["repository"]
                and comparison.get("priorUnit") == results.get("unit", "repository")
                and comparison.get("priorFrameworkId") == results.get("frameworkId") == framework_id
                and comparison.get("descriptorsMatch") is True
                and bool(results.get("measurementVersion")) and bool(results.get("fileSelection"))
                and comparison.get("priorMeasurementVersion") == results["measurementVersion"]
                and comparison.get("priorFileSelection") == results["fileSelection"]
                and previous.keys() == current and all(valid_score(n) for n in previous.values())
            )
            if comparable:
                facts.append(f"Previous average {sum(previous.values()) / len(previous):.2f} on the same questions "
                             f"at {e(commit)}")
            else:
                facts.append("No comparable prior score for these questions")
    if "findings" in results:
        statuses = [f["status"] for f in results["findings"]]
        facts.extend(f"{statuses.count(s)} {s}" for s in ("verified", "open", "blocked"))
    return '<p class="progress muted">' + " · ".join(facts) + '</p>' if facts else ""


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 -I report_targets.py results.json")
    draft = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    _, questions = load_framework()
    print(json.dumps({a["itemCode"]: checklist_id(draft, a, questions[a["itemCode"]])
                      for a in draft["answers"] if "target" in a}))
