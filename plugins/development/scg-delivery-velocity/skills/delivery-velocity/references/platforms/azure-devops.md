# Azure DevOps: Repos, Boards and Pipelines

Checked on 2026-11-28. Command flags were checked against `az` with the `azure-devops` extension 1.0.11, and the classic deployments call against Microsoft Learn. The behaviour notes below come from one live audit through the browser route. Pass `--org` and `--project` on every command.

## Route

- `az devops configure --list` and `az account show --query user.name` show the sign-in. Then make one small read, such as `az repos list --org '<url>' --project '<name>' --query '[].name'`.
- The command line and Git over HTTPS are often not signed in to a client's tenant even when the browser is. If the small read fails, use the browser route.
- Any REST read below also works as `az devops invoke --area <area> --resource <resource> --route-parameters project=<name> --query-parameters <name>=<value> --api-version 7.1 --http-method GET`, or as `az rest --method get --url <address> --resource 499b84ac-1321-427f-aa17-267ca6975798` (that value is the public ID of the Azure DevOps service, not a secret).

### Browser route

- A page on `dev.azure.com` can call the REST API on the same address with the session it has. `GET` works, and so do the read-only `POST` queries: work item query (`wiql`), `workitemsbatch` and Git `fileDiffs`.
- The page's security policy blocks sending data to another address. Do not try: count inside the page.
- Tool output is cut at about 1 KB. Keep raw rows in a page variable, write totals into a page element, and read that element's text. Read long results back in parts.

## Delivery

A project can use three kinds of deployment at once. Check all three.

| Kind | Read |
|---|---|
| Pipeline runs | `az pipelines list`, then `az pipelines runs list --pipeline-ids <id> --result succeeded --query-order FinishTimeDesc --top 500`. Each run has `finishTime`, `sourceBranch`, `reason` and `requestedFor`. |
| YAML environments | `GET https://dev.azure.com/<org>/<project>/_apis/distributedtask/environments?api-version=7.1`, then `.../environments/<id>/environmentdeploymentrecords?api-version=7.1` for each. If the version is refused, use the preview version the error names. |
| Classic releases | `GET https://vsrm.dev.azure.com/<org>/<project>/_apis/release/deployments?deploymentStatus=succeeded&minStartedTime=<start>&maxStartedTime=<end>&$top=100&api-version=7.1`, paged with `continuationToken`. Each row has `releaseEnvironment`, `releaseDefinition`, `startedOn` and `requestedFor`. |

- YAML environments can be stale or cover only some products. Real production releases are often plain pipeline runs started by hand, with a definition named "Prod", "PROD", "RELEASE" or "Publish". Find production from the definition name together with the environment or stage name. Label that rule `Inferred` and ask the fact-checker to confirm it.
- A definition can match by name and ship nothing, for example one that creates a release branch. Leave it out.
- Group the pipeline definitions into products by name. One product often has several definitions, such as "Product A - Build", "Product A - PROD" and "Product A - Publish": these are one product. List every product in `products`, with the same name on each of its production records.
- List a product that had no production run in the window too. Read the full list from `az pipelines list` and the classic release definitions, not only from the runs in the window. A product with no run is the one a total would hide.
- `reason` tells the trigger: `manual` is a person, and `individualCI`, `batchedCI`, `schedule` and `buildCompletion` are automatic. `requestedFor` is the person.
- Pull request checks are runs with `--reason pullRequest`. A build validation policy on the target branch is what blocks a merge: `az repos policy list --repository-id <id> --branch '<branch>'`.

## Work tracking

