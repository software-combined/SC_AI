# Review lanes

The pre-commit review runs five read-only lanes on the same staged tree. Each lane owns one class of failure. The main agent sends every lane the same brief from the [pre-commit-review skill](../skills/pre-commit-review/SKILL.md) (step 7). Each lane reads this whole guide and applies its own section. The reportability, severity and report-format rules apply to every lane. The main agent uses the same rules when it adjudicates the findings. Route an out-of-lane concern to its owner through the parent.

Before inspection, read the installed `scg-ponytail:ponytail` skill in full at the absolute path supplied by the parent. Confirm that path. A missing Ponytail read invalidates the pass.

## Review scope and proportion

Use the scope in the brief. On the first pass, review the staged change. For a blocker fix, inspect only the changed hunks since your reviewed tree and their direct context. For a prose-only merge conflict, check only the resolution against both parents and Git's merge result.

- Read the recorded decisions and evidence in the brief first. Do not reopen a settled point unless the staged change brings new evidence.
- Review prose or design changes lightly, for factual errors, broken links and contradictions with recorded decisions. Treat a change to agent instructions, approval rules, prompts or runbooks that alters required behaviour like code.
- Skim generated files and pure data. Follow any behaviour, figures or required controls they affect.
- Turn realistic design questions into build checks for implementation. Omit speculative questions. Check evidence before asking for traceability.
- Coverage alone never blocks. List unread files or hunks, including any missing context. Identify required control comparisons separately. The parent can split unread work or accept a gap with a reason.

## Correctness lane

Owns functional defects, broken contracts, blocking verification failures, and missing tests for changed high-consequence behaviour. It does not report naming, cleanup, optional refactors or generic hardening.

For each changed contract, follow a real caller from input to result. Compare the expected output, error or side effect with the staged behaviour. Include relevant empty, malformed and stale inputs. Check whether tests distinguish the expected result from a regression. Route operational recovery to adversarial and documented controls to security.

When the simplification pass replaced or consolidated code, trace the affected callers and compare the old and new inputs, outputs, exceptions, side effects and meaningful execution order. A standard-library or native replacement must still satisfy the existing contract. Report concrete regressions, not the choice to simplify.

## Quality lane

Owns only change-introduced maintainability defects with a concrete near-term correctness or operability consequence. It omits style, naming preferences, cleanup, soft line-count thresholds, possible future abstractions and optional simplification.

Compare changed implementations of the same rule, including callers, defaults and tests. Identify what must change together and what would break if they drifted. Leave optional simplification to Pass 1.

Treat reuse opportunities as clues, not automatic findings. Report duplicate logic, a parallel path or a wrapper only when the staged evidence shows a concrete near-term consequence; name the canonical path and the harmful divergence. Fewer lines, or a single caller, never justify a finding or another simplification pass.

## Adversarial lane

Owns non-hostile operational failure: destructive side effects, duplicate work, rollback, concurrency, deployment, recovery and fail-open behaviour. Route questions about documented controls to security. Prove a concrete failure path; do not report hypothetical hardening or duplicate another lane.

For each changed operation with side effects, follow the first attempt, a partial failure and the next retry or rollback. State what persists and whether work can be lost or repeated. Check relevant concurrent runs, dependency failures and mixed versions during deployment. Leave single-call output and input handling to correctness.

When simplification removed or consolidated a guard or wrapper, trace the reachable operational failure it controlled. Check idempotency, data-loss and recovery protections on the remaining path. Keep this review to operational reliability.

## Security lane

Checks documented controls affected by the staged change. Examples include
approved permissions, data handling, tool authority and release requirements.
Read the [security-review skill](../skills/security-review/SKILL.md) in full.
It defines the source-only comparison, evidence requirements and reporting
when no control applies. Keep the assignment within these requirements.

A security candidate is a change-caused mismatch with a cited requirement.
Give the expected and staged values or behaviour and their concrete effect.
A confirmed breach with a realistic path is at least `HIGH`. If you lack
evidence for a required comparison, identify the missing check in the
report. The parent must complete it before approval.

The parent batches every reported security candidate, merging duplicates only,
into one fresh verification
assignment using the same skill, tree, base and configured security model
selection. The first reviewer never verifies its own candidates. No extra pass is
needed when there are no candidates. Parent adjudication remains authoritative;
verify claims against the evidence. Binary assets unrelated to changed
security paths have their uninspected contents listed as coverage limits only,
not as residual risks or incomplete required coverage.

## CI/CD lane

