# Jira: work tracking

Not re-checked on the authoring date (2026-11-28): the vendor's API pages could not be read that day and the `jira` command line tool was not installed. Confirm each call against your site before you rely on it.

## Route

Use, in this order:

1. An Atlassian MCP server or connector, if the client has one: it runs JQL searches with the user's sign-in.
2. The `jira` command line tool, if it is installed and set up: `jira me` shows the account, and `jira issue list -q '<JQL>' --plain` runs a search. Check the flags with `jira issue list --help`.
3. The signed-in browser. The issue search page runs the same JQL. A page on the site's own address can also read its REST search with the session it has.

Never ask for an API token.

## Work tracking

- First read the board's workflow and list the development-done states: the testing states (In QA, Ready for test, UAT) and the finished states.
- Query for tickets that entered a development-done state in the window, whatever state they are in now. Write one clause for each state and join them with `OR`: `project = <KEY> AND (status CHANGED TO "In QA" AFTER "<day before the window>" OR status CHANGED TO "Done" AFTER "<day before the window>")`. A query for `statusCategory = Done` alone misses every ticket that is developed and still waiting for testing.
- Ask for the fields `issuetype`, `summary`, `assignee`, `resolutiondate`, `resolution`, `status`, `labels` and the story points field, with `expand=changelog` for the history.
- `doneAt` is the last time the ticket entered a development-done state, read from the change history. `resolutiondate` is that time only when the workflow sets a resolution as development ends.
- Leave out resolutions that mean no work was done, such as "Won't Do", "Duplicate" and "Cannot Reproduce".
- JQL reads dates in the signed-in user's time zone and at day precision. Query one day wider and let the exact time decide.
- The change history also gives reopen events, the time spent in each state and the assignee at each moment. Credit the assignee when development was done, not the person who made the last transition.
- Type comes from `issuetype`: Bug is `bug`; Story, Epic, Improvement and New Feature are `feature`; Task and Sub-task are `task`.
- The story points field has a different ID on each site. Find it once from the field list, and report how many tickets carry a value.
- Scope the search to the team with the board's filter, a component, a team field or the list of assignees. Say which.
- Bugs created in the window: `project = <KEY> AND issuetype = Bug AND created >= "<start>"`. Open bugs now: `project = <KEY> AND issuetype = Bug AND statusCategory != Done`.

## Delivery and code

Jira shows deployments and pull requests that other tools send to it. Read them from the tool that owns them: the code host and the pipeline. Use the ticket keys in pull request titles and branch names to link a change to its ticket.
