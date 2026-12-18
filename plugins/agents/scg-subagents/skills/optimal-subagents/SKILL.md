---
name: optimal-subagents
description: Choose the right model and coordinate subagents for research, coding, documents, analysis, independent diagnosis before high-impact fixes and plan review before action. Covers delegation, model evidence, workload-specific comparisons and refreshing recommendations as models change.
---

# Optimal subagents

Read this entrypoint at each session start when required by host instructions.
Use it to decide whether delegation helps; reading it does not require spawning.
Keep the current user's scope, exact model requests and required review gates.
The parent chooses each child's model and effort; these task-specific choices
are not installation-wide subagent defaults. Pass them explicitly for fresh
and partial-history children. Choose full native history inheritance deliberately.
This guide does not replace the installed pre-commit-review procedure. Its
[review routing source](references/reviews.md) is bundled unchanged in that
plugin; the installed review plugin's release copy governs a running review.

## Choose for quality and reliability

1. Keep routine work local unless a rule requires independent review.
   Delegate a bounded task when it improves accuracy, provides a separate
   check, isolates tools or saves time. Avoid forwarding the whole job.
2. Filter by the decision, consequences of error, authority, data handling,
   tools, input types, context, supported effort and approved budget. Apply
   explicit requirements and specialist rules first. Verify the actual route.
3. Rank eligible pairs by **quality and reliability on this task**. Prefer
   repeated, verified results on comparable work over public benchmarks.
   Check serious misses, false alarms, unsupported claims, failed tool calls
   and variation across attempts. A single success cannot establish reliability.
4. Use cost and latency only to break a tie between comparably reliable,
   accurate candidates. Apply the same rule to every fallback. If no eligible
   choice meets the task's needs, report the gap. Never buy access or lower
   the standard to complete a pass.
5. Start with one child; add parallel children only for independent work that
   saves useful time. Avoid duplicate recon, ceremonial reviewers, and asking
   every child to reread the entire conversation. Required review lanes still run.
6. For department work, brief the child with its department skill: [sales](../sales-subagent/SKILL.md),
   [CSM](../csm-subagent/SKILL.md), [support](../support-subagent/SKILL.md),
   [finance](../finance-subagent/SKILL.md), [operations](../operations-subagent/SKILL.md).
   The brief sets role, inputs, authority and acceptance; this skill still owns model choice.

## Select by workload

Use the [workload table](references/fallbacks.md#workload-order) for the
first choice and replacements. Read the [catalogue](references/catalogue.md)
for exact identifiers, measured efforts and limitations. The 18 December
2026 snapshot uses Artificial Analysis Intelligence Index v5.0.2 and separate
task benchmarks. Candidate orders are provisional, not local success rates.

- **Before a high-impact fix**, require an [independent diagnosis review](references/diagnosis.md).
  Give one fresh, read-only subagent the symptoms, evidence and suspected
  cause. Resolve material objections before implementation. Without a valid
  review, continue investigation and pause the fix. Incident procedures and
  authorised emergency containment take precedence.
- For [plan review](references/planning.md), check the proposed sequence and
  dependencies. For [project rosters](references/roster.md), qualify each
  owner's decisions and each worker's output separately.
- For security work, apply [security qualification](references/cybersecurity.md)
  before any assignment. For other specialist work, keep domain checks and
  human approval gates. A general ranking cannot qualify a specialist.
- For pre-commit review use only the installed review procedure and its
  configured routing. A diagnosis review cannot satisfy a commit lane or vice versa.

Verify the exact effort and route before dispatch. Preserve required privacy
and access terms. Do not borrow scores across snapshots, provider variants,
efforts or different agent setups. On failure, [classify it first](references/fallbacks.md).
A denied action cannot be retried through another model to avoid a restriction.

## Run a bounded delegation

MANDATORY: before the first spawn in this session, read your runtime's part of
[tool operation and communication](references/tool-guide.md) in full, and
re-read it when acting as a child. No delegation without it: the entrypoint
alone does not authorize a spawn. Claude Code reads the Claude Code section,
because the Codex collaboration tools and fork options do not exist there.
Codex reads the Codex sections, which include exact examples for the current
collaboration tools, fork restrictions, replies, waiting and failure handling.
Codex's `ALL_TOOLS` lists exec-callable tools, not every native tool. An empty
search there does not prove that delegation is unavailable. Read the current
native definitions and the guide's discovery section before reporting a blocker.
On the mixed-provider Codex route, if `collaboration_plaintext` handoff tools
are offered, use them for every subagent assignment, message and follow-up,
whatever the recipient. Otherwise use the `collaboration` tools. Pass model and
reasoning_effort explicitly; external children need `fork_turns="none"`.

When the active client cannot spawn the selected router model as a native
child, as in a Claude desktop Code session in the subscription profile, run
it with [router workers](../router-workers/SKILL.md). Model choice, briefs
and verification stay as described here.

Give each child: one deliverable, relevant context/paths, write authority,
acceptance checks, cost/retry limits where useful, and a stop condition. One
writer owns each worktree/delivery stream; parallel agents must not edit the same
files or shared browser. Default children to no recursive delegation.

Start every initial or follow-up assignment message with the requested model,
effort, role/pass and task or plan context. For example: "GLM 5.3 Flash Max —
Parser investigation for the empty-input fix." Use the actual
selected model and a real task identifier; do not invent a plan number. Repeat
the label in a file-based brief. This labels the request, not verified serving
identity; keep recording the returned identity separately.

Keep parent work moving. Verify material claims and artifacts yourself before
integration. For an unexpected failure, distinguish transport, authorization,
identity, provider and task-quality errors. One diagnostic retry is usually
sufficient for a deterministic pre-inference failure; do not buy repeated calls
that cannot reach the task. Preserve exact required model gates.

Close or release finished agents if the runtime exposes that operation. Report
what was verified, remaining gaps, and material model/cost substitutions; do not
claim a spend total without actual usage evidence.

## Refresh the guide

Read [refresh methodology](references/refresh.md) to add models, update prices,
recompute workload-specific Pareto frontiers and validate new recommendations.
The bundled [evidence snapshot](references/model-evidence.json) is dated public
research. [pareto.py](scripts/pareto.py) computes reproducible candidate sets;
it does not make network calls or infer missing model scores.

This skill ships with the SCG router, which delivers and refreshes it; see
[automatic updates](references/updates.md). There is no per-plugin updater or
schedule to configure. Respect explicit read-only scope.
