# GitHub: repositories, Issues, Projects, Actions and Deployments

Checked on 2026-11-28: command flags and `--json` field names against `gh` 2.103.0. Pass `--repo '<owner>/<name>'` on every command.

## Route

`gh auth status` shows the sign-in. Then make one small read: `gh repo view '<owner>/<name>' --json defaultBranchRef`. For GitHub Enterprise Server, add the host: `--repo '<host>/<owner>/<name>'`.

Every API call below carries `--method GET`. Keep it, and put each parameter in the address. With `-f`, `-F` or `--field`, the same command sends a `POST`, which can write.

## Delivery

A repository can record deployments in two places. Check both.

| Kind | Read |
|---|---|
| Environments | `gh api --method GET 'repos/<owner>/<name>/environments'` |
| Deployments | `gh api --method GET --paginate 'repos/<owner>/<name>/deployments?environment=<env>&per_page=100'`. A deployment succeeded when its newest status is `success`: `gh api --method GET 'repos/<owner>/<name>/deployments/<id>/statuses'`. |
| Workflow runs | `gh run list --workflow '<file>' --status success --created '>=<start>' --limit 1000 --json databaseId,workflowName,event,headBranch,headSha,createdAt,updatedAt,conclusion,url` |
| Releases and tags | `gh release list --limit 200 --exclude-drafts --json tagName,name,publishedAt,isPrerelease`. For tags with no release, read tag dates from the clone. |

- A workflow that deploys without `environment:` leaves no deployment record. Read the workflow files to see which jobs deploy and where.
- Production is `Verified` when an environment named for production has protection rules or the user confirms it. A workflow name alone is `Inferred`.
- `event` tells the trigger: `workflow_dispatch` is a person, and `push`, `schedule` and `release` are automatic. The run's actor is the person.
- A pre-release is a release to a test audience. Count it as a release only if customers receive it.
- Pull request checks are runs with `--event pull_request`.
- Two things can block a merge, so read both. Rulesets: `gh api --method GET 'repos/<owner>/<name>/rules/branches/<branch>'`. Classic branch protection: `gh api --method GET 'repos/<owner>/<name>/branches/<branch>/protection'`. The second call needs admin access. If it is refused, record branch protection as `unreadable`: an empty ruleset answer alone does not show that nothing blocks.

## Work tracking

- Closed issues: `gh issue list --state closed --search 'closed:>=<start>' --limit 1000 --json number,title,issueType,labels,assignees,closedAt,stateReason,closedByPullRequestsReferences,url`. Leave out a `stateReason` of `NOT_PLANNED` or duplicate.
- GitHub gives an issue no development-done date. Use the merge time of the last pull request linked to it. If it has no linked pull request, use `closedAt`.
- An issue whose pull request merged in the window counts even while it is still open and waiting for testing. Find these from the merged pull requests: each lists the issues it closes in `closingIssuesReferences`.
- What this cannot catch: an open issue with no linked pull request that sits in a testing column. A project board shows its current column but not the date it arrived: `gh project item-list <number> --owner '<org>' --format json --limit 1000`. This needs the `read:project` permission on the sign-in. If it is missing, record the board as `unreadable`; do not ask for a token. Count the items in testing columns for the waiting-for-testing signal, and add a gap with `"why": "absent"` that says such items are not dated.
- Type comes from `issueType` when the organisation uses issue types, otherwise from labels such as `bug`, `enhancement` and `feature`.
- Reopen events are in the issue timeline: `gh api --method GET --paginate 'repos/<owner>/<name>/issues/<number>/timeline'`.

## Code

- Prefer Git: a full bare clone and `code_stats.py`.
- Pull requests: `gh pr list --state merged --base '<branch>' --search 'merged:>=<start>' --limit 1000 --json number,title,author,createdAt,mergedAt,mergeCommit,headRefName,baseRefName,commits,reviews,closingIssuesReferences,additions,deletions,url`.
- `approvedByOther` is true when `reviews` holds a state of `APPROVED` from someone other than `author`.
- `firstCommitAt` is the earliest date in `commits`.
- A pull request whose `headRefName` and `baseRefName` are both counted branches is a branch-to-branch merge. If it was squashed, pass its `mergeCommit` to `--skip-commit`.
- On GitHub, a squash-merge commit keeps the pull request author as its author, so `--credit` is rarely needed. Check one before you rely on that.
- Robot authors such as `dependabot[bot]` are left out by the script.
