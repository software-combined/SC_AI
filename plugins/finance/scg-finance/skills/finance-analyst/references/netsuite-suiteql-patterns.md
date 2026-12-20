# NetSuite checks with SuiteQL

Use the [NetSuite runbook](netsuite-runbook.md) first. These read-only examples
explain movements. Use the report engine for statement and consolidated amounts.

## Before a query

- Follow the active connector's confirmation, metadata and row limits. Inspect
  `ns_getSuiteQLMetadata` for each table. Confirm fields, joins, accessible entities,
  book, currency, sign and period. If a required check fails, use an approved
  search or export. Never bypass a denied read.
- Use verified numeric identifiers for ID placeholders. Get subsidiaries
  from `ns_getSubsidiaries`. Include inactive entities with relevant history.
  Keep posting periods distinct from document dates. Use explicit date masks,
  such as `TO_DATE('2026-07-01', 'YYYY-MM-DD')`, for date-based work.
- Keep the query small. If a row cap is required, apply it **outside** the
  grouped and ordered result. A cap on input rows corrupts sums. If a cap
  could hide groups, narrow by complete periods or report partial coverage.

## Find the last closed month

Check the book and fiscal calendar first. For a single verified calendar,
list regular posting months through the cutoff. Confirm the date mask and
substitute the cutoff. For per-book closing check the book's status separately.

```sql
SELECT p.id, p.startdate, p.enddate, p.closed, p.alllocked, p.arlocked, p.aplocked
FROM (
    SELECT id, startdate, enddate, closed, alllocked, arlocked, aplocked
    FROM accountingperiod
    WHERE isposting = 'T' AND isquarter = 'F' AND isyear = 'F'
      AND isadjust = 'F' AND enddate <= TO_DATE('<AS_OF>', 'YYYY-MM-DD')
    ORDER BY enddate DESC, id
) p
WHERE ROWNUM <= 1000
ORDER BY p.enddate DESC, p.id
```

Require complete coverage from the cutoff back to a closed month. At the
cap, narrow by date and repeat. Stop on a gap, duplicate month or unknown
status. In end-date order take the first `closed = 'T'` and verify its
record. Locks alone do not count. IDs and dates of closure can be out of
sequence. Current status cannot prove status when a report was issued.
Check relevant adjustments separately when reconciling amounts.

For pending work, use the approval queue and unposted search for the same
entity and cutoff. Separate transactions that can hit the ledger from quotes,
orders and voids. Deduplicate by transaction before reporting counts and
amounts by currency. A pending approval can also be in the unposted list.

## Explain a variance

Use one set of posted movements for actuals against budget or prior periods.
This example assumes signed accounting amounts for one book and subsidiary.
Verify those assumptions first. Never filter all posted activity on approval
status. Some posted types have no approval workflow.

```sql
SELECT g.postingperiod, g.account, g.line_count, g.valued_lines, g.movement
FROM (
    SELECT t.postingperiod, tal.account, COUNT(*) AS line_count,
           COUNT(tal.amount) AS valued_lines, SUM(tal.amount) AS movement
    FROM transaction t
    JOIN transactionline tl ON tl.transaction = t.id
    JOIN transactionaccountingline tal
      ON tal.transaction = tl.transaction AND tal.transactionline = tl.id
    WHERE t.posting = 'T' AND tal.posting = 'T'
      AND t.postingperiod IN (<PERIOD_IDS>)
      AND tl.subsidiary = <SUBSIDIARY_ID>
      AND tal.accountingbook = <BOOK_ID>
    GROUP BY t.postingperiod, tal.account
    ORDER BY t.postingperiod, tal.account
) g
WHERE ROWNUM <= 1000
ORDER BY g.postingperiod, g.account
```

1. Check both line counts agree per group. Hold any missing amount or unmapped
   account. Tie each period to its general ledger movement by account.
   Check a debit and a credit against the report before converting signs.
   Movements alone cannot give closing balance sheet positions.
2. Get the approved budget version and category separately. Align entity,
   book, period, currency and dimensions. Aggregate each side to one row
   per comparison key **before** joining. Include keys present on either side.
3. Fill absent actual activity with zero only for a complete, reconciled
   population. Preserve missing budgets as unknown. An explicit zero budget
   supports an amount variance only. Show matched coverage, excluded amounts
   and any untied difference. A prior comparison cannot stand in for a budget.

For intercompany positions use reciprocal detail and the group's elimination
report. An account name search can find candidates. It cannot establish
completeness. Match as in [close and controls](period-close-and-controls.md).

See Oracle's [transaction join guidance](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_1548805090.html).
