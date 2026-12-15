# Build from source

Read the current owning repository's instructions, engineering standard,
package README, tests and release procedure. For a new package, inspect a
similar one. Follow the component registry for domain-specific paths and
checks. Use one owned worktree from the correct base. Leave the primary
checkout untouched.
Use the applicable [workflow pattern](patterns.md) for webhooks, scheduled
scans, files and child workflows. Include the contract in the README.

## Define the result before editing

Record the [contract](templates.md#workflow-contract) and a realistic
trigger-to-destination test. For example, a deal entering a chosen stage
produces one team notification. A duplicate delivery produces no second
post. Decide whether leaving and re-entering the stage is a new event.

For production-impacting work compare current source, generated output,
published version, pending draft, callers, credentials and other writers.
Record gaps and stop on unexpected drift. If retries, concurrency or
partial failure could corrupt data or duplicate an external action, map
states, guards and transitions first. Check the invariants with a bounded
TLA+ model and TLC before editing the workflow. Include simultaneous
deliveries, a crash after provider acceptance and a restart.

## Design the smallest reliable path

1. Prefer one provider event per outcome. For Attio changes, filter the
   webhook subscription by object and attribute. Verify the signature on
   the original request bytes using the provider's current specification.
   For Microsoft Graph, validate the endpoint, check `clientState`, renew
   before expiry and handle supported lifecycle events. For schedules set
   `settings.timezone` explicitly and test clock changes.
2. Authenticate at ingress and reject malformed or out-of-scope events.
   Respect the caller's response deadline. Acknowledge acceptance only
   after safe handoff. If using Respond to Webhook, cover every reachable
   response path with an appropriate status and sanitised body.
3. Read current authoritative state. Handle every page, ties and partial
   results. Advance a cursor only through confirmed work. Bind database
   values as parameters. Never use an incomplete lookup to justify creation.
4. Use native app nodes, then core nodes, then HTTP Request with a scoped
   credential. Reserve Code for tested transformations. See
   [mechanics](mechanics.md) and [agent controls](agents.md).
5. Assign one writer per field. For reversible updates compare fresh state
   and protect against concurrent changes. For a harmful repeat, use a
   stable business event key. Prefer provider-enforced idempotency.
   Otherwise serialise or atomically claim the event before acting.
   Checking a marker and setting it later is racy.
6. Read back the result. If a send or write times out, preserve the
   original attempt and stop. Retry only with provider-enforced
   idempotency for that operation or conclusive evidence it ended without
   effect. A local claim, an empty search or elapsed time alone cannot
   settle it. Keep recovery scoped to unfinished work.
7. Set `settings.errorWorkflow` from the owning configuration. Verify the
   shared [error workflow](https://docs.n8n.io/flow-logic/error-handling/)
   starts with Error Trigger. Connect any node error output to a real
   handler. Fail explicitly on invalid business results that would otherwise
   look successful. Bound retries to transient, repeat-safe operations.

For paid work enforce [cost limits](release.md#paid-or-bulk-work) before
the paid node. Keep secrets in credentials or the approved secret store.
Keep identity, operator settings and business rules separate. Follow the
owning family's source for operator-managed values and update its guide.

Justify polling, duplicate triggers or guards, overlapping writers, durable
state and custom recovery with the [complexity review](templates.md#complexity-review).
Use subworkflows for cohesion, reuse, testing or isolation. Record caller
permissions, typed input and output, per-item or batch execution, waiting
behaviour and who owns retries. Keep coordination with one owner.
Before adding a fallback or leaving an old path active, explain the
failure it covers and its removal condition. Separate unrelated outcomes.
An existing path over a hard source limit needs extraction before new
behaviour. Keep notifications actionable.

## Build and check

- A small cohesive workflow can use a single `build-workflow.mjs`. For
  complex logic, agents, paid calls or multiple phases, keep a thin builder
  over the needed parts of `src/` such as config, nodes, edges, policies,
  pure runtime functions and tests.
- Build and verify one phase at a time with synthetic or sanitised fixtures.
  Assert what the next node receives. Test allowed, blocked, missing,
  ambiguous, repeated and failed inputs. Cover simultaneous attempts,
  unknown outcomes and zero caps where relevant. Compare embedded code to
  its tested source. After two failed fixes, return to a known-good
  baseline. Make at most one more attempt backed by new evidence.
- Use the documented build command. Check what its flags actually do.
  Regenerate `workflow.json` and any `snapshots/workflow.deploy.json`.
  Parse both, inspect the diff and confirm a second build is stable.
  Reject pinned data, secret values and production webhook URLs. Rebuild
  affected consumers of shared changes.
- Check current node metadata and validate complex nodes and the entire
  deployment graph with an authorised validator. Run package tests,
  parity, policy, credential placeholder, canvas layout and staged source
  limit checks. Keep operator notes in sync with the canvas. A required
  check that cannot run leaves the handoff incomplete.
- Update the README, retention decisions and expected tag changes. Stage
  only intended paths. Run the required independent pre-commit review and
  hooks. Check for deployment triggers before pushing or merging. Follow
  the owning release rules for integration. Stop at the requested stage.

## Package example

For the `Workflows/<slug>/` layout, start with `README.md` and
`build-workflow.mjs`. Keep tested functions in `src/runtime/` and use
`src/workflow.config.mjs`, `src/nodes/`, `src/edges/`, `src/policies/`
and `src/tests/` only as needed. Follow a registered component's own path.
Check the repository's naming rules. Common forms are `System - Purpose`,
`TEST - Purpose` and `TEMP - Purpose`. Plan temporary cleanup in the approval.

Use the package's actual build command first. Compare generated outputs
with the committed files before changing source, then with the intended
change. An unchanged second build proves repeatability but can still
conceal stale committed files. Never assume `--check` prevents writes.

Where supplied, give `scripts/workflow-canvas-annotations.mjs` a
`workflowSummary` and `sections` with title, operator summary and exact
node names. Explain decisions and outcomes on the canvas. Confirm these
commands exist and inspect their effects before using them at the repo root.
Set `pkg` to the verified package directory.

```sh
git status --short -- "${pkg:?}"
node --test "${pkg:?}"/src/tests/*.test.mjs
node scripts/check-workflow-canvas-layout.mjs "${pkg:?}/workflow.json"
node scripts/check-workflow-source-limits.mjs "${pkg:?}"
```

Run any package validator such as `validate-workflow.mjs`. Check affected
consumers with their family verifier. Where supported, run
`npm run verify:credential-placeholders` for credential changes and
`npm run verify:source-limits:staged` after staging. Record a soft-limit
follow-up if allowed. A new hard-limit violation stops the commit.
Use the [tag procedure](release.md#special-cases) for live inventory.

## Retain useful evidence

Assess captured headers, bodies, files and expected volume first. Where
the owning standard permits routine retention, explicitly set
`saveDataSuccessExecution` and `saveDataErrorExecution` to `"all"` and
`saveManualExecutions` to `true`. Keep pruning bounded. For sensitive or
large data obtain owner approval for each exception before release. Record
the setting, reason, approver, date, replacement diagnostic and review
condition. Assess failed and manual runs separately.