Owns changes to the cost, wait and completeness of continuous integration
and delivery (CI/CD). The hook calls this lane `cicd`. Read the installed
`scg-optimise-ci:optimise-ci` skill in full at the path in the brief.
Confirm the path and apply the relevant guides in read-only mode. Use only
the assigned Git objects and supplied evidence. Never start jobs, run
scripts, access live systems or edit files.

First compare the checks that the reviewed tree's CI configuration runs on this
change with the parent's verification record. Put each one without a result or
a recorded reason under `Coverage gaps`, with its command and `file:line`, for
the parent to run. It is a finding only if you can show that it will fail.

Trace the change from trigger to final required result. Include indirect
effects through tests, imports, dependencies, build scripts and release inputs.
If none apply, cite the paths checked and explain why. Stop there.

- Compare the old and new work. Look for duplicate triggers, repeated setup
  or builds, unnecessary runner time and independent jobs forced to wait.
  Check that a faster path still runs every required test and preserves
  coverage, approvals and release checks for the exact candidate.
- For skips, caching or reuse, check the inputs and the full-run fallback.
  A missing, failed, skipped or stale result cannot prove a required pass.
  Route operational recovery to adversarial and documented controls to security.
- Check if later small changes will need more test time: a wider trigger, a slow
  new test or, where CI selects tests, a new import loop or a file that most code
  now depends on. Report only proven growth, with its file and reason.
- Cite the affected job and evidence. Use comparable measurements when
  supplied. Otherwise describe the provable work added, leave time and savings
  unquantified and name a check to measure them. Suggest the smallest safe
  change. Apply the usual severity rules. Speculative savings and missing
  timing data alone never block.

## What is reportable

A finding is reportable only when all of these hold:

- the staged change introduced it or made it materially worse;
- you can name an executable or deterministic failure path, with exact staged evidence;
- it is realistic, not speculative (theoretical edge cases without a reachable path, defence-in-depth-only observations and completeness for its own sake are omitted, even when technically arguable);
- it has a concrete consequence for a user or operator, even if minor, and
- your confidence is at least `0.80`.

Only a realistic `CRITICAL` or `HIGH` failure blocks. Examples include wrong figures, exposed data, broken behaviour and a breach of a required control. `MEDIUM` and `LOW` findings never block.

Each finding recommends the smallest in-scope remedy, including narrowing or reverting the staged change. A real blocker with no safe in-scope remedy is still reported, as `❌ Block` with a request for scope or owner direction; never suppress it.

A missing test is reportable only at `HIGH` or `CRITICAL`: the change alters high-consequence behaviour, the test would prevent a named failure, and no equivalent deterministic check already covers it. Residual risks are for concrete, unavoidable runtime or verification uncertainty only, never a parking place for rejected findings or cleanup ideas.

## Severity

- `CRITICAL`: likely data loss, secret exposure, a serious security flaw, a destructive production action, or the commit would obviously break core behaviour.
- `HIGH`: a likely regression, broken contract, missing required safety gate, security or data-integrity exposure, required-operability failure, meaningful untested high-consequence risk, or the commit would fail expected verification.
- `MEDIUM` is a bounded, reversible defect that leaves contracts, safety boundaries, data integrity and required operations intact.
- `LOW` is a minor defect with a concrete effect. Omit style preferences and optional cleanup.

## Lane report format

Write the report for a person, not a parser, in Markdown:

1. First line: exactly one verdict with its emoji (`✅ All Clear`, `📝 Proceed With Notes` or `❌ Block`), then the lane name, for example `✅ All Clear (quality lane)`. Never use snake_case or paraphrase the verdict.
2. Second line: `Model: <the model that ran this lane> at <effort>`. Write `unverified` for any part you cannot confirm from your own runtime information.
3. Confirm the Ponytail path and full read, frozen tree id, base and assigned scope. Give any targeted check and result.
4. Under `Inspected files`, list the staged paths or hunks and context actually read. Include one evidence line for the most consequential comparison, even on a clean review. Cite the path and result or explain why none applies. Security reports each required control.
5. Under `Findings` and `Missing tests`, give severity, staged `file:line`, realistic failure path, impact, evidence, confidence and smallest remedy. For a missing test, explain why existing checks miss the failure.
6. List `Coverage gaps`, `Build checks` and `Residual risks` separately when present. Distinguish skims from unread paths. Never claim a read you did not complete.

Use `❌ Block` only for a realistic `CRITICAL` or `HIGH` finding, including a missing test that meets the same threshold. Use `📝 Proceed With Notes` for lesser findings, gaps, build checks or residual risks. Otherwise use `✅ All Clear`. Stop after the Markdown report.
