# Phase 2 · Infrastructure and service settings

Use owner-supplied configuration evidence or [approved read access](access.md)
to settings. This phase also works by itself. A deployment template shows
intent. Link a source revision to a deployment only through a release or
artifact record that proves the mapping.

## Choose safe reads

1. Prefer supplied, sanitised snapshots when sufficient. Record their
   source, version, capture time and stated coverage. Attribute assertions
   without primary records to the owner.
2. For live reads require an explicitly authorised target, environment,
   identity, regions, operations, data selection and limits. Verify that
   the active identity and scope match using the approved read-only
   connection. A saved login alone grants no audit scope. If necessary ask
   one question such as “May I read storage policy metadata for the named
   test environment with the existing read-only connection?”
3. Restrict each route to approved reads, such as a connector operation,
   a settings page or a metadata command. If no safe read is available,
   use a bounded export or record a gap. Never expand permissions or
   perform a write.
4. Record target and role aliases, time, region, operation, filters, page
   count, final-page evidence, errors and population size when known.
   Deduplicate across pages. Preserve a partial result when a page fails.
   Report the observed count and the missing population separately.
   Do not claim a percentage with an unknown denominator.

## Select relevant controls

| Area | Evidence that makes the answer useful |
| --- | --- |
| Identity | Privileged assignments, delegated trust, authentication coverage, service identities, exemptions and actual enforcement. |
| Network and compute | Intended access compared with effective routes, firewall rules, workload identities, patch coverage and management access. |
| Storage and keys | Public access settings, resource policy, encryption metadata, key access rules, sharing, versioning, replication and retention. |
| Delivery | Deployment records, artifact identities, required approvals and exceptions for each release path. |
| Detection | Coverage across regions and services, retention, last successful delivery and available response records. |
| Recovery | Protected population, failures, isolation and dated restore evidence. Never run a restore. |
| Business systems | Where relevant, compare email forwarding, application consent, sharing, device policy assignment and current reporting status. |

For Amazon S3, bucket inventory, public access blocks, policy status,
encryption, logging, versioning and replication describe storage controls.
They do **not** establish whether files contain secrets. Never list or read
objects, decrypt data or start a scan. If relevant, assess an existing
redacted discovery summary for its date, sampling and exclusions. Otherwise
say “Secrets inside stored files were not checked.” Apply the same boundary
to database records, messages, log bodies and secret stores.

Compare policy definition, assignment, observed effect and exceptions.
A configured backup schedule alone cannot prove successful recovery. If a
platform setting has uncertain meaning, check the relevant official version
without sending private identifiers, or keep the conclusion open.
