# Preserve coverage and useful tests

## Establish the production denominator

1. Freeze measurable production units (such as packages or services) before
   comparing. Enforce at least 90% for each. A pooled pass cannot offset a weak
   unit. Inventory all shipped executable source, including files the suite never
   loads. Check the actual instrumentation, discovery roots, subprocesses, generated code,
   source maps and exclusion changes against that inventory. Document justified
   exclusions and review changes with the owner. Never drop hard cases to pass.
2. Collect original reports for the exact candidate, required jobs, platforms,
   plan and coverage configuration. Verify successful execution first. Reject
   missing, stale, empty, malformed or incompatible inputs. Keep incompatible
   metrics separate. A path or line number alone cannot identify a source version.
3. Use the tool's native merge for compatible shards. Count each executable
   production line once by canonical file and line, covered if any valid shard
   hit it. Include untouched files with zero hits. Never average percentages
   or double-count overlaps. Check required per-platform and package gates
   independently before pooling. Compare like scopes before and after.
4. Require a positive denominator and compare raw counts, for example
   `100 * covered >= 90 * executable`. A rounded 90% may fail. Report
   whole-source, component, branch, function and changed-line results separately.
   An affected run or a high changed-line score cannot certify the whole tree.
   For a proven documentation-only scope with no executable source, record
   why the metric is inapplicable. Missing instrumentation is an evidence gap.
5. Inspect the real blocking command and required status. Test a valid pass,
   a below-floor report, an omitted source or shard and stale evidence through
   that path. Check that failures reach the final gate. If the repository
   lacks enforcement, propose or implement the smallest authorised native gate.
   Reuse complete, trusted equivalent evidence for the final candidate where
   policy allows. Avoid adding another full run merely to collect it.

Below the floor, show the gap at a fixed denominator
(`ceil(0.90 * executable) - covered` lines), identify unprotected behaviours
and add focused regressions. Preserve existing blocks and prevent backsliding
while repairing the gap. An interim ratchet cannot certify 90%.

## Review test additions as well as removals

Replay the defect against existing tests first. Save reproducible exploratory
failures with inputs and expected outputs. Record the public behaviour,
plausible defect, strongest existing test and
new observable assertion. Extend that test or use a small case table when
only inputs vary. Keep distinct rollback, permissions, boundary, platform
and integration checks. Avoid private call sequences and line-only assertions.
Mock only an external boundary and retain its real integration check.

For a fix, demonstrate the regression fails for the expected reason before
the fix and passes afterwards. If necessary, use an isolated disposable copy
with one realistic fault. Never inject faults into a shared tree or live service.
For each change record added and removed cases, fixture and setup time,
suite duration, retries and runner use per change. Estimate additional monthly
cost as extra cost per run × monthly runs plus upkeep. Measure added acceptance
seconds separately. Flag repeated scenarios,
rising tail time or compute with no new behaviour. Set a budget from local
history with owner, reason and review date for exceptions. A valuable guard
can justify more time. Review cheaper ways to exercise it before pruning.

## If slow tests dominate

Separate assertions from worker startup, module imports, environment setup,
application bootstrap and cleanup before choosing a fix. Framework phase totals
can sum concurrent workers; they are not elapsed time or recoverable savings.
Profile representative files, then compare the normal complete command.
Prefer narrower imports or isolation-preserving execution changes when those
address the bottleneck. Reusing an application or disabling test isolation changes
shared-state boundaries; verify cleanup and order independence before doing either.

Use existing case timings to inspect slow tests, including setup and cleanup.
Repeated durations near a timeout can reveal retries against an unintended live service.
Confirm the service interaction is outside what the test is meant to verify before replacing it.
Keep the fake within the narrowest fixture scope and restore state after each test.
Where practical, make unexpected live service calls fail immediately.
Preserve assertions, healthy and failure cases, intentional timeout tests and real integration coverage.

Build expensive shared state once per fixture scope, such as a seeded database template,
then give each test its own copy. Copies keep isolation that one shared instance would lose.
Register cleanup before the first step that can fail, so a failed seed leaks no process or file.
Engine settings tuned for long production work can slow short test workloads.
Change them only in test configuration, and compare the same cases before and after.

## If pruning tests

Removing a test that gives no independent evidence can save more than making it faster.
Review removals as a coverage change in a narrow pull request.

- Read the production code before its tests. Name the behaviour each test protects
  and a realistic defect that would make it fail.
- Find the strongest test that owns each behaviour. Remove only duplicate coverage,
  assertions that restate the implementation, obsolete cases and unused fixtures or mocks.
  Keep platform, integration and failure-path tests that protect distinct behaviour.
- Apply proposed removals together in isolation. Replay every protected defect
  against the retained tests. Two duplicates can otherwise justify removing each other.
- Never delete the only guard for a behaviour, or delete a test to make a failure disappear.
  Repair a valuable flaky test as "If tests are flaky" describes.
- Each removal needs the code owner's approval. Report removed cases, the tests that still
  own each behaviour, and coverage before and after. Fewer lines alone do not prove an improvement.

## If tests are flaky

An assertion that fails and then passes on unchanged inputs is flaky and remains a failure.
A retry can gather diagnostics. Preserve both attempts and resolve the cause before acceptance.
Separate infrastructure loss, such as a lost runner or provider outage, from test failure using provider evidence.
Make each failure report name the test, the failed assertion and a command that reproduces it on the same candidate and environment.
Record both outcomes, the inputs and the environment. Report the flaky test to its owner.
Fix the cause, such as shared state, order dependence, timing, unpinned inputs or a live service.
Do not raise timeouts or add automatic retries to hide it.
Quarantine a test only with the owner's approval, a named owner and an exit condition.
Report the quarantined behaviour as a coverage gap until another check covers it.
