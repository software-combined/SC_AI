# Measure reliability, waiting time and cost

## Test feasibility before trials

For cost per accepted change and both acceptance waits, multiply each
matched baseline by 0.01. Compare unrounded values. A missing or zero
baseline cannot support a percentage reduction. Price the minimum mandatory
work and time the shortest unavoidable sequence, accounting for overlap and
frequency. Verify lower bounds against rules, rates and physical constraints.
One slow run sets no floor. A required fresh 20-second observation on every
candidate rules out a six-second median. Report the binding limit and pursue
justified smaller gains without moving required work beyond acceptance.

For each representative change, model tests taking zero seconds. Keep the
current event graph, queues, provisioning, planning, setup, transfers, cleanup
and final statuses. Recompute the critical path and each rounded charge, then
recalculate median, p95 and cost per acceptance. Separate fixed requirements
from observed overhead that could change. If tests alone cannot reach the
budgets, try avoiding an equivalent event or combining work before allocation
on existing runners. Preserve mandatory events and approvals.

Freeze the traffic mix, submission timing, capacity, platform mix, cache states
and known failures. Include abandoned revisions, shared edits and releases.
Keep replay isolated from publication and deployment. Agree owners, limits,
rollback and the threshold for a useful gain before spending.

## Count demand before selecting successful runs

Fix the period, included repositories, events and candidate identity first.
Keep one row per required candidate and link its runs, attempts and jobs.
Separate changes from revisions and first attempts from eventual outcomes.
Report the count and reason for every exclusion. Split by event, workload,
operating system, runner class and cache state when these change the result.

- Count first passes over candidates whose first verification started and
  produced a determinate result. Include assertion failures and timeouts.
  Show all demand too, including pending, blocked, superseded and interrupted
  attempts without an answer. Report infrastructure losses separately.
- Classify failures from the earliest useful diagnostic, including setup,
  code or tests, flakiness, capacity, provider, policy and unknowns.
  Rank causes by frequency, time lost and repeat work. Link each to an owner.
- For each accepted candidate measure submission to final required decision,
  including queues, setup, retries, manual gates and reporting. Count overlapping
  waits once. Separately measure submission to first actionable failure and
  first submission to merge readiness across revisions and review delays.
  Check completion rates. Report counts, median (mean of the middle pair
  for even samples), nearest-rank p95 (sorted position ceil(0.95 × n), from 1)
  and range. With few samples show each value. Do not claim a typical tail.

## Reconcile actual executions and charges

1. Record provider, run, job and attempt IDs. Collect usage including setup, planners,
   gates, failed, retried, cancelled and superseded work. Keep pre-allocation
   blocks separate. Confirm allocation and charge status before assigning zero.
2. Count each physical execution once. A partial rerun can list earlier
   successes under new job IDs. Check provider provenance, attempt history,
   runner, steps and original intervals. A matching name or timestamp alone
   cannot prove a copy. Retain links to inherited results. Bound uncertain
   totals or report unknown. Count every genuinely repeated execution.
3. Sum actual start-to-end runner seconds by class. For each provider and
   contract check who bills for which work, including external runners.
   Apply its minimum, rounding unit, multipliers and rate at the documented
   granularity. If each allocation rounds up, sum the individually rounded
   charges. Nine ten-second jobs then use nine whole minutes at a minute unit.
4. Separate gross modelled spend from reconciled charges after allowances,
   credits, storage, transfers and platform fees. Avoid counting one fee twice.
   Give currency, rate date, scope and unknowns. Missing rates or account
   records leave invoice impact unknown.
5. Divide all costs in the same window by distinct accepted changes. Include
   abandoned work, full controls, monitoring, shared services, equipment,
   work shifted to developers or schedules, and maintenance. Amortise initial
   setup and trials once over a stated useful life. Count a change once across
   revisions. Charge a batch once and count each accepted change in it. If no
   changes land, report totals only. Unknown material costs block a savings claim.

Compare repositories against their own controls. For pooled results sum costs in
one currency and accepted counts, then recalculate percentiles from observations.
Never average percentages or percentiles. Monitor retries, missed defects by
severity per 100 acceptances over equal follow-up, waits and coverage. Revalidate
after changes to rates, dependencies, platforms or release rules.

## Trace the wait

Inspect routine successes, failures and slow outliers. Trace report generation,
bytes sent, transfer time, server responses, retry delays and post-job work
separately through the required decision. A small report can wait on service
backoff. Check request timings before changing compression or splitting tests.
Keep the report mandatory and resolve unknown effects before retrying.

Inspect a representative successful run and its dependency graph.
Find the critical path: the dependent jobs that determine completion time.
If a slow job reports one duration for several parallel commands, use its logs
to line up their start and finish times. Include commands waiting for a worker.
Identify which command or sequence finishes last and how much earlier the next
one finishes. For example, if two commands start together and take 16 and 4 minutes,
halving the shorter one saves no elapsed time unless it frees a shared resource.
After a change, check which command now sets the wait and measure the whole job.
Separate queue time, setup, verification, total pipeline elapsed and aggregate job execution.
Record failures, cancellations and retries separately from successful samples.
Measure complete commands, including normal cleanup.
Cache and temporary-file maintenance can change duration without changed tests.
Preserve cleanup, retention and provider pacing policies during comparison.

Save run links, event and target branch, source revisions or trees, dependencies,
runner classes, worker settings, cache conditions, commands, coverage, skips and sample count.
Record actual checkout revisions and trees, or artifact digests, alongside event head metadata.
For temporary merge commits, compare the tested tree with the reviewed and integrated trees.

