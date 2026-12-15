# Diagnose a workflow

Keep investigation read-only. A test, retry, trigger cycle, table repair or
credential check that contacts a provider can have effects. Use the
[release guide](release.md) for an authorised intervention.

## Stop active harm

If a workflow is sending duplicates, writing bad data or spending
unexpectedly, alert the operator immediately. If the authorised human
explicitly requested containment, verify the exact instance, project,
identity, permission, workflow ID and running version. Use only its
documented kill switch or dedicated deactivation action. Otherwise propose
that pause for approval. Never use a partial workflow update to pause.

Read the control back immediately. Check queued and in-flight work and
the destination. Inactive triggers do not prove all effects stopped.
Report any remaining exposure. Do not clear a lock, replay work or resume
without separate authority. Diagnose after containment.

## Trace one affected event

Establish the delivery window and time zone, last good result, expected
destination, recent changes and affected workflows. For simultaneous
failures across unrelated workflows, check [shared infrastructure](hosting.md).

1. Confirm the target with the [tool guide](tools.md).
   List recent failures **and** runs of all statuses.
   Start with metadata and bounded pages. For n8n-mcp use `n8n_executions`
   with `action: "list"`. Even `get` in error mode may include sample data.
   Use authorised, private inspection of just the relevant fields.
   When full data is essential, get agreement first, use a restricted
   temporary folder, then remove disposable copies.
2. Identify the version used for this event. Compare it with the published
   graph, pending draft and generated source. Where supported,
   `n8n_get_workflow` mode `active` shows the published graph, `full` the
   draft and `minimal` the status. A version pointer alone proves no parity.
3. Find the first divergence between expected and observed input, output,
   item count and side effect. Follow the event to its destination. Map the
   deciding node back to its builder, configuration or runtime function.

| Evidence | Next read |
| --- | --- |
| No visible runs | Check scope, time window, pagination, retention and pruning. Compare provider delivery records with published webhook path, filter, subscription expiry and trigger registration. Check schedule and time zone. |
| Access error | Check the failing service, credential binding, effective permission and recent schema or policy changes. An error code alone cannot prove expiry. |
| Green run, missing result | Trace empty output, null expressions, item links, filtered branches, swallowed errors, asynchronous work and the destination record. |
| Repeated or stalled work | Inspect the event key, control row, lock owner, cursor, concurrent writers, queued work and provider receipt. Preserve any uncertain attempt. |
| Unexpected cost | Compare bills or usage with paid-node counts, retries, fan-out and the configured cap. Propose a pause when needed. |

For stored controls, distinguish a Data Table row from an instance
variable or a host setting. Check the package's kill switch at its owner.
For a 401 or 403 check the failing service, identity, scope and recent
changes before attributing it to credential expiry.

Report **Verified**, **Inferred** or **Unverified** with evidence and
confidence. For a confidence below 0.8, name the next discriminating
read before proposing a repair. If a fix is requested, follow
[the source path](build.md).
