# Choose safe changes to execution

## If the same work repeats across events

Count full and incremental local runs on saves, agent loops, commits and pushes
per candidate and per accepted change. Include abandoned revisions. Use focused
local feedback and batch related edits before triggering expensive work when
policy permits. Preserve mandatory pre-push checks and immediate deploy guards.

List each event that starts verification: pull request revision, push to the integration
branch, merge queue, schedule, promotion and release. Find suites that repeat on an equivalent tree.
Decide which answer each event needs. A pull request needs its required answer before merge.
A push can run small guards. A scheduled run can cover broader combinations on a named revision.
Reuse a result across events only under the equivalence rule in "Preserve integration and release evidence".
For a promotion, re-evaluate the new event, labels, permissions, approvals and
target even when tree and plan match. Require the complete expected test and
report inventory. Verify each consumer still receives and accepts the evidence.
Missing approvals or reports block acceptance. Reuse only equivalent trusted
passes where policy permits. Run the additional deployment checks. A moved
target or a changed tree needs fresh verification.

A scheduled or background check needs an owner, a named revision, retained results
and a failure report that reaches someone who can repair it. An old passing run never
proves a newer commit. Keep release gates attached to the version being shipped.
Moving a check changes when its answer arrives, never whether a required answer exists.
Changing required checks or branch rules needs the owner's approval.

Cancel only safely superseded verification for the same change, preferably
before allocation. Protect deployments, required evidence and shared consumers.
Verify concurrency keys across forks, events, targets and matrix entries.

## If changing the job graph

For a costly recurring success, replay a few plausible layouts on the same
timeline. Place compatible whole suites in idle capacity. Remove duplicated
tool setup, share a proven build or isolated service, and overlap independent
work. Model them together so savings never count the same minutes twice.
Measure CPU, peak memory, new startup and failure costs, per-job rounding and
the final gate. Identify which job would now finish last.

Choose on earlier runs, then test on reserved later runs with the same output
and failure checks. Vary overhead by a few seconds and reject a fragile win.
Confirm on representative hardware without retries. A local setup improvement
can leave both the bill and end-to-end wait unchanged. Avoid a new dependency
for an unproven gain.

Remove a dependency only after checking artifacts, generated inputs, services,
credentials, shared state and required execution order.
Independent jobs can overlap; build and test consumers must retain their producers.
Overlap only work with isolated writable state, keeping shared preparation before its consumers.
Require every branch to pass before downstream work starts.
Check runner capacity and contention before adding workers or jobs.
Where the test framework supports isolated workers, compare worker counts within an existing runner.
This can reduce job duration without duplicating runner setup.
Choose parallel boundaries from observed durations and required account,
profile or service isolation, rather than test counts alone.
Preserve fixture groups, ordering requirements and duplicate test executions.
Account for extra setup, artifact transfers and work performed before another check fails.
Splitting jobs changes timeout and retry boundaries; verify that required work can still complete.

More jobs are not always faster. When fixed setup dominates, pack small groups into
fewer jobs so each setup covers enough work. Then balance the groups by measured duration
so jobs finish together: the slowest job sets the wait. Keep isolation boundaries and
rebalance from fresh timings.
Size each runner class for its job. A serial job gains little from more cores;
a memory-heavy job can need a larger machine. A cheaper runner can lengthen the wait.
Lanes split by ownership rarely finish together; compare each lane with the slowest.
Count the serial tail after the last verification job. Each extra aggregation or gate
job pays allocation and setup on every run. Fold report checks into the final required
job where the provider's required-check rules allow.

When splitting a verification plan, compare resolved command and suite identities
across jobs with the unsplit plan. Preserve execution counts, including intentional
duplicates; identify shared prerequisites that each fresh runner must repeat.
Provision each job's tools from its selected suites, including targeted plans.
Check child-process environment inheritance: a job-selection variable must not
silently narrow a nested full check or prevent its intended execution.

Preserve required check names, event filters, path scope, branch rules and matrix coverage.
Check the provider's actual semantics for failed, cancelled, timed-out and skipped prerequisites.
An intentionally skipped job and missing required evidence need different treatment.
Report a deliberate hold, such as a release freeze, as its own outcome with the reason in
the log. A hold that looks like a failure teaches people to ignore real failures.
The final gate must require every applicable result and block incomplete or failed verification.
Diagnostic overrides and metadata-only events must not create passing acceptance evidence.
Establish acceptance authority from trusted provider events, check identity and permissions.
A report flag alone cannot establish that authority.

If the final gate combines reports, require every applicable job's actual status
and reports bound to the same candidate and verification plan. Validate required
fingerprints before comparing them; matching missing or malformed values must fail.
Distinguish a planned job with no work from missing execution evidence.
For partial reruns, select the latest applicable attempt for each job using trusted
run and attempt identity. Retain earlier reports without allowing stale success
to hide a failed, cancelled or incomplete replacement. A rerun can replace
infrastructure loss, never a test failure on the same candidate. Test these paths alongside
diagnostic events and job-specific tool setup before claiming retry support.

