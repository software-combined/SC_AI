# Bitbucket: Cloud, Data Center and Pipelines

Not re-checked on the authoring date (2026-11-28): the vendor's API pages could not be read that day. Confirm each call against the product's own API help before you rely on it.

## Route

Bitbucket has no official command line tool that reuses a sign-in. Use, in this order:

1. An Atlassian or Bitbucket MCP server or connector, if the client has one.
2. Git for code history: a full bare clone with the user's own Git sign-in.
3. The signed-in browser for pull requests, pipelines and deployments. A page on the product's own address can read its REST API with the session it has.

Never ask for an app password or an access token.

## Bitbucket Cloud

Calls are under `https://api.bitbucket.org/2.0/repositories/<workspace>/<repo>/`. Results are paged: follow `next` until it is absent.

| Need | Read |
|---|---|
| Environments | `environments/`: each has a name and an environment type (Test, Staging or Production) |
| Deployments | `deployments/`: each names its environment, its release and its state |
| Pipeline runs | `pipelines/?sort=-created_on`: each has a trigger, a target branch and a result |
| Pull requests | `pullrequests?state=MERGED&q=updated_on >= <start>`: each has `author`, `created_on`, `updated_on`, `merge_commit`, `destination.branch` and `participants` with `approved` |

- Production is `Verified` when the environment's type is Production.
- A step marked `trigger: manual` in `bitbucket-pipelines.yml` is a manual deployment.
- `approvedByOther` is true when a participant other than the author has `approved` set.
- Bitbucket Cloud issues are rarely used: most teams track work in Jira. See the [Jira note](jira.md).

## Bitbucket Data Center

Calls are under `<base>/rest/api/1.0/projects/<key>/repos/<slug>/`.

- Pull requests: `pull-requests?state=MERGED&order=NEWEST`, paged with `start`. Each has `author`, `createdDate`, `closedDate`, `toRef` and `reviewers` with `approved`.
- Data Center records no deployments of its own. Read them from the tool that deploys: Jenkins, Bamboo or another pipeline.

## Code

- Prefer Git: a full bare clone and `code_stats.py`.
- A pull request whose source and destination are both counted branches is a branch-to-branch merge. If it was squashed, pass its merge commit to `--skip-commit`.
- For a squash merge, check who the merge commit's author is. If it is not the pull request author, use `--credit` with the pull request's merge commit.
