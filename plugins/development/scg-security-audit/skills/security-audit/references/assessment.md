# Complete the assessment before writing the report

Run both steps for each security audit. Step 1 checks the application code.
Step 2 checks the deployed systems. Work through both for the same company. A missing
record or an inaccessible tool never removes a step.

## Plan once per company

Before collecting results, put one scope line and a row per technical
question in `scope.md`. Use `Code and systems` by default. Use `Code only`
or `Systems only` for an explicitly narrower request. Give each check a
unique C or S number, a target alias and one question. For example,

```text
Scope | Code and systems
Check | C1 | Orders service | How long does the application ask to retain backups?
Check | S1 | Production database | How long does the active rule keep daily backups?
Check | S2 | Production database | What did the latest recovery test establish?
```

These rows show the format only. Plan the applicable questions from the
[code](code.md) and [systems](posture.md) guides for each product,
component and environment. Account for exclusions, sampling and unknown
populations. Include inaccessible targets. Preserve the original plan.
Add missing checks as you learn more. Never drop or narrow an unanswered
question to claim completion.

## Do the work

Move to primary evidence as soon as the target and permissions are clear.
Start substantive checks in each available area before spending time on
secondary material. Finish all feasible checks in the approved scope.
An unavailable source must not stall another. Do not stop at the first
finding. Compare existing controls with their documented requirements.

- For code, inspect the implementation at the pinned revision and the
  relevant existing test evidence. Record what the code actually does.
  A repository list, build file or branch rule alone cannot pass this step.
- For systems, compare approved effective settings or dated operating
  records with the requirement in each environment. A login, deployment
  template, policy document or successful release alone is insufficient.
- Use issue tracking to reconcile work. It cannot replace either check.

In `evidence.md`, give each planned check one result line. Use `Code`
with a revision and file:line, or `Settings` with a date and capture
alias. Record the observed result against the requirement, including
controls that worked. Use `Blocked` only for a specific obstacle after
trying the [available routes](access.md). Distinguish a failed control
from an unanswered question. Keep untried work open.

```text
Result | C1 | Blocked | S4 | Only configuration was available. Ask the maintainer for the approved code snapshot.
Result | S1 | Settings | 2026-12-16 B7 | The active period was 7 days. Policy P3 requires 30.
Result | S2 | Blocked | B7 | The role cannot read recovery history. Ask the service owner for the last test result.
```

For a code result the format is `Result | C1 | Code | rev1 orders.py:14 | The application applies the 30-day rule.`
Keep the supporting evidence with the notes. Split partly answered questions
into observed and outstanding work. Use one line per row without extra pipes.

## Decide what is complete

Count supported answers, including controls that failed. Complete means
every planned question in that step has an answer. If evidence is missing,
continue all authorised work, including the other step. Try another
approved source. Do not turn a missing permission into a smaller review.

Until all required questions have answers, give a short progress update.
Use ASD-STE100 principles. Give the count answered in each step. For each
cause, explain what worked, what you tried, why it stopped, who must do
what next and how you will verify the fix. Say when no user action is
needed. Resume from the unanswered questions. Never produce an audit
report, even a draft, while a required check remains open.

Only after both steps are complete, write the report and obtain a fresh
independent review. An open finding does not prevent completion. An
unanswered check does. For an explicitly limited review, finish the
requested checks and mark the excluded step Not requested. Never count
a limited review as a full audit. Count completed audits per company
from checked results, never from the number of files.
