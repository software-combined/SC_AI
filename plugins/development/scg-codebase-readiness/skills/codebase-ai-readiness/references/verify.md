# Verify: check the scores before the report

A fresh checker reads the draft scores and the evidence, and looks for scores the evidence does not support. It did not score, so it does not defend the scores. It changes nothing: the main agent decides.

## What the checker gets

- The draft `results.json`, `recon.json` and `measure.json`.
- On a re-audit, give both checkers the earlier targets, checks, findings and plan scope from the original records. Remove earlier review verdicts. If a previous commitment cannot be recovered, leave its closure pending. For an older audit with no targets, establish a new baseline and keep its unresolved findings.
- The [framework](framework.json) and the [scoring rules](../SKILL.md#scoring-rules).
- Read-only access to the audited repository, under the same rules as the audit: read files from Git, never follow a symbolic link, never run a command the repository names.

## The checklist, for every question

1. **The evidence exists.** Each cited path, number and map ID is real. Compare measured numbers with `measure.json`. Check the measurement version and exclusions. For a corrected count, verify the original number and reproduce the file-selection rule recorded in the recon map at the audited commit.
2. **The evidence supports the level.** The chosen descriptor matches the evidence, and the next level up does not. If the evidence sits between two levels, the lower one is chosen.
3. **Absent and unreadable are not mixed up.** A setting that could not be read is `unanswered` with `Not checked:`, never level 1. A thing that was looked for and not found is scored.
4. **"Blocks" is real.** A missing header or reference can stop compilation while a change to the dependency list bypasses the rule. Check the dependency list too. A level that needs blocking cites a required check, from branch protection or a ruleset, on every branch that leads to production.
5. **Same evidence, same weight.** The same fact does not lift or sink several questions beyond what each descriptor asks.
6. **The reason is plain and true.** The one-line reason matches the evidence and a non-engineer can follow it.
7. **Nothing private.** No secrets, credentials, customer data or local user paths appear in any output.
8. **The findings cover the evidence.** Check that confirmed gaps from the claims you read appear in `findings`, even when the question scored 4 or 5. Check the issue, plan and closure check describe the same work. Ask for evidence if a finding is marked verified. Keep access and evidence limits in `notChecked`.
9. **The [target](targets.md) covers the full descriptor.** Check every requirement, including coverage, permitted exceptions, remaining work and observable proof. Check that prior work did not narrow the target or drop unfinished checks. State what is missing. A score that holds does not by itself confirm a target.

Sample at most three claims per question for routine score checks. For a closure claim inspect every required check against the delivered commit. Leave closure pending if any of that evidence cannot be checked.

## What the checker returns

Return only JSON, one entry per question. For each target you confirm, include
the exact `checklistId` for that question from this read-only command. Run
the installed helper outside the audited repository on the draft you checked.

```bash
python3 -I <plugin-root>/scripts/report_targets.py <output>/results.json
```

```json
[
  { "itemCode": "3.2", "verdict": "adjust", "suggestedLevel": 3, "reason": "One line with the evidence.", "targetConfirmed": false, "targetEvidence": "Two plans still lack status." }
]
```

- `holds`: the score stands.
- `adjust`: the evidence supports a different level, given in `suggestedLevel`.
- `unsupported`: the cited evidence is missing or wrong; the question needs new evidence or `unanswered`.
- Set `targetConfirmed` to true only after independently verifying every target check and the assessed level on this commit. Cite the decisive evidence in `targetEvidence`. Explicitly identify any finding closures that lack proof.

## What the main agent does

1. Decide each `adjust` and `unsupported` item against the evidence. Accept, or reject with a one-line reason.
2. Apply accepted changes to `results.json`. Reconcile the checklist with the final score. If the scope, level, reason, evidence, map IDs or any check changes, get a fresh independent assessment of that question or leave its target pending.
3. Record the outcome in `results.json` under `verification`: who checked (`subagent` or `self`), how many items held, which changed and why, and which suggestions you rejected and why.
4. After the second check, add [target review evidence](targets.md#before-closing-work) only for explicit independent confirmation of the final assessment. Use the returned ID unchanged. Leave disputed targets pending until the checker confirms them.

## Second check

A second fresh subagent, on the model the [model table](../SKILL.md#models) gives, checks only the questions that step 6 of [the skill](../SKILL.md#steps) selects.

- It gets the same checklist and inputs as the first checker. Its copy of `results.json` holds the current scores without `verification` or any `target.review` fields. Withhold the first checker's verdicts.
- It returns the same JSON, one entry per question it checked.
- The main agent decides its items the same way, and adds them to `verification` with `"by": "second check"` on each changed or rejected entry. Where the two checkers disagree, the evidence decides, not either checker.
- Record the second check in `verification.secondCheck` even when nothing changes: `questions` (the codes it checked) and `held` (how many it left as they were). Include changed and rejected questions, scores of 1 or 2 and all action codes. If the check did not run, record `secondCheck` as `{"skipped": "Reason"}` and leave targets pending. The `held` count at the top of `verification` is the first check's only.
