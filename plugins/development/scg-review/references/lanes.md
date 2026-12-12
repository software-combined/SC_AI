# Review lanes

The pre-commit review runs four read-only lanes on the same staged tree. Each lane owns one class of failure. The main agent sends every lane the same brief from the [pre-commit-review skill](../skills/pre-commit-review/SKILL.md) (step 7). Each lane reads this whole guide and applies its own section; the reportability, severity and report-format rules apply to every lane. The main agent uses the same rules when it adjudicates the findings. Route an out-of-lane concern to its owner through the parent; do not silently discard it or report duplicate findings.

Before inspecting anything, every lane reads the installed `scg-ponytail:ponytail` skill in full at the resolved absolute path supplied by the parent, following [Ponytail dependency](../skills/pre-commit-review/SKILL.md#ponytail-dependency), and applies it within its own lane. A lane that cannot confirm it read Ponytail is incomplete, the same as a lane that did not inspect the whole staged scope.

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
A breach of a required control is at least `HIGH`. Missing evidence needed
for a required comparison means incomplete coverage (`❌ Block`).

The parent batches every reported security candidate, merging duplicates only,
into one fresh verification
assignment using the same skill, tree, base and configured security model
selection. The first reviewer never verifies its own candidates. No extra pass is
needed when there are no candidates. Parent adjudication remains authoritative;
verify claims against the evidence. Binary assets unrelated to changed
security paths have their uninspected contents listed as coverage limits only,
not as residual risks or incomplete required coverage.

## What is reportable

A finding is reportable only when all of these hold:

- the staged change introduced it or made it materially worse;
- you can name an executable or deterministic failure path, with exact staged evidence;
- it is realistic, not speculative (theoretical edge cases without a reachable path, defence-in-depth-only observations and completeness for its own sake are omitted, even when technically arguable);
- its impact is at least `MEDIUM`;
- your confidence is at least `0.80`.

Each finding recommends the smallest in-scope remedy, including narrowing or reverting the staged change. A real blocker with no safe in-scope remedy is still reported, as `❌ Block` with a request for scope or owner direction; never suppress it.

A missing test is reportable only at `HIGH` or `CRITICAL`: the change alters high-consequence behaviour, the test would prevent a named failure, and no equivalent deterministic check already covers it. Residual risks are for concrete, unavoidable runtime or verification uncertainty only, never a parking place for rejected findings or cleanup ideas.

## Severity

- `CRITICAL`: likely data loss, secret exposure, a serious security flaw, a destructive production action, or the commit would obviously break core behaviour.
- `HIGH`: a likely regression, broken contract, missing required safety gate, security or data-integrity exposure, required-operability failure, meaningful untested high-consequence risk, or the commit would fail expected verification.
- `MEDIUM`: a proven, change-caused defect whose impact is bounded and reversible, and which breaks no contract, safety boundary, data integrity or required operability. It proceeds only with an explicit acceptance reason and never triggers an automatic edit.
- `LOW`: not reportable.

## Lane report format

Write the report for a person, not a parser, in Markdown:

1. First line: exactly one verdict with its emoji (`✅ All Clear`, `📝 Proceed With Notes` or `❌ Block`), then the lane name, for example `✅ All Clear (quality lane)`. Never use snake_case or paraphrase the verdict.
2. Second line: `Model: <the model that ran this lane> at <effort>`. Write `unverified` for any part you cannot confirm from your own runtime information.
3. Confirm that you read ponytail in full (give its path) and inspected the full staged diff and every staged file (give the `git write-tree` id). If you ran a targeted check, give the command and its result.
4. `Inspected files:` the staged paths and context paths you read. Include one concise evidence line for the most consequential comparison in your lane, even on a clean review. Cite the path and result. If no comparison applies, state why after full inspection. Security still reports each required control.
5. `Findings`, `Missing tests` and `Residual risks`, each left out when empty. For each finding give the severity, staged `file:line`, a one-sentence claim, the failure path, the evidence, the impact, the confidence (0.80 to 1.00) and the smallest remedy. For each missing test give the severity, `file:line`, the named failure it prevents, why no existing check covers it, and the test to add.

Use `❌ Block` when any finding or missing test is `CRITICAL` or `HIGH`. Use `✅ All Clear` only when findings, missing tests and residual risks are all empty. Otherwise use `📝 Proceed With Notes`. Do not include JSON, and stop after the report.
