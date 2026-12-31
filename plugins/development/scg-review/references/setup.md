# Machine setup

This release targets macOS, Linux and native Windows with Python 3.11+, Git and
an owner-approved native Gitleaks executable. Installing the plugin does not
install providers or activate Git hooks, and does not prove a completed review.

## Interpreter

The hook helper runs on an interpreter recorded in the config as an absolute
path, so on Windows the gate never depends on PATH discovery:

- Windows defaults to the Python runtime shipped by Softcom AI,
  `%USERPROFILE%\.codex\mixed-model-router\runtime\python\python.exe`, or the
  same path under `ROUTER_HOME` when that variable is set. Native Windows has
  no `python3` on PATH, so a missing router runtime is a blocker rather than a
  reason to search for another interpreter.
- macOS and Linux keep the historical `python3` when the setting is absent, so
  an existing installation and its config bytes are unchanged.
- An explicit `interpreter` wins on every platform. It must be absolute, exist
  and be a Python 3.11 or newer that runs; the installer probes it before
  writing anything.

Git for Windows runs the Bash hook shims, which read that value from
`config.json`. Run `bin/scg-review-state` in Git Bash on Windows; it uses the
same interpreter for `approve`, `status` and `scan`.

## Reviewer preferences

Each user sets `review_models` in their local hook `config.json`, with separate
`codex` and `claude-code` profiles. Each pass has
an ordered list of callable `model@effort` choices; the first available suitable
entry is preferred, and later entries are permitted fallbacks. Use
`model@unavailable` when that model has no effort setting. For example, replace
these illustrative identifiers with models available in your client:

```json
"review_models": {
  "codex": {
    "simplification": ["your-codex-model@high"],
    "correctness": ["your-codex-model@high", "your-fallback@unavailable"],
    "quality": ["your-codex-model@high"],
    "adversarial": ["your-codex-model@high"],
    "security": ["your-security-model@high"],
    "cicd": ["your-cicd-model@low"]
  },
  "claude-code": {
    "simplification": ["your-claude-model@high"],
    "correctness": ["your-claude-model@high"],
    "quality": ["your-claude-model@high"],
    "adversarial": ["your-claude-model@high"],
    "security": ["your-security-model@high"],
    "cicd": ["your-cicd-model@low"]
  }
}
```

Preserve the scanner pin, interpreter, required lanes and receipt lifetime.
Run `~/.config/scg-agent-git-hooks/bin/scg-review-state models --client codex`
(or `--client claude-code`) to read back the choices. The skill requires this
before dispatch. A missing client profile never falls back to another client's
choices. The hook does not call a
provider or certify a model's capability; it records the completed lane choices.
Receipts must contain exactly the current required lanes. An old adapter without `models` needs the refresh
below before using this release. No plugin update selects models for the owner.

### Upgrade to five lanes

Version 0.8.0 adds the CI/CD reviewer. Setup refuses an older lane list
without changing it. Coordinate the switch across clients using this hook.

1. Enable `scg-ponytail` and `scg-optimise-ci` in each client before updating
   `scg-review`. Finish active reviews with their original versions.
2. With the owner's approval, back up the local config. Append `cicd` after
   `security` in `required_lanes`. On a three-lane installation, add
   `security` after `adversarial` first.
3. Add the owner's ordered choices for each new lane to every configured
   client profile. Preserve other settings, scanner pins and receipt files.
4. Run the setup check and read back `models` for each client. Start a
   fresh session. Old receipts cannot authorise a commit or merge under
   the new lane list. Run a genuine five-lane review.

Claude Code loads `scg-review:review-security` and `scg-review:review-cicd`.
The parent supplies the configured model and effort. Codex uses fresh child
contexts. Both clients use the bundled `security-review` skill for security
and the installed `scg-optimise-ci:optimise-ci` skill for CI/CD.
Verify both clients' actual new-session pickup before claiming local delivery.
Claude Code's [subagent reference](https://code.claude.com/docs/en/sub-agents#choose-an-effort-level)
documents per-invocation effort for version 2.1.292 and later. On older clients,
use a verified matching inherited session effort or stop at the selection gap.
Do not invent an effort field or silently change the owner's choice.

