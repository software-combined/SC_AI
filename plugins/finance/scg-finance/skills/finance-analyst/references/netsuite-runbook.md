# NetSuite

Start with [Finance Analyst](../SKILL.md). Treat a connection as production
and read-only unless verified otherwise. Confirm the active server, account,
role and permitted entity before relying on a result. Use the host's NetSuite
instructions. The names below describe Oracle's standard tools. Discover
the available tools, schemas and limits each session.

## Choose the source

1. Use `ns_listAllReports`, select the title and inspect its flags before
   `ns_runReport`. Search the catalogue by title. Resolve IDs in this account.
   Use Profit and Loss, Balance Sheet, Cash Flow Statement, Trial Balance,
   Budget vs. Actual or the relevant ageing report. Names vary by book.
2. For operational detail, check `ns_listSavedSearches` then
   `ns_runSavedSearch`. Verify the search definition, audience, filters,
   refresh, totals and column titles. A search may use a script ID.
3. For a specific record check `ns_getRecordTypeMetadata` before `ns_getRecord`.
   Retrieve only the fields needed for the check.
4. If those paths cannot answer and the user authorises a custom query,
   follow the [SuiteQL checks](netsuite-suiteql-patterns.md). Use this path
   only for supporting evidence. Keep financial statements report-based.

Use interactive selectors only with the user present and when a required
parameter is unclear. If only apps appear, check deferred tools. Permissions,
a missing SuiteApp or an expired connection can limit the session. Never
diagnose the cause from the tool list alone. Use an approved report export
if a required read is unavailable.

## Set report parameters

Pass IDs in the type required by the current schema, typically JSON numbers.
Only use supported filters. Check the returned header and totals against
the request. A tool that silently drops a filter changes the question.

| Decision | Check |
| --- | --- |
| Entity | If `has_subsidiary_filter`, resolve `subsidiaryId` with `ns_getSubsidiaries`. For the group select the actual parent entry labelled consolidated and check `supports_consolidation`. Never infer an ID by negation or sum child statements. |
| Dates | Use `dateTo` for an as-of report and both `dateFrom` and `dateTo` for a range. Check `as_of_format`. Pass ISO dates where supported. Use `range` only for supported column grouping. |
| Book | Resolve `book` and, for a comparison, `book2` from `ns_getAccountingBooks` when supported. Check the book actually returned, including when the tool defaults to primary. |
| Basis | Inspect cash basis, nexus, accounting context and period-end capability flags. Resolve applicable values from `ns_getNexusIds` and `ns_getAccountingContexts`. Confirm `taxCashBasisMode`, `nexusId`, `accountingContext` and `periodEndTransactionReportMode` against the schema. |
| Budget | Verify the loaded category, version, entity, period and visibility. An empty result may mean the role cannot see the budget. |

[Oracle report tools](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/article_0905122640.html)
can ignore Report by Period. Verify the subsidiary fiscal calendar, boundaries,
adjustment periods and treatment of transactions dated outside their posting
period. Matching dates alone cannot prove a period tie. Use a period-based
report export for any affected comparison. To quantify timing, check posted
lines in both directions. Include prior or later dates posted in the month
and exclude dates in the month posted elsewhere. Confirm signs and currency.

For the last closed month use an approved close report or complete period
list. If IDs are unknown, use [period discovery](netsuite-suiteql-patterns.md)
only with authorisation. Verify the latest regular posting month by end date
with explicit closed status. Never infer closure from a lock, activity or
report delivery. Leave it unverified if the evidence is incomplete.

## Avoid false comparisons

- Select the named subtotal and actuals column. Ignore unlabelled totals.
  Check signs against a known account and recalculate the subtotals. Never
  sum parent and child rows together. Treat null segment values as unknown.
- Check the reporting currency against the entity or consolidated parent
  and report settings. If a symbol conflicts or filters are missing, show any numerical
  comparison as provisional. Obtain the native export before declaring a tie.
  Never convert on a symbol alone.
- Gross invoice totals can include tax and use document currency. Distinguish
  transaction, subsidiary book and consolidated reporting amounts. Apply
  group thresholds only to a supported group basis.
- Check completeness against the report total. Retain returned page count,
  row count and total results where available. Keep calls sequential. Default
  to at most 20 reads per request and 10 SuiteQL pages within that limit.
  Count discovery and retries. Respect tighter limits. At a limit, state the
  uncovered scope and request a narrower extract or authorised extension.
- Retry a safe read once with backoff only on a rate limit or transient
  gateway failure. Correct invalid parameters first. Stop the affected
  path on unknown, access or metadata errors. Share no raw error payloads.

## Changes

Apply all [write controls](../SKILL.md). Confirm metadata and current state
immediately before any separately authorised operation. Check a stable business
key first. For a create use a unique `externalId` when supported. For updates
reread the record and preserve unrelated fields. Compare every intended field
on readback. A timeout never authorises a second create or a new key.

Never invoke a NetSuite delete tool. Flag its presence and refer deletion
requests to the authorised process.

Journals, payments, bank details, reclassifications, accruals, approval
transitions, period changes and bulk edits require a separate
instruction and the organisation's controls. Keep them in draft during analysis.
