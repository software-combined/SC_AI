# Release and verification

## Prepare without changing production

1. Check the component registry, current release procedure, integrated
   revision and entire change. Identify workflow, worker, schema, credential
   and configuration changes separately. Check dependencies, callers,
   project permissions, competing writers and rollout order. A dependency
   is not permission to deploy it. Keep business approvals separate.
2. Verify the instance, project, identity, permissions and workflow ID
   against maintained source and live metadata. Keep each tool pinned to
   that target. Distinguish the server, n8n-cli and MCP versions. Default
   the beta client to reads. Definition writes through it also require
   a designated package route, no safer approved option and explicit
   acceptance of the beta risk for this change.
3. Capture a protected baseline per target. Compare draft **and**
   published graphs, version IDs, activation state, settings, credential
   references, webhook paths, tags and live-only state such as `staticData`.
   For creation prove absence and check path collisions. For an unpublished
   workflow verify that state. A denied or incomplete read proves neither.
   Preserve pending edits. Stop on unexplained drift or concurrent editing.
4. [Regenerate and validate](build.md#build-and-check) the exact deployment
   artifact. Record its revision and SHA-256 digest. Check credential IDs
   and types, required variable names, paths, shared error route, retention
   exceptions and package prerequisites. Resolve placeholders before use.
5. Establish how the target version and transport handle
   [publication](https://docs.n8n.io/workflows/publish/). Updating an
   already published workflow can go live immediately, including settings
   and rollback. Verify this before proceeding. If immediate, complete
   pre-publication checks first and explicitly obtain authority for that
   live effect. If checks require an inactive target, plan a separately
   approved pause. Never assume a draft-only update.
6. Plan how to preserve live state, recover each changed unit and restore
   its original activation state. Include a safe stop for partial failure,
   what cannot be undone, verification and cost. Use the
   [approval request](templates.md#approval-request). Hold for any missing
   approval or prerequisite. Never use a live run to obtain missing approval.

For a package with a signed webhook and a separate worker, list the
required secret variable by name, its provisioning owner, retention
exception and replacement evidence. Verify the approved worker revision
before a dependent workflow. Deploy and read back the inactive candidate
where required. Complete any required pre-activation trial **before**
activation. Use only a separately approved, isolated test path. If the
required trial cannot run safely, hold activation and resolve the sequence.
For a contract requiring a valid signature to return 2xx and a bad one
to return 401, check both responses, one expected downstream result and
no effect for the invalid request. Never record signatures or raw bodies.

## Execute only the agreed action

- Before replacing a definition, require a write that rejects a stale
  version or secure exclusive editing from the final comparison through
  readback. If neither is possible, stop. Pausing triggers does not lock
  the draft. Apply the same protection to rollback.
- Immediately recheck the artifact digest and compare live state with
  the approved baseline. Transport only the complete generated candidate
  via the package route. On a version conflict, preserve the other edit
  and reassess the change before proceeding.
- Read back the full intended change and preserved fields, including both
  graphs and version IDs where applicable. Wait for pending publication
  to settle. A matching name, node count or active flag is insufficient.
- Before a distinct publication, activation or trigger cycle, complete
  validation, readback and required pre-activation tests. Require separate
  exact authority. Check that the version about to go live is the verified
  candidate. Where activation publishes the current draft and cannot pin
  a version, protect it against concurrent edits through readback.
  Activate one at a time and check registration and readback.
- Observe an authorised natural execution or use only the approved bounded
  test through the designed trigger. Verify the actual destination, expected
  non-writes, duplicates and usage. Report incomplete proof explicitly.
- On timeout, stop and reconcile with version and destination evidence.
  Do not repeat an uncertain effect without provider-enforced idempotency
  or proof the attempt ended without effect. On partial rollout, keep
  entry points contained under the agreed plan. Restore or roll forward
  every affected member within approval and verify before resuming.
  Restoring a definition cannot undo external effects.
- Keep protected recovery evidence per the owner's retention policy. Remove
  disposable private files after use. Never delete executions, temporary
  workflows or other resources outside the agreed scope.

## Special cases

| Change | Additional gate |
| --- | --- |
| Worker or sidecar | Follow the [host runbook](hosting.md), verify running image or revision separately and respect dependency order. |
| Credentials | Verify owner, cost allocation, least privilege and all consumers before a create, rename, test, rewire or deletion. Recheck affected bindings afterwards. |
| Data Tables | Separate table creation, schema edits and row writes. Verify each permission and finish schema migration before dependent changes. |
| Tags | Read immediately before replacing a list. Preserve required and unrelated tags, check policy and verify the result without a definition save. |
| Retirement | Inventory affected triggers, callers, writers and fields. Compare outcomes over a bounded window and agree success and rollback criteria before disabling anything. |
| Pre-commit quality trial | Only where the owning procedure explicitly permits it. Require exact owner approval, record worktree revision and digest, close unrelated and irreversible effects, and retain all other gates. On failure or rejection restore and verify the baseline under the agreed plan. Require acceptance before integration. |

Keep credential names consistent with the owner’s convention, for example
`System - Scope - Auth Method`. Verify variables by name only. Separate
the authority to provision a value from the authority to bind it.

Where present, follow `Docs/workflow-tag-standard.md`. For a policy requiring
one lifecycle tag, keep exactly one for each non-archived workflow and
preserve review and migration provenance tags. Run the repository's
`npm run verify:workflow-tags` before changing live tags or promoting
an inventory baseline. Treat it as a live read. Stop on failure. After
an approved change, read back and update the reviewed source baseline.
Never use activation alone to infer production intent.

## Paid or bulk work

Bound each paid family before the node runs. A numeric cap of zero must
skip it entirely. Stop if the cap, price or worst case is unknown. Include
items, fan-out, batches, retries, agent iterations, input and output tokens
and repeat schedules. Charge attempts against the limit even when the
response is lost. Keep optional enrichment opt-in.

For example, 300 records with two lookups each and one permitted retry per
lookup can consume 1,200 calls before caps. A per-run cap of 20 still allows
200 calls over ten runs. Check both the per-run limit and total allowance.

Confirm inputs, skip rules, destination fields, estimated maximum charge
and recovery. Get approval for a small canary first. Compare actual paid
node executions, provider usage, duplicate handling and downstream results
before seeking approval for the next batch. Hold on unexplained usage.
