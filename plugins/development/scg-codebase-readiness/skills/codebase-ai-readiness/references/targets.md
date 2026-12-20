# Plan and verify a level

The [framework](framework.json) defines each level. A check counts progress
towards a target. Only the evidence for the assessed level earns points.

## Before planning

1. Use the same repository, unit and framework for comparisons. For each
   question, keep the previous target until an independent checker confirms it.
   Honour a target the user sets. Otherwise aim for 4 below level 4, then 5.
   At 5 check that the level still holds. If a target spans several levels,
   include the missing steps through the intermediate levels. Some levels
   describe different approaches. A higher score does not close an earlier
   requirement that still lacks proof.
2. Read the **whole** target descriptor. Break its requirements into observable
   checks. Respect alternatives, permitted exceptions and the specified sample.
   Include checks already met. Cover the full audited unit where required.
   For “most”, give the covered count and the total, or state what is missing.
   A few repaired examples alone cannot establish coverage.
3. Put `target` beside `answer` on each question. Give it an integer `level`
   and a non-empty `checks` list. Write one entry per distinct requirement.

| Field | What to record |
|---|---|
| `requirement` | A short, stable name for the part of the descriptor being checked. |
| `status` | `met` with proof, `open` for a confirmed gap, or `blocked` for a missing prerequisite or evidence. |
| `evidence` | A path, count or observation at this commit. For a gap include related finding IDs. For a block name what prevents verification. |
| `doneWhen` | A measurable pass condition, including which data, test or observation will prove it and in what scope. |

For an unanswered question use a null target level and only blocked checks
that explain how to get the missing evidence. Keep the reason in `notChecked`.
For a question that does not apply, give the reason and omit `target`.

## Assign the work

In the plan index group checks by question. Show the current and target
levels, checks met out of total, evidence needed and links to all remaining
plans. Include checks without a confirmed finding, such as a missing record.
Split work across owners when necessary. Name the checks each owner covers
and the work left for others. Keep the same scope and denominators on a
recheck, or document what changed and why.

## Before closing work

Reassess the delivered commit against the original checks. Use the
[independent checker](verify.md) to verify each closure claim, including the
full descriptor for a task that promises a level. A merged change, passing
tests or a count of verified findings alone cannot confirm a target.
Keep each unfinished check in the plan index. A fix can be verified while
the wider target remains open. A level can allow exceptions that still need
their own plans.

Only add `target.review` after both review steps when **every** check is met, the assessed level
reaches the target and the independent checker explicitly confirms both
on this commit. Record the exact audited commit, the assessed level and
the checklist ID returned by that checker. The ID below is a placeholder.

```json
{
  "commit": "abc1234",
  "level": 4,
  "checklistId": "<copy the ID from the independent checker>",
  "evidence": "The checker compared all three module rules with the checks in tests/boundaries.py."
}
```

Use `verification.checkedBy: "subagent"` only for a real independent check.
If either check cannot run, record why and omit `target.review`. Leave confirmation pending. Verify every linked plan exists under the output folder before building.
Never carry a review across commits or changed checklists. The ID detects
changes to the assessed scope, measurement version, file selection, question, reason, evidence, map IDs, target and checks. To
reproduce an archived confirmation, use the original skill version. If the
question changed, reassess it before claiming confirmation. The ID cannot authenticate a
reviewer or prove the evidence is real. The independent check supplies that proof.

## Show what changed

Check the prior scoring descriptors against the current ones. The framework
name alone cannot establish that they match. If the rules or scope changed
or cannot be compared, omit the average comparison and explain why.
For a comparable re-audit, copy the previous results into the `comparison`
fields `priorRepository`, `priorUnit` (default `repository`), `priorFrameworkId`,
`priorCommit`, `priorMeasurementVersion`, `priorFileSelection` and `priorLevels`. If the measurement version or exclusions differ, remeasure and reassess the earlier revision with the current rules, or omit the comparison. Never relabel an old score. Set `descriptorsMatch` to true only after
checking the scoring rules against the earlier framework. If evidence is
missing, omit the comparison. In `priorLevels`, map each code to its
old score or null for an unscored question. Compare averages only when the
same questions were scored. Describe improvements, regressions, newly found
issues and any unchanged level with its remaining checks. Keep the original
check names when their meaning is unchanged. Checks can differ in effort,
so never convert the fraction met into a score or a percentage of work.
