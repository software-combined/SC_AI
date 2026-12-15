# Workflow patterns

Start with the [business outcome and write rules](build.md). If a provider
rule already achieves the outcome, use it unless the workflow adds a
specific control or crosses systems.

## Event delivery and responses

- **Attio.** Filter by object and attribute at subscription time. Enable
  Raw Body where required. Verify [Attio-Signature](https://docs.attio.com/rest-api/guides/webhooks)
  against the exact received bytes using HMAC-SHA256 with the webhook
  secret in a dedicated credential. Use a supported verifier with a
  timing-safe comparison. Reject malformed or invalid signatures before
  work. Reserialising parsed JSON can change the bytes.
- For a stage notification, check the object, transition and intended stage.
  Read current state and distinguish delivery retries from a legitimate
  re-entry. Claim the business event atomically before sending. A source
  filter alone cannot prevent duplicate posts. Keep operator settings in
  the family's maintained configuration. Check its staff guide, document
  any unchanged settings and verify authorised changes by reading them back.
- **Microsoft Graph.** Handle endpoint validation separately. Verify
  subscription, tenant and `clientState`. Renew before expiry. Check the
  resource's [supported lifecycle events](https://learn.microsoft.com/en-us/graph/change-notifications-lifecycle-events).
  For `reauthorizationRequired`, plan reauthorisation. For
  `subscriptionRemoved`, plan recreation. For a gap or `missed`, reconcile
  from a trusted checkpoint using a supported delta query or bounded
  resync. Get approval for subscription changes and corrective writes.
- **Webhook API.** Verify the production path and response mode. If using
  [Respond to Webhook](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.respondtowebhook/),
  ensure each request reaches one response, including invalid input,
  duplicates and empty branches. Aggregate items first when the caller
  expects one list. Return a sanitised error per the caller contract.
  For slow work, acknowledge only after durable handoff and monitor
  completion separately.

## HTTP, database and scheduled work

Use scoped credentials and fixed destinations. Check HTTP status, content
type and the response body's business result. Returning a non-success
response as a regular item requires an explicit failure branch. Honour
rate limits and retry delays only for repeat-safe operations. Bound pages
and time. Fail on a repeated cursor or partial result.

For a database scan, bind query values. Order by a stable, unique tuple
such as modification time and immutable ID. Resume after **both** parts
of the last confirmed key. Test equal timestamps across a page boundary,
late changes and interruptions. Use a stable snapshot or reconcile overlaps
when records can move during the scan. A batch size alone cannot ensure
completeness.

For schedules, specify a named time zone and a half-open interval
`[start, end)`. Test delayed, missing and repeated local times. Record a
poll's interval, scope, reason and retirement condition. Do not add a
second permanent poll for events already covered.

## Files and attachments

Inspect the binary property name, size, MIME type and file name. For
`binary.data`, configure the file input field as `data`. Preserve the
binary object when shaping JSON. A storage reference may replace the
in-memory bytes. Use supported file nodes for conversion and delivery.

If an HTTP response drops the file, keep the original item on a separate
branch. Put a trusted, unique correlation key on both branches. Recover
it through intact item links if needed. Use [Merge by matching fields](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.merge/).
Reject unmatched, duplicate and ambiguous records before sending. Check
that each resulting remote ID still has the right binary field. Test
two distinct files in reversed order and one missing response.

Prefer direct authenticated upload. A URL-only recipient needs an
approved private location, access limited to that recipient and a short
expiry. Treat signed links as secrets. Pass opaque scoped file IDs to
agents. Keep file bytes and access links out of prompts, logs and fixtures.

## Parent and child workflows

Check the caller's permission, project constraints and the exact child
ID. Use an Execute Sub-workflow Trigger with named, typed inputs. End
with an explicit result containing the correlation key and outcome.
Test missing input, zero output, partial success and a failed child.

For 20 items, decide between one call accepting 20 records and 20
isolated calls. Verify supported [execution modes](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.executeworkflow/)
on this server. When a per-item mode is unavailable, use a controlled
loop only if isolation is needed. Bound the resulting cost and concurrency.

Wait for completion when consuming the last node's output. Check the
expected number of results per key. Without waiting, record a durable
job ID and a completion path. Dispatch does not establish success.
After a timeout check the child and destination before any retry.
Keep one owner for retry decisions and [unknown effects](release.md#execute-only-the-agreed-action).