### Receipt scope in 0.7.2

The adapter now checks the reviewed base commit as well as the staged tree.
Version 3 receipts use `<tree>.<base>.review.json`, with `unborn` for a repository
that has no HEAD. Earlier receipt files remain untouched but cannot approve
new commits. Run a new genuine review after refreshing the adapter.

Each hook checks its approval again after running any chained repository hook.
Review a changed staged result before retrying.

### Prepared merge receipts

Use `git merge --no-commit --no-ff <branch>` to prepare a two-parent merge.
Run `scg-review-state status` to check whether it can reuse approval. The
adapter prints `Review state: merge carry-over` when all these conditions hold.

- Every commit the merge brings in has a current approved receipt for its tree
  and first parent. It must identify the receiving Git repository. The
  updated adapter records that identity in new receipts from the current
  worktree or another registered worktree of the same repository.
- The target branch and incoming branch changed disjoint sets of paths since
  their common base.
- The staged tree keeps the incoming version of every path the incoming
  branch changed and keeps the target version everywhere else.

Shallow history, multiple incoming parents and missing or expired receipts
require a full review under the defaults. Overlap also prevents automatic
reuse. For a proven prose-only conflict, follow the lightweight
[prepared merge procedure](../skills/pre-commit-review/SKILL.md#prepared-merge).
It still needs a new direct receipt with five genuine independent reports.
A GitHub approval alone does not
supply the local receipts. If Git starts the merge and commit in one command,
its early hook requires a direct receipt because the merge parent is not yet
available. Follow the [prepared merge procedure](../skills/pre-commit-review/SKILL.md#prepared-merge)
for the secret scan and project checks.

Receipts recorded before this change contain a checkout path only. They
continue to support direct approval. Merge reuse starts with receipts that
record the Git repository identity.

When a prepared merge cannot reuse approval, `status` prints
`merge carry-over refused: <reason>`, and the blocked hook shows the same
reason. Use the reason to decide what needs a full review.

### Optional merge reuse rules

The `merge_reuse` block in `config.json` is optional. When it is absent, or
every value is the default, the rules above apply, with one stricter rule: a
`BLOCK` receipt in the receipt folder of any current worktree stops reuse. An unknown
key or a wrong value type stops every hook with an error, so fix the block
before you commit.

```json
"merge_reuse": {
  "reuse_any_age_receipts": true,
  "allow_clean_overlap": true,
  "overlap_review_paths": ["infra/*", ".github/*"],
  "stable_repository_id": true,
  "own_receipt_ttl_seconds": 259200,
  "patch_id_reuse": false
}
```

| Key | Default | Effect |
| --- | --- | --- |
| `reuse_any_age_receipts` | `false` | When `true`, a receipt for an incoming commit's exact tree and first parent is valid at any age. An incoming two-parent merge commit needs no receipt when its tree is Git's own conflict-free merge of its parents; if both parents changed the same file, `allow_clean_overlap` must also be `true`. Octopus merges are refused. Direct commits keep the normal lifetime. |
| `allow_clean_overlap` | `false` | When `true`, both sides can change the same file if the result is exactly Git's conflict-free merge (`git merge-tree --write-tree`). |
| `overlap_review_paths` | `[]` | Glob patterns. A path that both sides changed, or that differs from both parents in the result (for example a rename target), always needs a full review when it matches. `*` also matches `/`. |
| `own_receipt_ttl_seconds` | the receipt lifetime | A separate lifetime for receipts of incoming commits during merge reuse only, from 1 second to 7 days. `reuse_any_age_receipts` overrides it. |
| `stable_repository_id` | `false` | When `true`, `approve` creates a random ID in `<git-common-dir>/scg-repository-id` once, records it as `scg_repository_id` and writes a copy of every receipt under `~/.cache/scg-agent-git-hooks/reviews/repo/<id>/`. Merge reuse then finds receipts after a folder move or a worktree removal. A new clone gets a different ID. |
| `patch_id_reuse` | `false` | Not available yet. `true` is an error. |

No setting trusts a branch or remote-tracking ref. Refs and their reflogs are
local data that anyone can change, so they never prove a review.

The mechanical merge proof is refused when Git config sets a merge driver
(`merge.<name>.driver` or `merge.default`) or `attr.tree`. It is also refused
when a `merge` attribute on a changed path selects a driver other than `text`
or `binary`, in the result tree or in the worktree (including untracked
`.gitattributes` files). A hand-resolved conflict, a hand edit and staged
conflict markers all fail the proof. Shallow history, grafts and more than one
merge base always need a full review. A `BLOCK` receipt for the same tree and
base stops reuse, even when another folder holds an approval. Reuse reads the
receipt folder of every worktree that `git worktree list` shows, and the stable
store when `stable_repository_id` is `true`; a removed worktree's folder is not
read. The proof needs Git 2.40 or later (`git merge-tree --write-tree` and
`git check-attr --source`); an older Git refuses the merge. The project checks must still pass for the merge.

## Owner-managed non-secret adjudications

The pinned scanner still runs across the full staged diff. Repository ignore
files, inline allow comments and scanner environment overrides remain refused.
An owner may separately approve exact non-secret findings in the local
`~/.config/scg-agent-git-hooks/scan-adjudications.json` file. No repository
file or command-line flag can supply those approvals.

This storage is qualified on POSIX only. The file must be a regular owner-only
file, outside the repository, in an owner-managed directory. Symlinks and
permissions allowing other users to write are refused. Native Windows scans
retain their existing behavior; adjudication remains unavailable there.

Each repository scope binds its exact origin URL and resolved Git common
directory. It records `approvedBy`, `approvedAt` and `reason`. Each entry in
`findings` binds `file`, `rule`, `line`, `stagedFileSha256` and `reason`.
The document uses `schemaVersion: 1` and a `repositories` array. Provision it
only after the owner approves the redacted inventory and source classification.

A scanner exit of 1 is adjudicated only when its valid JSON report contains
exclusively approved matches against regular staged blobs. Changed paths,
rules, lines, file hashes, repository identities or staged trees fail closed.
New matches, malformed reports and scanner execution failures still block.
The successful scan visibly reports the adjudicated count; it never claims
the findings were absent. All independent review and receipt gates still apply.

## Gitleaks scanner

The configured Gitleaks scanner is a pinned native executable: an absolute
path, an exact version and a lowercase SHA-256, with provenance recorded by the
owner. It can also run on its own, from the repository being scanned, with the
intended changes staged:

```powershell
python "<absolute-plugin-root>\support\git-hooks\lib\scg_agent_git_hooks.py" scan
```

The pin lives at `%USERPROFILE%\.config\scg-agent-git-hooks\config.json`
(macOS/Linux: `~/.config/scg-agent-git-hooks/config.json`) and must name an
absolute executable path as a JSON value, either with forward slashes
(`C:/Tools/Gitleaks/gitleaks.exe`) or with escaped backslashes. Quote the script
path, because user and plugin paths commonly contain spaces. A standalone scan
is scanner evidence, not a completed review: the gate still requires the
installed hooks and an approval receipt.

Run from a clone of the repository, or substitute the installed plugin's
absolute root for `plugins/development/scg-review`:

```sh
python3 plugins/development/scg-review/scripts/setup.py check --repo /absolute/path/to/repo
```

For first-time provisioning, have the machine owner supply a reviewed JSON
configuration. The scanner checksum must come from a trusted release or an
approved installation, not just whichever executable is on PATH. Save the JSON
configuration as UTF-8. Its shape is:

```json
{
  "review_state_ttl_seconds": 86400,
  "required_lanes": ["correctness", "quality", "adversarial", "security", "cicd"],
  "gitleaks": {
    "binary": "/absolute/path/to/approved/gitleaks",
    "version": "approved-version",
    "sha256": "approved-64-character-lowercase-sha256",
    "provenance": "approved-release-or-installation-reference",
    "timeout_seconds": 60
  }
}
```

`interpreter` is optional. Omit it on macOS/Linux to keep `python3` and on
Windows to accept the router's runtime; set it to override either default:

```json
{
  "interpreter": "C:/Program Files/Python 3.14/python.exe",
  "review_state_ttl_seconds": 86400,
  "required_lanes": ["correctness", "quality", "adversarial", "security", "cicd"],
  "gitleaks": { "...": "..." }
}
```

Then explicitly provision that repository:

```sh
python3 plugins/development/scg-review/scripts/setup.py install --repo /absolute/path/to/repo --config /absolute/path/to/approved-config.json
python3 plugins/development/scg-review/scripts/setup.py check --repo /absolute/path/to/repo
```

On native Windows, run the same commands in PowerShell with the router's runtime:

```powershell
& "$env:USERPROFILE\.codex\mixed-model-router\runtime\python\python.exe" "<plugin-root>\scripts\setup.py" install --repo "<path>" --config "<path>"
& "$env:USERPROFILE\.codex\mixed-model-router\runtime\python\python.exe" "<plugin-root>\scripts\setup.py" check --repo "<path>"
```

The installer records the resolved interpreter in the installed `config.json`,
which is what the shims read.

The installer verifies the scanner pin before running the scanner. It checks
an explicit interpreter or the Windows runtime before using it. It creates the
shared adapter only if absent and refuses different existing files/config.
Fresh POSIX setup restores executable permissions on the copied shims and
validates the complete copy before setting `core.hooksPath`. Plugin caches do
not need to retain those permissions. It preserves executable hooks in the
repository's normal `.git/hooks` through the existing adapter's chaining behaviour. On
Windows it uses Git's hook runner to preserve the hook's declared interpreter.
A different effective `core.hooksPath` requires a deliberate
migration; the installer stops without overwriting it. Plugin updates do not
mutate machine configuration or refresh scanner pins.

### Refresh an existing installation

A plugin update changes the bundled hook adapter but never the installed copy,
and `setup.py check` compares each installed file with the bundled bytes. After
updating to a release that changes the adapter, the check names every file that
differs, for example `Existing adapter differs or is incomplete: pre-commit; no
files replaced.` Coordinate the refresh with active reviews in every client
that shares this adapter. Copy the changed files, including the merge shim:

```sh
cp "<plugin-root>/support/git-hooks/pre-commit" \
   "<plugin-root>/support/git-hooks/pre-merge-commit" \
   "<plugin-root>/support/git-hooks/commit-msg" ~/.config/scg-agent-git-hooks/
cp "<plugin-root>/support/git-hooks/bin/scg-review-state" ~/.config/scg-agent-git-hooks/bin/
cp "<plugin-root>/support/git-hooks/lib/scg_agent_git_hooks.py" \
   "<plugin-root>/support/git-hooks/lib/scg_review_receipts.py" \
   "<plugin-root>/support/git-hooks/lib/scg_scan_adjudications.py" ~/.config/scg-agent-git-hooks/lib/
chmod +x ~/.config/scg-agent-git-hooks/pre-commit \
         ~/.config/scg-agent-git-hooks/pre-merge-commit \
         ~/.config/scg-agent-git-hooks/commit-msg \
         ~/.config/scg-agent-git-hooks/bin/scg-review-state
python3 "<plugin-root>/scripts/setup.py" check --repo /absolute/path/to/repo
```

Keep `config.json` (including the recorded `interpreter`), the repository's
effective `core.hooksPath` and review receipts unchanged during an adapter refresh.
For a lane change, follow the separate [upgrade instructions](#upgrade-to-five-lanes).
The check passing
is the evidence that the refresh is complete; the installer's exact-match
refusal for every other difference stays in place.

After local setup passes, verify provider access through the required review
calls. An unavailable selected model can use a permitted fallback; no eligible model
for a required pass remains a blocker. New plugin versions take effect in a
new Codex task. Existing standalone skills or hard-coded AGENTS.md references
can still select an older copy; use the plugin's bundled skills explicitly
until the owner has migrated those references.

The hooks check repository, branch, tree, base, age and required lane labels.
They do not run the scan or reviews, or cryptographically prove reviewer identity.
The skill requires genuine reviews and scanning before approval; never invent receipts.

After committing, use [the review export](export.md) to share sanitized,
commit-bound evidence with the PR. Exporting never creates an approval.
