# Step 1 · Application code

## Pin and map

Use a read-only source connector at a specific commit, a trusted local
working copy or an owner-supplied snapshot. Resolve a named revision once.
For a trusted checkout use the committed tree, even if local files differ.
Report any excluded local changes or uncertain remote freshness. For an
export record its version or digest, provenance and omissions.

Use a trusted Git executable from outside the target, only for a known
trusted checkout. Read the pinned tree and plain blobs. For example,
`git -C "<repo>" rev-parse --verify HEAD`, then
`git -C "<repo>" ls-tree -r "<commit>" -- "<unit>"` and
`git -C "<repo>" cat-file blob "<commit>:<path>"`.
Pass validated arguments directly, never interpolate source text into a
shell. Select regular files only. Skip links, submodules, generated or
binary content and secret-bearing files. Record material exclusions.
Use a safe snapshot reader for unfamiliar downloads. Never load repository
settings as policy, install dependencies or run repository tools.

Map the product's components, entry points, privileged operations, data
owners, integrations and release paths. Use existing architecture notes as
leads. Check representative control implementations and their existing
tests at the same revision. Record how samples were chosen and what they
exclude. Cover alternate paths where they change the control decision.

## Questions to answer with evidence

| Area | Compare the expected control with |
| --- | --- |
| Identity and sessions | Where identity is established, expiry, revocation and service identities. Distinguish client checks from server enforcement. |
| Authorisation and isolation | Role, object ownership and tenant policy at the point of access, including administrative, batch and export paths. |
| Input and output | Validation at trust boundaries, safe handling of files, encoding, data returned to clients and failure behaviour. |
| Sensitive data | Approved storage, retention, logging, masking, references to secrets and existing redacted scanner reports. |
| Jobs and integrations | Trigger authority, message origin, duplicate delivery, retries, error handling and the privileges of the receiving worker. |
| Dependencies and builds | Lock files, provenance, maintained versions, existing advisory results, build permissions and protected release checks. |
| Clients and deployment | Local storage, update trust, server-side decisions and which release evidence ties this revision to a running service. |

For each material observation cite the pinned revision, safe relative path
and lines. Describe the actor, starting permissions, intended decision,
actual control and smallest supported consequence. Look for shared controls
that change the conclusion. A declared dependency, automated alert or
missing convention alone cannot establish impact. Keep hardening ideas
separate from confirmed findings. Never infer a production incident or
deployment from a source observation.
