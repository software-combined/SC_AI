# Working templates

Use the owning package's format where available. Include only safe references
in shared material. Explain any inapplicable required field.

## Workflow contract

| Decision | Record |
| --- | --- |
| Outcome | Accountable owner, trigger, business result and first observable proof |
| Scope | Target environment, sources, destinations, writers, fields changed and explicit exclusions |
| Inputs and outputs | Required fields, types, provenance, authentication, examples and empty results |
| Recovery | Event identity, concurrent delivery, uncertain effects, reconciliation and rollback |
| Operations | Shared error path, caller response, retention, rate limits, cost caps and worst case |
| Acceptance | Test fixture, expected downstream change, evidence and sign-off owner |

The README also records status, credential and variable names, build and
test commands, deployment order, tag changes, retention exceptions,
verification evidence, unresolved issues and the next check.
Include authentication, cost and replay enforcement, any kill switch,
provisioning steps, trial inputs and rollback for each changed unit.

## Complexity review

| Mechanism | Failure or invariant | Evidence | Why a simpler option falls short | Removal or review condition |
| --- | --- | --- | --- | --- |
| Bounded polling | Provider omits deletes | Missing event in contract | Updates alone leave stale rows | Remove when delete events are available |

## Approval request

> Please approve [specific action] on [verified instance, project and
> target] using [reviewed revision, artifact and digest where applicable].
> The immediate live effect is [effect]. This excludes [other actions].
>
> I verified [baseline, dependencies and prerequisites]. The maximum scope
> is [records, calls, tokens and cost]. If [stop condition], I will
> [agreed recovery] and verify [state]. The outcome check is [downstream
> observation]. [Irreversible effects] cannot be undone.

Request separate authority for publication, activation, paid work and
other distinct actions as described in [release and verification](release.md).

## Paid run plan

| Field | Fill before requesting approval |
| --- | --- |
| Selection | Workflow, trigger, filter, records, prior-result check and exclusions |
| Budget | Per-family cap, attempts including retries, token ceiling, total price and zero-cap behaviour |
| Effects | Destination fields, duplicate protection, recovery and stop conditions |
| Trial | Batch size, expected usage, receipts and observed downstream results |
| Expansion | Next batch and schedule, subject to review of the trial and new approval |

## Read-only report

> [Symptom and window]. Evidence supports [cause, confidence and status].
> I could not verify [gap and reason]. The next read is [specific check].
> [Urgent exposure, if any]. No changes made.

## Closeout

Give the stage reached, observed outcome, checks and limits. Distinguish
an unverified result from a confirmed absence. Name any remaining action,
who can authorise it and what evidence will settle it.
