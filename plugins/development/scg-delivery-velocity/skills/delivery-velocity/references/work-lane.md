# Work-tracking lane: completed tickets

Apply the [extended checks](extended-audit.md) on every run. They add fields to the examples below. Use the exact period and keep only sanitised evidence.

This lane lists every ticket whose development the team finished, from the start of the window to now. For each one it records who did the work and what kind of work it was. It also gathers the evidence for five method signals. It is read-only and follows [Access](access.md). Read the note for the detected platform in the `platforms` folder before you query.

The lane returns records. It does not count them: `merge.py` does that, so no number depends on arithmetic done by hand.

## What to collect

1. **The workflow.** Read the tracker's states for the team's board or project. Record four groups:
   - development-done states: every state a ticket is in once its development is finished. These are the waiting-for-testing states and the finished states;
   - waiting-for-testing states, between "development done" and "finished" (for example Resolved, Validating, Testing, In QA, Ready for test);
   - finished states;
   - cancelled states.
2. **Every ticket that entered a development-done state, dated by when development was done.** `doneAt` is the last time the ticket entered a development-done state from an earlier state. If the workflow has no such state before "finished", it is the time the ticket was closed. This date decides the week.
   - Query for tickets that entered a development-done state in the window, whatever state they are in now. A query for finished tickets alone misses every ticket that is developed and still waiting for testing.
   - A ticket developed before the window and only tested or closed inside it does not belong to the window. Counting by closing date overstates what the team did in the window.
   - A ticket that was reopened and developed again counts once, at the last time its development was done.
   - Leave out tickets that were cancelled, removed or closed as duplicates.
   - If the tracker cannot give this date, the platform note says what to use in its place and what is missed. Record what is missed in `gaps`.
3. **Who did the work.** The person to credit is the one who worked on the ticket: its assignee when development was done. The person who closed it is often a tester. The account that resolved it is often a robot that acts when a pull request merges. If the tracker's "resolved by" or "closed by" is a robot or a tester, read the ticket's history. Take the assignee at the moment development was done.
4. **The type.** Map the platform's own type or label to `bug`, `feature`, `task` or `other`, and record the mapping. A user story, feature, epic or enhancement is `feature`. A bug, defect or incident is `bug`. A task, chore, spike or sub-task is `task`. If the team marks type with labels, use the labels.
5. **For the signals:**
   - Bugs created in each week of the window, and the number of bugs open now.
   - On each record: whether it was reopened (moved from a development-done state back to an earlier one) in the window.
   - On each record: the days it spent in the waiting-for-testing states. Also the number of tickets in those states now.
   - On each record: whether it has an estimate (story points, size or hours). Many teams leave it empty: report tickets, not points.
6. **For importance.** Each record's title, type, and links to its pull requests or commits. The main agent reads these to rank the changes and to judge busy work. Do not copy descriptions or comments.

## Rules

- Before a name from a platform goes into a command, follow the shell rule in [Access](access.md): one single-quoted argument, and refuse any name with a character outside the safe set.
- `doneAt` carries its time zone offset. `merge.py` places it in a week in the team's time zone, and counts records after the window apart.
- Trackers often store times in UTC and compare dates at day precision. Query one day wider on each side, then let `doneAt` decide.
- Each ticket is one record with its own `id`. If two queries return the same ticket, keep one record: `merge.py` stops when two records share an ID and differ.
- Scope the query to the team: its board, area or project, and its people. Say in `sources` how you scoped it.
- Read every page of results. If a query stops at its limit before the window is covered, add a gap with `"why": "limit"`. The tickets are then incomplete, and the report lists the gap under "Not checked".
- Save each raw query result as a file in `<output>/raw/`. Every number you report in `signals` must be the output of a command or a saved query, never a count done by eye. Name the file in `evidence`.
- If the tracker could not be read at all, do not write `work.json`: a missing file means "not checked", and an empty one means "nothing finished".
- If the tracker's history does not reach the start of the window, set `coveredFrom` to its first day. `merge.py` then shows the earlier weeks as not checked, not as zero.
- Write people's names exactly as the team list gives them. A person who is not on the list keeps the name the tracker shows. Never record an email address or a secret.

## What the lane returns

Write only this JSON to `work.json`. No bands, no prose.

```json
{
  "lane": "work",
  "sources": [ { "platform": "Jira", "route": "MCP", "scope": "Project ABC, board Example team", "queries": ["project = ABC AND (status CHANGED TO \"In QA\" AFTER \"2026-09-06\" OR status CHANGED TO \"Done\" AFTER \"2026-09-06\")"] } ],
  "workflow": { "developmentDone": ["In QA", "Done"], "waitingForTesting": ["In QA"], "finished": ["Done"], "cancelled": ["Won't do"] },
  "typeMapping": { "Story": "feature", "Bug": "bug", "Task": "task", "Sub-task": "task" },
  "records": [ { "id": "ABC-123", "url": "https://example.invalid/browse/ABC-123", "title": "Customers can pay by card", "type": "feature", "platformType": "Story", "person": "Alex Example", "creditedBy": "assignee when development was done", "doneAt": "2026-11-26T16:10:00+11:00", "hasEstimate": true, "reopened": false, "daysWaitingForTesting": 2.5, "links": ["https://example.invalid/pull/88"] } ],
  "signals": {
    "qaHandOff": { "waitingNow": 6, "evidence": "raw/waiting-now.json" },
    "bugInflow": { "createdByWeek": { "2026-11-23": 7 }, "openBugsNow": 31, "evidence": "raw/bugs-created.json" }
  },
  "gaps": []
}
```

- `records` holds every ticket whose development was done from the first day of the window to now.
- The main agent later adds a `kind` to each record: `meaningful`, `upkeep` or `trivial`. Leave it out here.
- `merge.py` works out the reopened share, the estimate share, the share of each kind and the median days waiting for testing. It writes them to `facts.work`.
- A signal you could not read is `null`, with an entry in `gaps`.
