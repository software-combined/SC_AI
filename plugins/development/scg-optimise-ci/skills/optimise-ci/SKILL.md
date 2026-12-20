---
name: optimise-ci
description: Diagnose slow, failing, flaky, blocked or costly CI and local tests. Use for billing or service holds, repeated agent runs, test growth, coverage gaps, affected checks, runner setup, pipelines and deployment verification. Preserve regression tests, at least 90% production line coverage and stronger gates.
---

# Optimise CI

Improve feedback time, acceptance time or cost without losing evidence.
Aim for 99% lower all-in cost per distinct accepted change and 99% lower
median and p95 (95th percentile) time from candidate submission to required
decision. Test feasibility first. Each must fall to at most 1% of its own
positive matched baseline to claim the goal. Report smaller gains honestly.
Start on existing infrastructure. Use the repository's rules and tools.
Model zero test time with all remaining costs and waits before tuning suites.
This skill grants no permission to spend, change settings, publish or deploy.
See [automatic updates](../../references/updates.md) for delivery.

## 1. Establish what actually ran

Identify canonical local commands, required remote checks, deployment triggers,
ownership rules and release gates. Check whether a push deploys immediately.
Read repository instructions, task scripts, CI definitions and dependency locks.
If remote CI is absent, improve the local path and report that boundary.
Map saves, agent loops, pushes, pull requests, merge queues, schedules and
promotions to the exact candidates and checks they exercise.

Read the [measurement guide](references/measurement.md) for the baseline
and comparison. Include failures, cancellations, holds and every attempt.
Count physical executions once even when a rerun relists earlier successes.
Separate wait, runner seconds, provider-rounded charges and actual invoices.

- For paused services or no start, check event eligibility, policy, approvals,
  quota, billing, provider health and runner availability separately. Check
  both the orchestration service and external runner. Preserve the message,
  identify the owner and report unknowns. Resolve blocks before scheduling work.
- For a failed run, find the first causal step. Preserve its report and
  reproduction command. An unchanged assertion failure followed by a pass
  stays red. An unexplained timeout remains unresolved. Only provider-proven
  infrastructure loss can qualify for a bounded equivalent replacement under
  repository policy. Keep both attempts, costs and first-attempt outcomes.
  Reconcile external effects or prove duplicate prevention before retrying.

## 2. Protect coverage and behaviour

Apply the [coverage and regression checks](references/regression.md) before
and after the change. Require **at least 90% of all executable production
lines in each measurable production unit**. Define units before measuring.
Record the existing and required floors. Preserve higher baselines and
stricter repository, package, branch, function, platform and changed-line
gates. Exclude test drivers. Show hosted and supplemental results separately.
Enforce the whole-source threshold on raw counts through a blocking check. Include
unloaded files and merge compatible hits once. Selected tests cannot certify
the whole repository. Missing or invalid evidence blocks acceptance.
For non-code work explain applicability and require relevant checks such as
schema validation, link checks, rendered previews or policy tests.

If below 90%, report the shortfall and protect existing checks while closing
the gap. Preserve independent product failures and assign them to an owner.
Withhold acceptance until coverage and required checks pass. For each
new or removed test name the defect and observable behaviour. Prove the
retained regression fails on the defect and passes on the fix. Measure the
added monthly cost and wait. Retain unique guards. Replay all protected faults
against the combined retained suite before any owner-approved removals.

## 3. Choose the smallest measured change

Estimate seconds saved per run × frequency, implementation and maintenance
cost, and the evidence needed to decide. Set a bounded comparison and stop
rule. Keep a cheap full run when a new framework would cost more than it saves.
A small repository needs no artificial domains.

Read the applicable [execution rules](references/execution.md) before changing
events, jobs, setup, caching, selection, plugins, vendors or deployments.

- Look for work to remove on ordinary successes. Test combined changes to
  setup, suite placement and overlap against held-out runs. For job changes, show
  one row per planner, worker and serial gate, even if the value is unknown.
  Give allocations, wait, runner seconds and rounded cost for each. Then
  compare net cost and critical-path wait.
- Bind tools and checks to one trusted plan. Omit only proven-empty work when
  status rules allow. Reject drift and any missing planned success. Preserve
  named checks and verify the final gate on failure, cancellation and skips.
- Default to full on uncertainty. Compare new selectors against full runs in
  shadow before granting skip authority. Keep an immediate return to full.
- Recheck the final combined tree when its target moves. Reuse only trusted
  equivalent evidence. Reconcile failed deployments against actual state.
  Keep fixtures separate from target settings and preserve release approvals.

## 4. Leave discoverable rules for coding agents

In implementation mode, add or update persistent repository instructions.
Measure a fast local command with identical focused tests and defect detection.
Document it first, then the mandatory checks on the combined candidate.
Follow [the repository rule checklist](references/agent-rules.md). Link the
actual agent entry point to one owning policy. Reuse complete rules unchanged.
For a read-only assessment, show gaps and the exact proposed patch without
editing. Do not change global settings.

## 5. Verify and report

Use the measurement guide's equivalent workloads, execution identities,
comparison controls and real-path checks. Change only the measured variable
when attributing a gain. Preserve security, independent reviews and release
gates. If evidence is missing, retain the proven path and state the exact gap.

Report the decision, bottleneck, window, inputs, sample sizes and before/after
values for first-pass reliability, median and p95 waits, total compute and
cost per accepted change where available. Include coverage counts and gates,
named regressions, exclusions, limitations and the fallback. Separate local
findings, modelled estimates, hosted evidence and deployment state.
Confirm a fresh agent can find the rules and run the documented commands.
Record their paths, observed results, remaining gaps and a repeat check that
adds no duplicate rules. Accept only a measured gain with required checks intact.

## Examples and skill evaluation

For measured examples and pitfalls, consult the Router's
[job-graph benchmark](references/worked-example.md),
[runner-time benchmark](references/runner-time-benchmark.md),
[complete source and layout comparison](https://github.com/software-combined/SC_AI/blob/023dbe5f752b29a083028e132b09986c82a9419b/docs/ci-source-comparison.md),
[Windows suite split](https://github.com/software-combined/SC_AI/blob/023dbe5f752b29a083028e132b09986c82a9419b/docs/windows-ci-benchmark.md) and
[pinned Windows data](https://github.com/software-combined/SC_AI/blob/023dbe5f752b29a083028e132b09986c82a9419b/docs/windows-ci-benchmark.json), or
[offline fixture comparison](references/offline-fixture-benchmark.md) when relevant.
Their provider, commands and layouts are examples, not requirements for another repository.
For a public example that removed weak tests, selected affected tests and packed jobs, read
[OpenClaw's CI cost reduction](https://vincent.build/openclaw-ci-cost-reduction/).
Its savings are estimates across a changing workload, not a controlled comparison.

When evaluating this skill, give fresh sessions only the prompts from
[the cases](evals/evals.json) and their assigned skill version. Hold the
model and effort fixed. Grade the decision and each expectation separately
against the same rubric. Report misses. The packaging test only checks delivery.
