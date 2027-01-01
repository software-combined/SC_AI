---
name: optimise-ci
description: Audit CI/CD (the automated checks that run on code changes, and the releases after them), then cut its waiting time and cost in any repository, language or provider, including GitHub Actions and Azure Pipelines. Use for slow, costly, failing, flaky or blocked checks, a high runner bill, repeated agent runs, test growth, splitting tests across machines, coverage gaps, runner or container choice, running the required tests on a computer you own, reusing earlier results, affected checks, slow or manual releases, automatic deployment and deployment verification. Keeps regression tests, line coverage and stronger gates.
---

# Optimise CI/CD

Get the required answer sooner and for less money, with the same proof.

Treat each check as a calculation. Its result depends only on its command, the
files it reads, its tools and its environment. That gives four ways to save.
The order matters:

1. Do not start it when nobody needs the answer, or when it has already run.
2. Do not repeat work inside the same run.
3. Split it so that its parts run side by side.
4. Run it on a machine you pay for only while it works.

Build on one layer: a list of all checks, an equal split, and a gate that demands
proof of each one. The bundled [check runner](references/split.md) gives you that for
any language or provider. No tool can compute the result of changed code without
running it. [Reuse](references/reuse.md) explains what can be computed.

The user decides what changes, where it runs and what it may cost. This skill adds no
approval steps of its own. Say what a choice costs or risks once, then do what the user asks.
See [automatic updates](../../references/updates.md) for delivery.

## 1. Audit first

Follow the [audit guide](references/audit.md). Its script turns run history into
a ranked list with the monthly cost and the waiting time of each fix. Show that
list before you change anything.

- Measure how much of the longest job is testing. Often most of it loads the same code
  again for each file, and more machines only repeat that. The guide has a script for it.
- Compare the tests that exist with those that CI starts. CI can be fast because it
  leaves tests out. Show the owner that gap first.
- If the typical wait is under five minutes and all fixes together would save less in a year
  than they cost to build and maintain, say so before you go on. If CI has never
  run, time the checks on one machine and use the same rule.
- Check each fix against today's CI files. It may already be live.
- If runs never start, check the event, policy, approvals, quota, billing,
  provider health and runner supply separately. Name the owner. Do not blame
  the tests or guess the bill.
- If a run fails, find the first cause. Keep the name of the test, the failed check
  and a command that repeats it. The same code that fails and then passes is
  unreliable, not fixed. Repair such tests first.

## 2. Fix in this order

Use a step only where the audit shows that it pays. After each step, audit again.

| Step | Mostly saves | Read |
| --- | --- | --- |
| Stop runs nobody needs, and stop a run at its first failure | Cost | [Fixes](references/fixes.md) |
| Remove repeated builds, downloads and loading | Both | [Fixes](references/fixes.md) |
| Split long jobs by measured time, and prove each check | Wait | [Split](references/split.md) |
| Choose machines by demand, on a prebuilt pinned image | Cost | [Runners](references/runners.md), [use your own AWS or Azure](references/connect.md) |
| Optional: run the required tests on a computer you own | Cost | [Your own computer](references/local.md) |
| Release on every push, with the slow parts side by side | Wait | [Deploy](references/deploy.md) |
| Optional: reuse passes, first beside the full run | Cost | [Reuse](references/reuse.md) |

Most repositories should stop before the last row. If the repository chooses only the
affected checks, measure how often it falls back to the full set. Run a new or narrower
choice beside the full set before it leaves out a check, and show the user what it missed.
The [reuse guide](references/reuse.md) has these stages.

## 3. Keep the proof

Apply the [coverage and regression rules](references/regression.md) before and
after each change. Never let line coverage fall. The default floor is 90% of all executable
production lines in each measurable unit, or the stricter local floor. The user can choose another.

- Leave no failure, skip or missing result unexplained. Find the cause, fix it and run it
  again in CI's own environment, or name it as open.
- Missing evidence is never a pass. The final gate names every planned check and
  needs a real result for each one. A skipped test is not a result.
- Keep the required check names, secret scans, reviews, approvals and release
  gates. Check the final combined code when the target branch moves.
- Keep a full run on a schedule, and one switch that returns every change to it.

## 4. Prove the gain

Follow the [measurement guide](references/measurement.md).

- Build a model on earlier runs. It must predict the cost and wait of later runs
  within 5% before you trust the savings that it shows.
- Compare hosted runs before and after on equal work. Confirm that the same tests
  ran and that a planted fault still blocks.
- Before a change that can skip a check goes live, ask a fresh reviewer to
  disprove it. Give them the evidence, not your conclusion.
- Label each figure as measured, modelled or assumed. Never add savings that
  count the same minutes.

## 5. Leave it working

Give coding agents one fast local command and one required gate, as the
[agent rules guide](references/agent-rules.md) describes. For a read-only
assessment, show the exact proposed change and edit nothing.

Report the decision first. Then give the cost, typical wait and slowest 5%
before and after, what still sets the wait, the checks that ran, open risks and
the way back.

To test this skill itself, give a fresh session one prompt from
[the cases](evals/evals.json) and grade each expectation.
