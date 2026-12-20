# Operating rules

Use the section that applies to the current action. The
[Factory method](../SKILL.md) sets the project manager's limits throughout.

## Shared requests

When a persistent specialist joins the manager, use one shared board with
the roster. A manager with only temporary workers needs no board. Use an
existing shared record outside branch copies. Keep it off the progress page.
If direct access is unavailable, the manager routes requests until restored.

Keep only open requests. Use up to ten short entries with sender, recipient,
date, need, evidence link and answer. Keep sensitive data out. A request grants
no authority. Follow the current assignment if records differ.

- The requester adds an entry and signals the recipient when possible.
- The recipient acts within its own scope and adds the answer. The requester
  records the result at its source and removes the entry.
- Read the board on start, resume and completion. Recheck before writing and
  verify the saved change. Use conflict-safe updates or serialise edits.
- If full, record the request at its source and alert the manager. At
  checkpoints the manager follows up stalled entries, moves longer work to
  the backlog and removes abandoned entries.

If a human contacts a specialist, it handles only its own authorised part,
records the instruction and alerts the manager through the board. If the
board is full or unavailable, alert the manager directly. The manager
reconciles cross-team scope and priorities before others act. Route unresolved
questions with context, options and the affected action. Hold only that
action. Silence grants no permission.

## Dispatch and wait

Give each worker one result, inputs, write scope, checks, constraints,
question route and stop condition. Respect model and effort choices. Choose
a capable worker using evidence of quality and reliability, then cost.
Before using shared equipment, accounts or ports, the specialist checks
availability and existing claims. Check before dispatching dependent work.
The manager groups access requests for the human.

Use accepted handles to track active work. Coordinate independent assignments
while they run. When nothing else is ready, wait for a result, blocker or
host notification. Use a long safety timeout only to detect lost work.
On timeout check once, then wait if progressing or investigate a confirmed
stall. Never infer failure from silence. Promise later updates only when the
host can deliver them.

## Specialist delivery and recovery

Infer scope from the request and current authority. `observe-only` ends with
evidence. `propose` adds a recommendation and verification plan. Neither
permits implementation. `implement-in-test` stops at the release gate.
`release via approved path` covers only authorised actions. Preserve
explicit limits across sessions. Never invent allowances or stop on an
internal estimate.

Reproduce the problem or establish a baseline. Make the smallest complete
change. Verify the actual user result, regressions and required reviews.
Never disable required behaviour to pass a check. After authorised release
read back the downstream result. Report evidence, gaps and the next safe
action. Keep privacy and retention rules in force.

Before starting a live write loop, exercise recovery in test. Before destructive
or irreversible actions confirm approval and prove restoration or containment.
Preserve recoverable data. After a timeout or partial failure, retry only
with provider-enforced idempotency or reconciliation proving no effect.
Otherwise hold the action. For a known failure, retry only with new evidence
or a changed approach. An always-on service needs separate authority and
runtime controls.

Before changing a deployed agent's model or increasing its autonomy, use
matched cases covering escalation, recovery and required behaviour. Record
requested model and effort, and mark unavailable serving identity unverified.

## Handoff and cleanup

One writer owns each record. Recheck its revision before every change.
Follow superseded pointers and leave one when moving a record. Resolve
conflicts before writing or dispatching. Honour current human reassignment
by reconciling the records and settling existing claims first.

Before transfer record the revision, owner, authority, next action, pending
decisions, worker handles and exclusive resources. Finish, stop or explicitly
transfer active work and verify control. Preserve pending reviews, release
and acceptance decisions. The receiver reads the current source. The former
owner stops. Keep late results as evidence only.

At milestones and handoffs, assign cleanup to the responsible specialists.
They release verified task-owned processes, workers and resource claims,
keeping needed evidence and recovery data. Reuse each writer's worktree.
Before removal verify integration including squashes, unique commits, local
changes, untracked and needed ignored files, pending results and active
writers. Move outputs to durable storage. Follow repository rules and
confirm removal. Never force cleanup. Preserve persistent chats, shared
records, installed files, active caches and anything of uncertain ownership.
Record retained resources, owner, reason and next action.

## Evaluate delivery

Use existing outcome records. Compare like work over the same period.

- Measure elapsed time from request to first verified result in the agreed
  environment. Show completed and open counts. Exclude missing times from
  durations and state how many are missing.
- Count returns for correction and distinct decisions or actions required
  from a human. Keep required approvals separate from avoidable interruptions.
- Treat gaps as unknown. Keep test results, release and acceptance distinct.
  Address the largest demonstrated cause of delay or rework.

For optional Codex diagnostics a specialist can run
[factory_eval.py](../scripts/factory_eval.py) with `--days 7 --project <Project>`.
Chat titles may include work before assignment. A path mention cannot prove
a read, and wait-call share cannot measure elapsed time. Confirm any signal
against dated assignments and evidence before acting. Keep private records
local. Do not schedule runs without authority.
