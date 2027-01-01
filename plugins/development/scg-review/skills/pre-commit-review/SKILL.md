---
name: pre-commit-review
description: Validate receipt reuse for a prepared merge or run the required staged-diff review (simplification, secret scan and five review lanes) before committing. Use when about to commit, running /pre-commit-review or deciding whether staged changes can proceed.
---

# Pre-Commit Review

These skills ship with Softcom AI, which delivers and refreshes them; see
[automatic updates](../../references/updates.md). There is no per-plugin updater
to configure. Respect explicit read-only scope.

This skill is the gate before every commit. For a prepared merge, check
[receipt reuse](#prepared-merge) after setup. For all other changes, prepare
the staged change, run simplification, scan for secrets, run the required
checks once and have five independent reviewers inspect the exact staged tree.
Resolve their findings and record one approval for that tree before committing.
After a block, resume at Step 9 using the existing review evidence.

Only `CRITICAL` or `HIGH` findings with a realistic failure path block. Look
for wrong figures, data exposure, broken behaviour or a breach of a required
control. `MEDIUM` and `LOW` findings never block. Once no blocker remains,
finish the review. Setup, secret scanning, required checks, independent passes
and verification of security candidates remain mandatory.

## The ten steps

Do them in this order. Each section below says exactly what to run.

| Step | Do | Stop with `❌ Block` when |
|---|---|---|
| 1 | Setup and skill checks | the check fails or a required skill cannot be read |
| 2 | Stage only the intended change and check its size | unrelated work is staged, or it is oversized without a reason |
| 3 | Pass 1: simplification, then stage its edits | no permitted model can complete Pass 1 |
| 4 | Capture the reviewed tree | |
| 5 | Secret scan | the scan exits non-zero |
| 6 | Run the required checks once | a required check fails |
| 7 | Brief and run the five review lanes | a required lane cannot complete after permitted recovery |
| 8 | Adjudicate the findings and fix blockers | an accepted blocker needs owner input |
| 9 | Resume outstanding work and re-review affected lanes | required evidence is still missing |
| 10 | Record the approval and commit | |

## Ponytail dependency

Before Pass 1, resolve `scg-ponytail:ponytail` from the active client's skill
catalogue or installed-plugin inventory (`/scg-ponytail:ponytail` in Claude
Code), and read its `SKILL.md` in full. Supply that same resolved absolute
path to the simplifier and every review lane; each pass reads it before
inspection and confirms its path. Resolve the current installation, never a
hard-coded cache version or the former standalone or SCG Review copy.

If the plugin is missing, disabled or unreadable, report `❌ Block` before
dispatching any pass. Install and enable `scg-ponytail@scg-agent-plugins` in
the active client, then retry the setup check. Never omit this dependency or
fall back to older Ponytail guidance.

## CI/CD dependency

Resolve `scg-optimise-ci:optimise-ci` from the same active client during
setup. Confirm the installed skill is enabled and readable. Give the CI/CD
reviewer its absolute `SKILL.md` path, including on replacement runs. If
missing, report `❌ Block` and the plugin to enable,
`scg-optimise-ci@scg-agent-plugins`. Never substitute a cached version or a
copy from the repository under review.

## Models and runtimes

Read the bundled [reviewer routing policy](../../references/reviews.md) before every review. It defines model-agnostic selection, bounded availability fallbacks and escalation. It is an unchanged copy of the canonical optimal-subagents policy. Exact user or project model/effort requirements take precedence over it.

- **Codex:** use the machine owner's configured reviewer choices under the bundled policy. Use the bundled [code-simplifier](../code-simplifier/SKILL.md) for Pass 1 and the active subagent tools for the five lanes. Security also reads the bundled [security-review](../security-review/SKILL.md) skill.
- **Claude Code:** use the installed adapter agents `code-simplifier`, `review-correctness`, `review-quality` and `review-adversarial`, plus the bundled `scg-review:review-security` and `scg-review:review-cicd` agents. The parent selects the owner's configured model and effort for every pass using the active tool schema. Without a per-invocation effort field, use a verified matching inherited session effort; otherwise report the selection blocker. Never label a client selection limit as unsupported model effort. The bundled agents leave both choices to the parent. Skip a model when the active client has no eligible route to it; a configured identifier does not establish access.
- **Other runtimes:** use only a verified installed adapter that implements this procedure.

When the selected model is unavailable, use an eligible fallback and record the substitution. Fallbacks are enabled unless the current user forbids substitution or an applicable instruction requires an exact model, provider or effort. Follow the policy's two-fallback dispatch limit and shared-failure rules. A required pass is `❌ Block` when no permitted model can complete it. Never switch runtimes, accounts or data constraints, or weaken a gate, to get around a requirement. Confirm access through actual review calls: an accepted dispatch is not a completed review. See [provider access and identity rules](../../references/reviewer-models.md).

Record each pass's requested and returned model and effort in your notes.
Missing served identity is `unverified`. A known mismatch invalidates that
pass. A replacement independently inspects the same assigned scope and
reports its own evidence and gaps.
For Codex, keep the exact child/parent IDs and assignment window, then read
[child evidence](../../references/reviewer-models.md#exact-codex-child-evidence)
after completion. Use upstream-reported fields separately from requested
effort; incomplete evidence keeps the existing unverified fallback.

Use the **elevated-risk profile** when the staged change, or a directly relevant context file, touches auth, security, money, destructive data, migrations, concurrency or deployment. You decide the profile in step 2 and state it in every brief. It deepens inspection and the evidence required for the whole review; it does not by itself require a more expensive model.

### Codex: select the model and handoff

Use the active tool schema. With `multi_agent_v1`, pass `fork_context=false`,
the selected model, supported effort and the brief in `message`; there is no
`task_name` or `fork_turns`. Keep the returned `agent_id`.

With V2, call `spawn_agent` with a task name, the selected model, supported
`reasoning_effort`, `fork_turns="none"` and the complete brief in `message`.
Omit effort only when the selected model does not support it and no exact
effort requirement applies. Record
`unavailable`. Pass 1 receives the code-simplifier assignment; the lanes receive
Step 7's brief. A model label in the message does not select the model. Resolve
the configured reviewer before dispatch rather than relying on implicit defaults.

If `collaboration_plaintext` handoff tools are offered, use them for every
subagent assignment, message and follow-up, whatever the recipient. Otherwise
use the `collaboration` tools. Pass the selected model and supported effort
explicitly; external children need `fork_turns="none"`.

Read the current native definitions and call the offered tool directly, outside
`functions.exec`. `ALL_TOOLS` lists only exec-callable tools; an empty search
does not establish that native handoffs are missing. Recheck after a context reset.
Before dispatch, match the structured model and effort to the complete brief.
Never send a placeholder task to test tool selection.

Router records a `collaboration_plaintext` call under `collaboration` with
readable delivery preserved. This name conversion is expected, not a failed
selection or a reason to cancel the child. Judge dispatch by the returned child
ID or task name, or an actual rejection. Keep accepted children running and wait
only while they have unfinished work. A wait call is not a spawn attempt, and
a timeout does not establish tool unavailability. Completion still needs Step 7's
full review report; preserve valid completed lanes for an unchanged frozen scope.

A handoff refusal is a delivery failure, not model or provider unavailability.
Report the exact delivery blocker as `❌ Block` and preserve the work.

## Step 1: Setup check

Find the repo root and branch, and read the root and nested `AGENTS.md` files that govern the staged files. Then run this with the installed plugin root, which is two folders above this skill's folder:

```bash
python3 <plugin-root>/scripts/setup.py check --repo <absolute-repo-path>
~/.config/scg-agent-git-hooks/bin/scg-review-state models --client codex
```

Use `--client claude-code` in Claude Code; other adapters use their own profile.
Read the returned ordered preferences for simplification and each lane. Missing
or invalid preferences are `❌ Block` before model dispatch; the shared skill
supplies no model defaults. The [setup guide](../../references/setup.md#reviewer-preferences)
describes the owner's local configuration. Do not rewrite it during review.

On native Windows, use Git Bash for this guide's Bash commands. In PowerShell,
run setup with an absolute interpreter, for example the router's runtime:

```powershell
& "$env:USERPROFILE\.codex\mixed-model-router\runtime\python\python.exe" "<plugin-root>\scripts\setup.py" check --repo "<absolute-repo-path>"
```

A failure is `❌ Block`. Use [review-setup](../review-setup/SKILL.md) to diagnose it. Installing never counts as a review or an approval.

## Prepared merge

Apply the repository's review requirements first. When they permit reuse,
prepare a two-parent merge with `git merge --no-commit --no-ff <branch>`.
After setup, run `~/.config/scg-agent-git-hooks/bin/scg-review-state status`.
If it prints `Review state: merge carry-over`, capture the staged tree and
both parents. Run the pinned secret scan and the required project checks for
that tree. Verify that the tree, parents and status still match, then commit
without dispatching reviewers or writing a new receipt. The hook checks the
proof again during the commit. Check carry-over before any other merge path.
If the status does not confirm reuse, follow the full review from Step 2,
unless [prose-only conflict resolution](#prose-only-conflict-resolution)
applies. See [merge receipt requirements](../../references/setup.md#prepared-merge-receipts).

If the status prints `merge carry-over refused: <reason>`, the reason names
the first check that failed. Do not change receipts or the configuration to
get past it. The optional `merge_reuse` rules (receipts of any age for
incoming commits, mechanical merges, clean overlaps and a stable repository
ID) are owner settings; see [optional merge reuse rules](../../references/setup.md#optional-merge-reuse-rules).

### Prose-only conflict resolution

When carry-over is refused and Git reports merge conflicts, a lighter review
applies only if you prove every condition below. Otherwise follow the full
review from Step 2.

1. Confirm two parents, one merge base, no shallow history or grafts, and
   no merge driver, `attr.tree` or non-standard merge attribute under the
   [merge rules](../../references/setup.md#optional-merge-reuse-rules).
   Run `git merge-tree --write-tree --name-only --no-messages HEAD MERGE_HEAD`.
   Expect conflict status 1, a tree id and a nonempty list of conflict paths.
2. Check `git diff --cached --no-renames --raw <tree-id>` against that
   list. Allow only prose edits on those paths. Reject unresolved markers,
   mode changes and any change outside the list from this lightweight path.
3. Every resolution path is prose, such as documentation or a changelog.
   Code, tests, data, configuration, schemas, specs, workflow definitions,
   prompts, skills, agent instructions, approval rules and executable runbooks
   are protected. So is any path that matches `overlap_review_paths` or
   elevated-risk material.
4. Prior review covers every other change. Each commit in `HEAD..MERGE_HEAD`
   has an approved receipt for its exact tree and first parent that the hook
   would otherwise accept. Rule out conflicting `BLOCK` receipts under the
   [receipt requirements](../../references/setup.md#prepared-merge-receipts).
   Read receipts only. Never write or change one to satisfy this check.

Keep Steps 2 to 6, including simplification limited to the resolution.
Reconfirm the proof after edits. Freeze both parents and the staged tree,
scan the whole staged diff and run the required checks. In Step 7 each of
the five independent lanes checks only the resolution against both parents
and Git's merge result. Keep both sides' intended content. Adjudicate under
Step 8 and recheck both parents and the tree before direct approval in Step 10.

## Step 2: Stage only the intended change

Run `git status --short`. Stage only this commit's scope, and move unrelated staged work out first. Apply the host or project size rule. Otherwise keep a commit within 800 meaningful changed lines (additions plus deletions), not counting generated, vendored and mechanical files. An unavoidable oversized but coherent change needs a short written justification before review; unjustified oversize is `❌ Block`. Then decide the risk profile: prose or design only, normal, or elevated (see Models and runtimes) with the reason. Prose that changes agent, approval or runtime behaviour is normal or elevated.

## Step 3: Pass 1, simplification

Run the simplification pass before the lanes, then stage its edits. A no-op is valid and is recorded as one. Use your runtime's entry under Models and runtimes and the installed code-simplifier skill. Pause your own edits while the simplifier has write ownership. It edits staged files only, reads ponytail first, follows project instructions and reports its changes or a no-op. If it edits outside the staged scope, undo only its own out-of-scope edits and keep any pre-existing work. Verify its result, then stage it; the staged scope must still be the intended commit. The hook receipt lists the five review lanes, not the simplifier.

Pass 1 is often the slowest phase. The simplifier may read the staged scope, instructions, callers and tests for a long time before it edits or reports, so a quiet child is not a stalled child: do not cancel, interrupt, respawn, or launch a duplicate simplifier because it is quiet. Check on it through the runtime's bounded wait or status mechanism. Treat Pass 1 as stalled only when the runtime reports a failure, the child asks for attention, or an established runtime/transport timeout occurs. Then inspect the worktree and index before one focused retry with a fresh brief.

## Step 4: Capture the reviewed tree

```bash
git diff --cached --name-only
git diff --cached --stat
git diff --cached
git write-tree
git rev-parse --verify HEAD
```

The `git write-tree` output is the reviewed tree id. Record HEAD as the base
commit; if HEAD does not exist, record an initial repository explicitly. Every
later step refers to this pair. A changed base invalidates introduction evidence.

## Step 5: Secret scan

Run this before any reviewer call:

```bash
~/.config/scg-agent-git-hooks/bin/scg-review-state scan
```

On native Windows, run this Bash command in Git Bash. Git for Windows also runs
the installed hook shims through Bash; the helper uses the interpreter recorded
in `config.json` (the router's runtime by default).

The scan checks the pinned Gitleaks binary (absolute path, version and SHA-256 in `~/.config/scg-agent-git-hooks/config.json`). A failed checksum stops before executing the binary. It refuses repository or environment scanner overrides and scans the staged diff with redacted output. This does not establish that every unchanged file is secret-free. Any non-zero exit (a missing, changed, timed-out or failed scanner, or any leak) means zero reviewer calls and `❌ Block`. Never print or paste a secret: report the credential type and `file:line`, and recommend rotation. Changing the pin or allowing a repository config is an owner change to the hook adapter, never a session workaround. A different target must supply and prove its own adapter before this skill is usable there.

## Step 6: Run the required checks once

Run the required checks yourself, once, on the frozen tree. This comes after Pass 1 because Pass 1 edits the tree; an earlier run would describe a tree that no longer exists.

- **Required:** documented pre-commit checks, targeted tests for changed behaviour, new or changed tests, and the typecheck, lint, build, contract and snapshot checks that normally gate the repo. Take these from the CI configuration in the reviewed tree, not from memory. Expect exit code 0 unless the repo documents stricter output.
- **Optional:** broad, slow, destructive, production-impacting or unrelated commands. Never run destructive or production-impacting commands without explicit approval.
- If no required command exists, record a verification gap.

Record the exact commands, their results and the reviewed tree id. Name each check that CI runs on this change and you did not, with the reason. Every lane receives this record and does not repeat the checks. A failed required check is `❌ Block`: fix the cause, re-freeze the tree, repeat the secret scan and rerun the affected checks.

Right before spawning reviewers, confirm `git write-tree` still prints the reviewed tree id. If it does not, isolate the change, recapture the scope, rescan and rerun the affected checks.

## Step 7: Brief and run the five review lanes

Run correctness, quality, adversarial, security and CI/CD (`cicd`) after Pass 1 is finished and staged. Use independent contexts and the same frozen tree. Launch all five lanes together where capacity permits. Queue the rest as slots open. On retries, launch only the lanes selected in Step 9. Scheduling does not make a lane optional. Each lane owns one failure class in the [lane guide](../../references/lanes.md).

Name the direct context for the assigned scope. Include relevant callers, tests, contracts, configuration and decisions. Include the CI configuration, affected build and release definitions and any existing run measurements for CI/CD. Report unread material under coverage gaps.

Collect recorded decisions and evidence before the brief. Include relevant design decisions, task notes, earlier adjudications for this commit and retained lane evidence. Lanes check these first and do not reopen a settled point without new evidence.

Include applicable policies, contracts and approved scope in the context or
brief. Security checks documented controls only. If a separate mandatory
assessment exceeds the permitted scope, report it as `❌ Block` and refer it
to the owner. Never reassign a refused task under another name.

Send every lane this brief, changing only the lane name and model line. Do not write per-model prompts.

```text
<requested model> <effort>: pre-commit review, <lane> lane, for <task or branch>.
Worktree: <absolute worktree path>
Reviewed tree: <tree id>
Base commit: <HEAD commit id, or initial repository with no HEAD>
Staged files: <list>
Context files: <absolute paths>
Risk profile: <prose or design only, normal, or elevated because ...>
Review scope: <first pass | changes since tree id | merge resolution paths and mechanical tree id | named coverage gap>
Recorded decisions and evidence: <settled points, earlier adjudications and retained evidence, or none>
Verification already run: <commands and results>
First read in full: <resolved absolute path of scg-ponytail's ponytail SKILL.md>, then <absolute path of references/lanes.md>, applying its <lane> section. Security also reads <absolute security-review SKILL.md> with role check for documented controls and uses its safer Git object-read commands for all target material.
CI/CD (cicd) also reads <absolute scg-optimise-ci:optimise-ci SKILL.md> in full. Apply the CI/CD lane in read-only mode and confirm the path. Use Git object reads with --no-pager, --no-ext-diff and --no-textconv. Do not run checks or contact services.
Use the worktree and named context only. Confirm git write-tree and git rev-parse --verify HEAD match the brief (or confirm an initial repo). Stop on mismatch. Use only the applicable comparison:
  First pass: git diff --cached --stat and git diff --cached. Read code with git show :path and deletions from the base. Review prose and design lightly. Skim generated files and pure data, checking consequential values and controls.
  Blocker fix: git diff <reviewed-tree-id> --cached -- <paths>. Read only changed hunks and direct context.
  Merge resolution: git diff --cached <mechanical-tree-id> -- <paths>. Compare with git show HEAD:<path> and git show MERGE_HEAD:<path> where present.
  Coverage follow-up: inspect only the named unread paths or hunks.
Check recorded decisions and evidence before raising questions. Report actual coverage. Turn realistic design uncertainties into build checks.
You are read-only: do not edit, stage, commit, push, delegate or change any system. Correctness, quality and adversarial may each run one narrow, non-destructive check to prove or disprove a finding; report what you ran and what it showed. Security performs source reads only: no target code, tests, imports, filters, network, credentials or live tools. It reads tracked context from the reviewed tree, compares base blobs and checks tree/base stability again before reporting.
Reply in the lane report format from the lane guide, then stop.
```

Use the first-pass scope unless reviewing a prose-only merge resolution, an assigned gap or a delta under Step 9. Do not reconstruct trees, extract the repository to `/tmp`, inspect unlisted files or continue after the report. For an invalid report, never rerun the same model with the same brief. Make one focused correction, then use an eligible fallback within the policy's dispatch limit.

If delivery goes wrong:

- A child that misses the brief or starts unrelated work is stopped, not sent the full review again. As a fallback, write the same brief to a non-secret temporary Markdown file and deliver its absolute path through the same handoff tool; a file path cannot repair a brief that arrived encrypted. If only task labels arrive, put the file name in the label too. This changes the transport only, never the models, pass order or approval rules. Never replace a lane with a top-level task or a self-written review.
- Acknowledgements and dispatch records cannot replace inspection. Require a genuine comparison or a reason none applies. Correct false coverage claims before accepting a report. Handle honest gaps under Step 8.
- Use a distinct brief for each pass and each changed tree. Reject a result that repeats an old tree's review; start a fresh subagent with the new brief.
- If file handoff also fails, report the exact error, apply the policy's bounded fallbacks where eligible, and preserve the work if no permitted pass can run. Do not repeat unbounded review calls.

## Verdicts

Every lane report, every interim update while other lanes are still running, and the final recap use only these labels, emoji included:

- `✅ All Clear`
- `📝 Proceed With Notes`
- `❌ Block`

These three labels are the whole verdict vocabulary. A verdict keeps its label and its emoji wherever it is relayed, from the first mention, not only in the recap. It is never paraphrased into prose (`All Clear`, `blocks`, `passed`), stripped of its emoji, or replaced by another symbol such as `🟡` or `🔴`. Snake_case appears only in the hook's `--decision` values.

## Step 8: Adjudicate the findings and fix blockers

1. Confirm each independent lane read Ponytail, inspected the frozen scope and gave evidence. A missing or invalid pass goes to Step 9. Confirm security used the captured tree/base and source-only contract. Confirm CI/CD read the resolved optimisation skill and traced the impact or explained why none applies. Complete mandatory comparisons before approval.
2. Coverage alone never blocks. For example, if a reviewer read 30 of 100 files, assign just the unread files to another run or accept the gap with a reason. Record what was skimmed and what remains unread. Never treat a missing pass as a gap.
3. Merge duplicates by root cause. Verify security candidates before adjudication. Check recorded decisions, tests and earlier evidence. Reject settled points unless new evidence changes the conclusion.
4. Accept, downgrade or reject each finding under the [lane guide](../../references/lanes.md). Require staged evidence, a realistic failure path and a concrete effect. A real blocker still counts if the remedy needs owner input. Record the reason. A rejected finding triggers no edits or further review.

Send every reported security candidate, after merging duplicates, to one fresh
security verifier independent of the first reviewer. Use the same configured security
selection, affected hunks, direct context and source-only brief, with role
`verify`. Do not supply the parent's preferred verdict. Require an independent
comparison with the cited requirement and a disposition for every candidate. No candidates means no extra
call. Record the verifier's requested and returned model/effort, exact tree/base,
disposition for each root cause and any missing identity fields as unverified.
A material replacement claim requires fresh verification before acceptance;
unresolved material candidates or incomplete verification remain `❌ Block`.

5. Record design uncertainties as build checks for implementation. Do not start a review round for them.
6. Act on what you accepted:

| Accepted item | Action |
|---|---|
| `CRITICAL` or `HIGH` finding, or a `HIGH` or `CRITICAL` missing test | Fix it before committing. If the fix needs owner or product input, stop and ask |
| `MEDIUM` or `LOW` finding | Fix cheap, bounded defects and record the rest with a reason. If a fix would change a contract, control or risk boundary, record it for separate work. Never rerun a lane solely to confirm a minor fix |
| Speculative, style-only, pre-existing or optional hardening | Not reportable: no edits, and no follow-up work unless the owner asks or the evidence shows a separate material risk |

7. After any edit, freeze the new tree, rescan and rerun affected checks (all if uncertain). If a required check fails or cannot run, resolve it before approval.
8. Record in the repo's task notes, when it has them (`tasks/todo.md`, `tasks/lessons.md` or similar): staged scope, simplification outcome, reviewed tree id, requested and returned model and effort per lane, verdicts, fixed findings, final staged delta, accepted notes, coverage gaps and residual risks, and verification results.
9. Write a short recap for the person: the combined verdict, then one bullet per lane with its verdict, requested model/effort and upstream-reported model/effort (or `unverified`). Label provider reports and retained-record coverage as described in [child evidence](../../references/reviewer-models.md#exact-codex-child-evidence); never turn the requested effort into a served claim. For `📝 Proceed With Notes` or `❌ Block`, add a flat list of the accepted notes: lane, one-line point, and why it was accepted or why it blocks.

The combined decision:

- `✅ All Clear`: every lane passed, no unresolved material risk remains, and every required check ran and passed.
- `📝 Proceed With Notes`: only `MEDIUM` or `LOW` findings, accepted coverage gaps or unavoidable verification or runtime risks remain, each with a recorded reason. Notes create no automatic follow-up work.
- `❌ Block`: any unresolved `CRITICAL` or `HIGH` finding, a missing pass, a required pass that no permitted model could complete, staged scope that is not isolated, a failed required check, a required security comparison without evidence, an unverified security candidate, or an unresolved high-severity missing test. Speculative concerns and coverage gaps never block on their own; reject or record them at adjudication so the gate converges.

## Step 9: Resume after a block or a change

A `❌ Block` stops the commit. Within the authorised task, fix the cause and
resume automatically without asking permission to retry. Ask only for a
decision or authority you actually lack. Preserve the reports, findings,
attempts and verification results for this commit. Recheck setup, scope,
tree and HEAD on resumption. A changed base requires a fresh review from
Step 2. If a prerequisite failed, resume there first. Never dispatch lanes
before the scan and required checks succeed.

- Collect any active reviews. Count missing or invalid reports
  and lanes with accepted blockers as outstanding. Fix accepted blockers
  before rerunning their lanes. Never retry a valid finding for a different
  verdict. If only independent verification is missing, resume that check
  under Step 8.
- With the same tree and evidence, retry only the outstanding lanes.
  Keep valid completed reports. If all five are complete, continue
  adjudication or retry the failed hook step after correcting its cause.
- For further edits, isolate the intended scope, capture the new tree,
  rescan and rerun affected checks (all if uncertain). Inspect
  `git diff <reviewed-tree-id> --cached` and add the affected lanes
  only for blocker fixes or independently changed scope. Check whether a
  change in context or evidence alters a conclusion even on the same tree.
- Give each selected lane a fresh brief for the new tree and the same
  base. A lane that has no valid first pass reviews its original scope. A lane
  rerun after a blocker fix uses the changes-since scope with the reviewed
  tree id. It reviews the changed hunks and their direct context, such as
  the enclosing function, direct callers and adjacent tests. Lanes that are
  not rerun keep their recorded evidence.

Never reset dispatch limits on resume. Follow the routing policy for
corrections, fallbacks and shared failures. If no permitted recovery
remains, preserve the evidence and report the exact `❌ Block`.

Stop when no real blocker remains. Never re-review a `MEDIUM` or `LOW`
fix, prose correction or mechanical edit just to confirm it. Verify the
delta yourself and record the evidence for the final tree. If the delta
introduces a new change in behaviour, authority or risk beyond the minor
fix, treat that change as new scope.

For a blocker fix, rerun only the affected lanes. Include the owning lane
and any lane whose conclusion depends on the changed behaviour or evidence.
For example, a recovery fix needs adversarial review. Add correctness only
if the caller's result changed and security if a required control changed.
Include CI/CD when a fix changes the work run or the evidence needed for release.
For new scope, assign the relevant independent first-pass checks. If you
cannot bound the new scope, reassess it from Step 2.

For each completed lane, compare its own reviewed tree with the final tree.
Record both IDs, the lanes rerun and why each retained conclusion still
holds. If quality timed out and a later fix changes only caller behaviour, run
quality and correctness. Retain adversarial, security and CI/CD only if their
scope and evidence still hold.

Return to Step 8 with all five results. Repeat for genuine fixes until
the decision is `✅ All Clear` or `📝 Proceed With Notes`. A rephrased
version of the same root cause is not a new finding. There is no round
limit while a genuine blocker remains. Review stops as soon as none does.

## Step 10: Record the approval and commit

Check that the effective `core.hooksPath` is `~/.config/scg-agent-git-hooks/`.
Confirm the staged tree and HEAD still match the final reviewed pair before
recording approval. A changed base needs a new scope assessment and review;
never stamp the new base onto an old review.

The hooks require approval for the exact tree and base or validate receipt
reuse for a prepared merge. Direct receipts also bind the repository, branch,
required lanes and maximum age. The hooks check scope again after running any
chained repository hooks. A staged change during that step blocks the commit.
The hooks do not run the review or scan. Rescan after every staged-tree change,
including mechanical deltas.

Automatic merges need matching approval for the staged result. Version 3 receipts retain the base explicitly,
including an unborn repository. Older receipts remain saved but cannot pass
the refreshed gate; follow the [adapter refresh guide](../../references/setup.md#refresh-an-existing-installation).

Then record the approval under `~/.cache/scg-agent-git-hooks/reviews/`:

```bash
~/.config/scg-agent-git-hooks/bin/scg-review-state approve --decision ALL_CLEAR --pass correctness=<requested-model>@<requested-variant>::<returned-model>@<returned-variant> --pass quality=<requested-model>@<requested-variant>::<returned-model>@<returned-variant> --pass adversarial=<requested-model>@<requested-variant>::<returned-model>@<returned-variant> --pass security=<requested-model>@<requested-variant>::<returned-model>@<returned-variant> --pass cicd=<requested-model>@<requested-variant>::<returned-model>@<returned-variant>
```

- `✅ All Clear` maps to `--decision ALL_CLEAR` and `📝 Proceed With Notes` maps to `--decision PROCEED_WITH_NOTES`. Never record approval for `❌ Block`.
- Each `--pass` value is `<requested-model>@<requested-variant-or-unavailable>::<returned-model-or-unverified>@<returned-variant-or-unverified-or-unavailable>`. Use the actual callable identifier and supported effort, or `unavailable` when effort is unsupported. When the runtime does not echo its serving identity, record `unverified@unverified` on the returned side; that absence never blocks approval.
- Never invent a value, and never record approval without a genuine five-lane review having run. A resolution-only review under [Prose-only conflict resolution](#prose-only-conflict-resolution) and changes-since reruns under Step 9 count only as those sections describe. Self-attesting the review is a bypass of the gate, not a review.

Commit with `<type>: <short summary>`, where type is `feat`, `fix`, `refactor`, `test`, `chore` or `docs`, matching the shared commit-msg hook.

## Rules that apply throughout

- Run this process once for the intended staged commit scope.
- Reviewers are read-only. They inspect the assigned Git objects and named context, never working-tree content. Share the parent's verification results with every lane.
- Every pass reads the installed `scg-ponytail:ponytail` skill in full before inspecting anything; give each pass its resolved absolute path under [Ponytail dependency](#ponytail-dependency). Ponytail informs judgement about the smallest correct change. It never makes style-only, speculative or out-of-lane findings reportable, never makes a `MEDIUM` or `LOW` finding blocking, and never justifies editing for rejected items.
- The parent owns orchestration. A reviewer must not run the whole gate or spawn its own reviewers. Use the runtime's actual subagent tools and schemas, and the current policy rather than model names remembered from an earlier turn.
