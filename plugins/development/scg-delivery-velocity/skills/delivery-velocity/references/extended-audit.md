# Delivery and quality checks for every audit

Use the same definitions across companies. Adapt the state map, products and sources.
Keep only the minimum evidence needed. Do not retain customer text, credentials or private URLs.
When evidence is missing, state the reason and the first record to check next.

## Scope and dates

Set `period.from` to the start and `period.until` to the first excluded instant, with UTC offsets.
Use the team's time zone. Include all complete Monday to Sunday weeks in `window`.
Keep the adjacent partial weeks in the period. Only complete weeks affect ratings.
With no complete week, give a dated, unrated table of the observed events and gaps.
Do not pad a short period with empty weeks.

List the products before counting. Agree one name per product across the three lanes.
Include inactive products, internal tools, shared services and unknown owners.
Use one product per record. Leave a shared or uncertain item in its own group.
Check the mapping against repository paths, build targets and tracker areas.
Explain changes of scope and name. Compare equal weeks with the same products and records.
Say which products matter most only when a source supports that choice.

## Additional lane data

Include these sections in the existing lane files. Each section uses
`{"complete":true,"records":[...]}`. Give records stable, source-qualified IDs.
Page to the end. Use the original event time with its offset. Keep a clean link or a
private evidence reference for each record. Save only the fields needed for a check.
An empty list means a verified zero. Omit an unread section or use `complete:false`.
Explain each gap in `notChecked`. Record a later first reliable day in the section's
`coveredFrom` (YYYY-MM-DD). A partial week stays unknown. Never assume the oldest
surviving record marks the start of complete history. Report retained counts separately
in the summary if the source cannot establish complete weeks.

### Work tracking

Add `history` to work.json. Include every ticket open at the start, created,
reopened, removed, changed or closed in the period. Fetch the full ordered history
from creation, including unchanged old tickets. Compare opening and weekly open IDs
against historical snapshots. Reconcile additions, closures, reopenings, duplicates
and removals to the final list. Explain transfers. Exclude test plans and test cases.

```json
{"id":"board-41","type":"bug","product":"Mail","states":[["2026-10-01T09:00:00Z","open"],["2026-10-02T10:00:00Z","active"],["2026-10-03T11:00:00Z","waiting"],["2026-10-05T12:00:00Z","closed"]]}
```

Use the type and product at the cutoff. Show original types and transfers separately
if they change the conclusion. Map each revision to open, active, waiting, closed,
duplicate or removed. Start with the creation time. Keep assignment, estimate,
kind and other completion fields on that record. Complete history replaces the
completion list. With incomplete history, use the verified completion list only.
Never infer previous states from current labels.

Check the age of unresolved bugs, time since last update and actual test or release
activity. Sample old waits. Distinguish stale statuses from confirmed test delays.
Check repeats, linked defects, duplicate reasons and support links in fields, links
and descriptions. Honour source exclusions. Report distinct support cases and
distinct confirmed customer defects separately. Require corroboration for a repeat.
Keep identifiers and text out of the report. A repair, a reopening and a new
customer incident measure different things.

### Code and documentation

For each merged request add `product`, `tickets` (a list of linked IDs) and
the booleans `approvedByOther`, `bot`, `sync`, `revised`, `docs` and `testsChanged`
where known. Use null for missing evidence. Use null for `openedAt` if the source
cannot verify the opening time. Record why. Never invent a duration.
Check both directions of ticket links. Count documentation-only changes separately.
Check publication, accuracy and support feedback independently of file changes.

Add `changes` to code.json for a separate view of commits with one parent on default branches.
Use `{"id":"repo-abc","at":"2026-10-02T09:00:00Z","product":"Mail","kind":"customer"}`.
Classify by purpose as customer, shared, internal or other. Reconcile direct pushes,
merge targets and all visible branches by repository and commit ID. Show missing
branches and copies. Keep these counts separate from the line count.

### Tests, builds and production

Add `tests` and `builds` to delivery.json. These sections can exist without
deployment records. Use one row per completed automated test session or build attempt.

```json
{"id":"suite-44","finishedAt":"2026-10-03T14:00:00Z","product":"Mail","stage":"review","executions":120,"passed":118}
```

For a build, use id, finishedAt, product and outcome (success, failed, cancelled or other).
Use before for tests before request creation, review from creation to merge and after
for tests after merge. Match the commit and times. Use unknown if the evidence only
says before review or gives a job name. Count repeat executions.
Leave unknown test totals null. Show distinct test cases, skipped tests and actual
line coverage only when available. Separate manual plans from test results.
Check required gates, failures and reruns against the rules in force at the time.

Reconcile deployment history with stages, release records and the hosting service.
Use one ID per deployment attempt and target. Require `"outcome":"success"`, environment, product,
version or commit and proof of the live target. Keep failures, approvals, publication
jobs and infrastructure-only updates separate. Check release versions for repeats.
Record any differences between retained build lists and environment history.
Check hosting inventory and running state separately, with a date and scope.
A running service cannot prove that a customer used a feature.

## Explain and check

Lead with new, finished and open tickets, the two bug shares, elapsed days and
production deployments. Explain each material change and any competing explanation.
Show the sample size. For test growth, compare product shares and when tests ran.
Check later bug shares over comparable weeks. Mark short follow-up, holidays,
retention and changing scope. Do not attribute a trend to AI or infer effort,
customer outcomes or individual performance from volume.

Include the most important findings outside the tables in the summary, actions,
signals and evidence. Use clean source links in `sources[].url`. Give dates,
limits and confidence. Check every chart against the weekly CSV, every product
share against its total and every planned action against a finding. Verify the
HTML at phone and desktop widths. Print to A4 with a local renderer. Inspect
each page, table, link, legend and date. Never upload private inputs to render.