- Query by the development-done date with WIQL: `az boards query --project '<project>' --wiql 'SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = @project AND [System.AreaPath] UNDER "<area>" AND [Microsoft.VSTS.Common.ResolvedDate] >= "<day before the window>"'`. The whole query is one single-quoted argument, and the text values inside it use double quotes. Refuse an area path that holds a quote character. This query has no state filter, so it also returns items that are resolved and still waiting for testing. Run a second query for items that were closed with no resolved date, on `[Microsoft.VSTS.Common.ClosedDate]`. Give each item one record: `merge.py` stops if the two queries give different records for one ID. WIQL compares dates by day, so let the exact `doneAt` decide. A query returns at most 20,000 items.
- `doneAt` is `Microsoft.VSTS.Common.ResolvedDate`, which holds the last time the item was resolved. Use `ClosedDate` when the item was never resolved. An item resolved before the window and closed inside it does not count.
- Read fields in batches of 200 with `POST .../_apis/wit/workitemsbatch?api-version=7.1`: `System.WorkItemType`, `System.State`, `System.Title`, `System.AssignedTo`, the resolved and closed dates, and `Microsoft.VSTS.Scheduling.StoryPoints`.
- `ResolvedBy` is often "Project Collection Build Service": completing a pull request resolves its linked items. `ClosedBy` is often a tester. Credit the person from the item's revisions (`GET .../_apis/wit/workitems/<id>/revisions`): take `System.AssignedTo` at the revision where the resolved date was set.
- The revisions also give reopen events and the time spent in states such as Resolved.
- Types: Bug is `bug`; User Story, Product Backlog Item, Feature and Epic are `feature`; Task is `task`. Story points are often empty: report how many items carry them.
- State names differ by process. The state category (`Completed`, `Resolved`, `Removed`) is in `GET .../_apis/wit/workitemtypes/<type>/states`.

## Code

- Prefer Git: a full bare clone and `code_stats.py`.
- Pull requests: `az repos pr list --repository '<name>' --status completed --target-branch '<branch>' --top 500 --skip <n>`, or REST `.../pullrequests?searchCriteria.status=completed&searchCriteria.minTime=<start>&searchCriteria.queryTimeRangeType=closed`. Each has `createdBy`, `creationDate`, `closedDate`, `lastMergeCommit`, `sourceRefName`, `targetRefName` and `reviewers` with a `vote` (10 or 5 is an approval).
- A squash-merge commit's author is the person who completed the pull request. Credit `createdBy`, matched through `lastMergeCommit`, with the `--credit` file.
- A pull request whose source and target are both counted branches is a branch-to-branch merge. If it was squashed, pass its `lastMergeCommit` to `--skip-commit`.
- The script leaves out commits by "Project Collection Build Service".
- Work often lands on a branch that is not the default one. Read the pull request targets to find it.

### Lines of code without Git

The commits call returns counts of changed files, not lines. To count lines through the REST API:

1. List commits for each counted branch with `searchCriteria.itemVersion.version=<branch>`. A list with no branch returns feature-branch commits and their squash-merge copies. Remove repeated commit IDs.
2. `GET .../commits/<id>` for its parents. Skip a commit that does not have exactly one parent.
3. `GET .../commits/<id>/changes` for the changed files.
4. `POST .../_apis/git/repositories/<id>/fileDiffs?api-version=7.1` with `baseVersionCommit` set to the parent and `targetVersionCommit` to the commit, for up to 40 files a call.
   - For an added file, send `path` and no `originalPath`. Sending `originalPath` for an added file returns error 500 (VS403420) and fails the whole batch. For a deleted file, `{"originalPath": "<path>", "path": ""}` worked. That was observed in one audit only.
   - The answer holds line blocks, each with a change type. Add `modifiedLinesCount` of the add and edit blocks to lines added. Add `originalLinesCount` of the delete and edit blocks to lines removed.
5. Apply the same path rules as `code_stats.py`, and leave out the branch-to-branch squash commits.
6. Write the result in the shape of the script's output, with its `since`, `until` and `timeZone` fields. `merge.py` checks them against the window.

About six calls at a time is safe. Allow about 15 minutes for 1,300 commits.

## Identities

The same person often commits under several names and addresses: a personal address, or the same name in different capitals. Join them by name, confirm the mapping, and list it in `identities`.
