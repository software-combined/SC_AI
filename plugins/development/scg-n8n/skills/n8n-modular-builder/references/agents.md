# AI Agent nodes and model calls

For a new runtime agent or a material change to its model, tools, writes,
authority or place in a chain, apply the organisation's agent build
checklist, tool contract and n8n adapter before building. Use the applicable
standard from the host's project instructions. Record the risk
tier, capabilities, limits, enforcement points and tests. Routine wording
changes with no effect on authority or behaviour can use focused
regression checks. Preserve existing safeguards.
Record the tier, controls and named tests in the package README or agent
manifest. Give each inapplicable control a reason and a review trigger.
Keep secrets out of model context. Set timeouts per call and per run.
Document why a direct provider call is necessary before using one.

- Give each agent one job. Keep prompts and model choices in source.
  Verify node versions, supported model ID and access for the workflow
  identity. Prefer the native AI Agent node. New Basic LLM Chain use
  requires an owner-approved documented exception.
- Give each agent its own model and, where needed, parser. Check typed
  connections. [Sub-node expressions](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.outputparserstructured/)
  can resolve against the first input item. Pass per-item context through
  the root and test two different entities together. Scope any memory by
  trusted tenant and conversation identity.
- Keep external content separate from instructions. Limit context, retain
  provenance and treat retrieved documents, messages and tool results as
  data. Parse structured results and validate meaning deterministically
  before acting. Reject missing, ambiguous or unauthorised targets.
- Expose narrow typed operations only. No general shell, database, HTTP,
  browser, mailbox or filesystem tools. A lookup needs an allowlist, read
  scope and query, time and output bounds. A Custom Code Tool has its own
  input and return contract. Keep it free of side effects.
- Derive identity, permissions and limits outside the model. Enforce call,
  iteration, time and [cost limits](release.md#paid-or-bulk-work) across
  retries and child calls. A child cannot expand its parent's authority
  or budget. Require explicit approval, isolation, a kill switch, a
  circuit breaker and adversarial tests for broad autonomy.
- For writes, check permissions and current state at the effect, prevent
  harmful replay, verify the result and retain a minimal audit record and
  recovery plan. Require human approval bound to the exact consequential
  action and payload. Recheck target and validity immediately before
  execution. Separate approvals must expire and be single use.

## Custom Code Tool

Describe one pure function, with an explicit input schema and limits.
For a JavaScript [Custom Code Tool](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolcode/),
verify whether `query` is a string or a structured object on the installed
version. Return a string. A [workflow Code node](mechanics.md) instead
processes items. This example expects a typed object with one integer.

```javascript
if (!query || typeof query !== 'object' || Array.isArray(query) ||
    Object.keys(query).length !== 1 || !Object.hasOwn(query, 'minutes') ||
    !Number.isSafeInteger(query.minutes) || query.minutes < 0 || query.minutes > 1440) {
  throw new Error('Expected minutes from 0 through 1440')
}
return JSON.stringify({ seconds: query.minutes * 60 })
```

Keep identity and permissions in trusted workflow context. For a child
workflow tool, expose only the allowed inputs and validate the returned
record. Apply the [child contract](patterns.md#parent-and-child-workflows).
Node retries can reuse earlier context. Recheck stale decisions before
effects and account for every attempt.

## Chat and document retrieval

Keep bounded conversation history separate from the [document index](https://docs.n8n.io/advanced-ai/rag-in-n8n/).
Key memory by trusted tenant, user and session. Use storage shared by
eligible workers when continuity matters. Agree retention and deletion.
Never rely on remembered instructions for access or approval.

Chunk documents with source, version and access metadata. Use compatible
embeddings for ingestion and queries. Enforce current permissions before
retrieval and again before returning content. Scope the search outside the
model. Limit results, cite sources and abstain on missing or contradictory
evidence. Check revoked permissions, deleted documents, two tenants with
the same session ID and a request for the other tenant's records.

## Verify the result

Test with fixtures for ordinary requests, conflicting instructions in
retrieved text, malformed output, unauthorised arguments, repeated calls,
timeouts and zero budget. Verify the generated graph through
[the build guide](build.md). Distinguish offline checks from an approved
model trial and observed production results.