First ask whether the work needs to run at all, then make the remaining work faster.
Choose the smallest change that addresses the measured bottleneck.
Consider dependency cleanup, correct caching, duplicate work, worker counts,
equivalent result reuse or affected checks. Reuse the existing task graph.
A longer individual job may be off the critical path; speeding it up may not help completion.
Removing work off the critical path can cut compute while feedback time stays the same.

## Keep proof effort proportionate

Before implementation or custom benchmarking, estimate absolute savings per run,
run frequency and how long the improvement is likely to remain useful.
Include faster feedback and concrete reuse opportunities, alongside investigation,
implementation, benchmark execution and ongoing maintenance effort.
A large percentage on an infrequent short job can have little practical value.
Set a bounded proof budget and a success or stopping criterion before spending more.

Start with existing timing and execution reports and the smallest credible
comparison of equivalent workloads. Match the claim to the evidence available.
Screen process, worker and cache candidates on the target operating system and
runner early. A local speed-up does not establish a CI gain. Where possible,
use native flags in existing diagnostics before building more proof machinery.
Add instrumentation or samples only when missing evidence, variability or risk
could change the decision. Stronger claims need stronger evidence.
Do not copy a worked example's harness or sample count into every repository.

Reassess when proof costs grow or expected gains shrink.
If further effort outweighs the likely benefit, stop and report the limit.
If the improvement remains unproven, retain the proven path and say so.
Do not keep rerunning to obtain a favourable result.

Proportionality limits optional optimisation and benchmarking effort.
It never waives required tests, assertions, coverage, checks, independent reviews,
security controls or release gates. Change the scope or strength of a performance
claim rather than weakening verification to fit the budget.

## Validate and benchmark

### Compare equivalent workloads

Freeze each candidate during measurement. Keep setup environments outside scanned source directories.
Compare equivalent workloads and disclose changed conditions, including added regression tests.
State whether the comparison changes source, execution layout or both.
For a source-only claim, compare original and changed source under the same orchestration.
For a layout-only claim, freeze application code, tests and verification inputs independently of that layout.
A bundled comparison supports only the combined change; component attribution needs separate controlled comparisons.
Include added regression checks in every measured path that executes them.
A separate harness can vary orchestration while keeping inspected CI definitions identical.
Record the harness revision and actual checkout; diagnostic runs must not satisfy release acceptance.
Compare test identifiers, resolved suite selections, skips and platform matrices, not counts alone.
Distinguish discovery inventories from observed execution results and retain reported skips.
Compare execution outcomes, duplicate identifiers and individual pass/skip identities when available.
Distinguish fixture skips from cases that started. Retain their reasons and account for suppressed cases.
Declare expected platform skips before execution and retain their reasons.
Verify active execution of the same behaviour on a supported platform.
Refuse unexplained missing cases or reports; an absent result is not a skip.
Neither inventories nor summary counts establish line or branch coverage.

### Control the measurement

Set a finite sampling and replacement rule before execution. Interleave comparable runs when practical.
Record every warm-up, failed attempt and rerun.
Decide sample eligibility from declared input checks before comparing timing totals.
Diagnose test failures before using an infrastructure replacement allowance.
If an unrelated fixture defect invalidates a comparison, preserve assertions, correct both arms and restart the cohort.
When the fixture change is the optimisation under test, retain a passing original control and require equivalent observed case outcomes.
After an unplanned correction to measured source or execution inputs, start a new comparison cohort.
Stopping an invalid measurement does not abandon an authorised correctness fix.
Further measurement still needs a finite, declared budget; a correction does not grant unlimited attempts.
Pin relevant runtime versions for the comparison when practical; moving selectors can resolve differently across runner images.
Resolve relevant implicit runtime inputs, including those changed by setup tools.
When they affect verification, pin them or compare effective content fingerprints.
Check actual toolchain and runner-image versions. Matching labels do not establish equal environments.
For nested shells or account changes, record the effective tools and capabilities from the process and account that run verification.
A parent shell's metadata does not prove a child's resolved tools or capabilities.
Record logical CPU counts and architecture for each runner role.
Disclose changed conditions or analyse separate cohorts. Keep instrumentation from warming only one candidate.
Define elapsed time through the last relevant completion, including reports, cleanup and any final static gate.
Dependency waiting is not pure queue time.
Disclose resource contention between concurrently measured paths.
For affected verification, compare a full control with representative selections on the same candidate and runner profile.
Include a scope-union check when selection applies. Full-only verification needs no artificial selection experiment.
Record added safety-test overhead, including shared checks on affected paths.

### Check the real path

Check local execution and the actual authorised remote path.
Confirm reports identify the intended candidate, expected suites, skips and completed results.
A simulation proves its model; it does not prove provider execution or deployment.
Verify the integrated tree matches the passing candidate before claiming integration complete.

### Report results

Report elapsed time and aggregate execution separately, with every sample, medians, ranges and cache limitations as applicable.
Separate the changed job's duration from setup and unrelated-job variation.
Do not attribute the whole aggregate difference to the change when other durations vary.
Explain tradeoffs: overlap can reduce waiting while adding setup and runner use.
Report joined elapsed time separately from each concurrent branch's duration.
Individual branches can take longer while the joined wait shrinks; their wall times do not measure CPU use.
Label one successful pair as observed evidence, not typical savings or reliability proof.
If using a conservative sensitivity model, declare its assumptions and acceptance rule before opening timing totals.
Favour the control and penalise the candidate for unrelated observed variation, including setup, queues and final checks.
Keep measured durations for the intended changed work and include all added verification.
Report actual and modelled results separately.
The model neither proves environment equivalence nor bounds unobserved variation.
Required input checks and functional acceptance still apply.
Use additional comparable samples when variability could change the decision; avoid rerunning solely for reassurance.
Do not weaken assertions, timeouts or failure reporting to obtain a better number.