Validate the affected event and result paths, including failures and cancellation.
For local process orchestration, exercise real child processes in relevant completion orders,
each failure direction and cancellation. An interrupted child can exit successfully;
the parent must still return failure for an interrupted verification attempt.
Use realistic workflow tests where useful, then verify the authorised remote path.
Successful YAML parsing or a green aggregate label alone cannot prove complete verification.

## If a worker may be empty

Estimate the value of early checks as the fraction stopped × avoidable cost
per stop less the check's cost. Account for overlapping savings, actual stop
times, maintenance and added wait on passing runs. Make the earliest safe decision. A step condition after checkout can save setup
but still pays for allocation. Count fixed job, service and gate costs as well
as the new planner. Do not assume saved runner seconds shorten the critical path.

- Use a trusted pre-allocation plan only if it can determine every required
  scope, prerequisite, tool and expected result without the skipped setup.
  Bind it to the candidate, base, event, policy version and resolved inputs.
  Missing history or uncertain impact requires full work. If setup is needed
  to decide, run setup. A failed planner must block or demonstrably run full.
- Where status rules allow, omit proven-empty allocations at job or matrix
  creation. Carry the positive reason and expected empty set to the final
  check. Otherwise keep each required status under its existing name and
  report the explicit no-work decision. Test an all-empty matrix too.
- Recompute the plan before execution and check it at the final gate. Reject
  drift. Require every planned non-empty job to succeed with valid matching
  evidence. Block skipped, missing, failed, cancelled or timed-out work.
  A gate that only rejects explicit failures can silently accept a skip.
- On GitHub, check workflow filters, job conditions and dependency propagation
  separately. Keep the required gate reachable when dependencies skip or fail.
  Exercise normal, empty, uncertain, stale, metadata-only and cancelled cases
  against the actual required status rules.

## If reducing preparation or build work

Run cheap integrity checks first when dependencies permit.
Prove required failures block downstream work, and retain failed reports.
If results persist, invalidate stale success before an attempt while retaining prior reports.
Faster failure feedback does not prove a faster passing run.

Fetch only what a job needs. A blobless clone keeps history for comparisons and fetches
file contents on demand; a shallow clone can omit the merge base. Confirm the diff is
correct and that on-demand fetches do not erase the saving.

Prepare shared outputs once per invocation when consumers can safely reuse them.
Keep standalone commands self-contained and verify changed inputs rebuild before their consumers.
Preserve test typechecking, required verification builds and target-configured final builds.
Remove only work that contributes neither required evidence nor the published artifact.
Keep final build configuration and required privacy or authentication guards in their existing order.

## If caching dependencies or results

Cache downloads and toolchains, not test outcomes. Reusing a test result follows the equivalence rule
in "Preserve integration and release evidence".
Cache keys must account for relevant sources, dependencies, toolchains and environments.
Prefer the platform's own switch: setup-python `cache: pip`, setup-node `cache: npm`, setup-uv `enable-cache`.
Let only trusted runs, such as protected branches, write shared caches.
Configure untrusted or fork runs to restore only, so they cannot poison later results.
Audit actual restore and save logs from a bounded, representative run history.
Record exact hits, fallback restores and misses with keys, tool versions, events
and branch scope. A configured cache or empty provider inventory is not proof
of effectiveness; managed runners can use a separate cache service.
Compare restore, install and save time with the uncached work they replace.
Check which successful runs can seed future consumers, including new pull requests.
Do not add recurring warm-up jobs unless their cost is justified by measured reuse.
Key each cache on the lock or requirements files that resolve it, plus any toolchain version those artifacts need.
A cache miss must run the same install and the same tests, only slower.
Check that compilation and runtime caches preserve instrumentation. Use the
tool's opt-out for precise coverage when cached code reduces its accuracy.
Verify a cache change with one cold run and one warm run of the same revision, and report both.
A cache that changes resolved versions, hides a failed install or lets a required check skip is a defect, not an optimisation.

## If selecting affected checks

Use one verification policy for local and remote entry points where applicable.
Keep provider event context and reporting in small adapters.

- Map complete owned suites and runtime consumers, including authentication hidden inside feature folders.
- Include non-imported inputs: fixtures, assets, generated files, templates and dynamic loading.
- Use observed reads where available. An import graph or passing trace misses some inputs.
  Always run checks with unbounded inputs such as time, secrets, network, environment or containers.
- Combine changed scopes as a union. Run shared checks once and include affected consumers and integration checks.
- Preserve justified universal checks. Backend changes can affect packaging, migrations or infrastructure tests.
- Run full for shared foundations, policy changes, unknown ownership or unproven impact.
  Default to full for dependencies and locks. Narrow only when repository policy
  permits and the resolved graph proves isolation, including transitive consumers,
  install scripts, workspace tools, shared lock sections and generated outputs.
  Invalidate affected caches. Include all required runtimes, services and build tools.
