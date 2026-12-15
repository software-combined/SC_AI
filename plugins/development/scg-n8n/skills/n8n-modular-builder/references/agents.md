# AI Agent nodes and model calls

For a new runtime agent or a material change to its model, tools, writes,
authority or place in a chain, apply the organisation's agent build
checklist, tool contract and n8n adapter before building. Use the applicable
standard from the host's project instructions. Record the risk
tier, capabilities, limits, enforcement points and tests. Routine wording
changes with no effect on authority or behaviour can use focused
regression checks. Preserve existing safeguards.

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
  or budget. Hold broad autonomy for the required sandbox and stop controls.
- For writes, check permissions and current state at the effect, prevent
  harmful replay, verify the result and retain a minimal audit record and
  recovery plan. Require human approval bound to the exact consequential
  action and payload. Recheck target and validity immediately before
  execution. Separate approvals must expire and be single use.

Test with fixtures for ordinary requests, conflicting instructions in
retrieved text, malformed output, unauthorised arguments, repeated calls,
timeouts and zero budget. Verify the generated graph through
[the build guide](build.md). Distinguish offline checks from an approved
model trial and observed production results.
