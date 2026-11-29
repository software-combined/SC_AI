# Linear: work tracking

Checked on 2026-11-28: the filter syntax and the MCP server against linear.app/developers. Field names were not re-checked that day: confirm them against the API's own schema.

## Route

Use, in this order:

1. The Linear MCP server or connector, if the client has one. It reads issues with the user's sign-in.
2. The signed-in browser: a team's issue views filter by state and date and export what they show.

Linear's GraphQL API needs a personal key. Never ask for one.

## Work tracking

- First read the team's workflow and list the development-done states: review and testing states such as "In Review" or "Ready for QA", and the completed states.
- Run two queries and join them by issue ID:
  - Completed issues: state type `completed` and `completedAt` at or after the day before the window. In GraphQL terms: `filter: { state: { type: { eq: "completed" } }, completedAt: { gte: "<start>" } }`.
  - Issues developed and still waiting: current state is one of the review or testing states, and `updatedAt` at or after the day before the window.
- A state of type `canceled` is not finished work.
- Ask for `identifier`, `title`, `url`, `completedAt`, `startedAt`, `assignee`, `labels`, `estimate` and `state`.
- `doneAt` is the last time the issue entered a development-done state, read from the issue's history. If the workflow has no review or testing state, use `completedAt`.
- What this cannot catch: an issue that entered a testing state in the window and has since moved back to an earlier state. Its work is not finished, so it is right to leave it out.
- The history gives reopen events and the time in each state. Credit the assignee when development was done.
- Linear has no ticket type. Type comes from labels such as `Bug`, `Feature` and `Improvement`: record the mapping. An issue with no type label is `other`.
- `estimate` is empty when the team does not estimate: report how many issues carry one.
- Bugs created in the window: the `Bug` label with `createdAt` in range.

## Delivery and code

Linear links issues to pull requests but owns neither. Read deployments and code from the pipeline and the code host. The linked pull request on each issue ties a change to its ticket.