- Preserve ownership across deletions and moves using both revisions. Collect staged, unstaged and untracked inputs separately, then union their impact. Opposing edits must not cancel out of selection.
- Fail visibly when an expected suite is absent. Propagate command failures, interruption and invalid exit results.

Expose selected scopes, reasons and fallback decisions. Retain an explicit full mode.
Bind the plan to its candidate, baseline and local inputs, including file content and symbolic links.
Recheck before execution and refuse drift. Derive tool provisioning from the same execution plan.
Unknown requirements retain safe prerequisites or full verification.
Keep selection policy tests inside the required verification path.
Test realistic counterexamples: combined scopes, shared callers, hidden authentication,
filesystem inputs, deletes, unknown paths, missing history, absent tests and command failure.
Each test must catch a named defect.
Where a full run already exists, compare its failures with what selection would have chosen for the same change.
A failure that selection would have skipped is a selection defect.

Before a new selector, model or history-based ranking may skip tests, run it in shadow.
Record its choice before execution, run the full set, and count failures it would have missed.
Set an owner-approved miss budget, an immediate switch to full and a review point.
Count independent representative faulty changes where full verification found a
defect. Record each missed failure. Clean builds, synthetic faults and reruns
of the same defect add no independent real faults.
With zero misses in N such changes, the one-sided 95% binomial upper bound is
`1 - 0.05 ** (1/N)`, about 2.95% for 100. With no faults, the rate is unknown.
Keep full verification if independence, representativeness or the budget is
unproven. Require owner approval for a limited trial. Keep representative full
controls and risky cases, comparing execution identities, skips and coverage.
On a miss, unexplained omission, unreliable input or coverage breach, block the
candidate, restore full checks, retain reports, fix the policy and revalidate.
Never use statistics to waive a required check.

## If updating plugin content

A small skill or guide update can use complete checks for its plugin
when repository policy permits. Derive the scope from package ownership and
runtime consumers; a small diff or a Markdown filename alone is insufficient.
Validate skill format and each supported client manifest. Keep checks for public
content, package contents, installation and delivery, plus applicable platform checks.

Use the same conservative selection policy locally and in CI.
Executable changes, shared dependencies, verification policy changes, mixed
scope, unknown impact or unreliable comparison history retain full checks.
Validate a changed selection policy with full verification before relying on it.
Then confirm a representative authorised plugin update takes the targeted path.
One confirmed execution establishes routing. Typical speed or reliability claims
need further evidence.

Do not repeat unrelated application suites solely because a content update is
committed, promoted or released. Retain required check names, secret scans,
independent reviews and release gates. A small text diff never waives them.

## If assessing an outside CI tool

Treat a vendor's speed and selection claims as unverified until measured on the target repository with this method.
Read its documentation and limits, not only its marketing. Before relying on it, establish:

- How it selects checks or reuses results, and at what granularity.
- Which inputs it cannot track, and whether those checks always run.
- Its fallback for unknown impact, and how it detects missed selections.
- How it treats flaky tests and retries.
- Where code, results and logs run and are stored, for how long, how deletion works and what security assurance it holds.
- Whether required check names, branch rules, secret scans, reviews and release gates still apply, with results from trusted provider events.

Sending private code to a new service needs the owner's approval. This skill grants none.

## Preserve integration and release evidence

Use the correct comparison base for each event. Verify the final combined candidate.
Refresh the actual target revision when it advances; cached pull-request metadata may lag.
Reuse a test result only when tested inputs and the relevant environment remain equivalent.
Check suite and policy identity, dependencies, toolchain, configuration,
permissions, environment, data and artifact provenance. Reject untrusted reports.

When a merge queue or batch tests several changes together, verify the combined tree that will land, not each branch alone.
If a batch fails, find the cause by testing subsets on the same base.
Removing a change creates a new candidate; it must pass before it lands.

For deployment verification over accumulated changes, compare against the last proven deployment to that environment.
Prefer an authoritative deployed-revision receipt.
A skipped deployment or successful credentials check cannot advance this baseline.
Older runs can deploy later through reruns, so inspect enough history to establish completion order.
Incomplete history, ambiguous state or incompatible policy requires full verification.
A failed deployment can have partial effects. Retain failures, reconcile actual
state and require full verification until a trusted deployment restores a
known baseline. Never replay uncertain writes to test a speed change.
Exercise the target entry point. Prove fake provider settings stay in tests
and builds, synthesis and rollout use approved target settings.
Retain deployment approvals, identity checks, immutable artifacts and acceptance gates.
This skill grants no permission to deploy or bypass protection.

Separate verification selection from artifact rollout.
Exclude inputs from rebuild fingerprints only when their runtime irrelevance is explicit and proven.
Keep unknown fields and runtime build inputs. Test invalidation with the actual builder.
Where artifacts are reused, compare runtime content, configuration and startup before deployment.
Read back the authorised deployment's artifact identity, runtime health and published assets where applicable.
A stable fingerprint alone does not prove a correct deployment.
