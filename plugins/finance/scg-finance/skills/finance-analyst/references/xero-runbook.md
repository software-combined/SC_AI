# Xero

Start with [Finance Analyst](../SKILL.md). Check the current tool list and
parameters. The examples below describe a hosted Xero connector. Other
servers may expose different names, filters, permissions and time coverage.

## Identify the ledger

- Use `get_connected_organisations` and `get_organisation_info` as needed.
  Confirm which organisation the next call will actually use. Check demo
  status, base currency, timezone and access. If the target is ambiguous,
  stop that read until the organisation is confirmed. Currency is not identity.
- For fiscal reporting check `get_organisation_financial_year` or the entity's
  year-end setting. Check reporting and year-end locks, outstanding entries
  and review status. A covered lock date alone cannot make a result final.
- Treat each organisation as a separate ledger. To combine, align policies,
  dates and currencies. Label any sum before eliminations accordingly.
  Use an approved consolidation for group figures.

## Choose the read

| Question | First choice | Check |
| --- | --- | --- |
| Profit and loss | `get_profit_and_loss` | Set start and end dates and comparison dates explicitly. Confirm cash or accrual basis, tracking filters and omitted zero rows. |
| Position and cash | `get_financial_position`, `get_cash_position` | Check the actual as-of date. A current snapshot cannot answer a historical question. Obtain the dated report when needed. Verify spendable funds at the bank. |
| Collections or suppliers | `get_aged_receivables`, `get_aged_payables` | Confirm cutoff, due-date basis and credit treatment. Reconcile to the ledger at the same cutoff. |
| Document detail | `get_invoices`, `get_bills` | Use issue dates for documents and due dates for payment timing. Resolve ambiguous names with `get_contacts`. Limit fields and omit contact data. |
| Customer concentration | `get_top_customers_by_revenue` | Check the time range, what counts as revenue and whether a complete denominator exists. |

## Check what the tool returned

- Compare `last_refreshed`, report dates and `accounting_basis` across sources.
  Analytics can lag live documents. Refresh or obtain a common dated export
  and reconcile intervening postings. A similar number does not establish a
  tie. Include a safe provider link when useful.
- Verify tracking coverage, including unassigned rows. Separate net, tax,
  gross and outstanding amounts. Check document currency versus report
  currency. Issue date alone cannot establish earned revenue. Exclude draft,
  submitted, voided and deleted items from posted balances. Keep repeating
  templates separate. Check reversals and allocations at the reporting date.
- For lists follow `page` through `total_page_count` and compare returned
  counts and unique keys with `total_item_count` when available. Check for
  changes while paging. If a trial balance, budget, bank report or journal
  detail is missing, request the specific export. Never infer a statement
  from invoice lists.
- Default to at most 20 sequential reads including retries unless authorised
  to expand. Respect tighter limits. Retry a safe read once after backoff
  for a rate limit or transient gateway error only. Flag incomplete coverage.

## Authority

Use the hosted read-only route for analysis. On servers with write tools
apply every [write control](../SKILL.md). Verify the organisation again
before any authorised change. Keep payments, bank reconciliation actions,
manual postings, lock changes and bulk edits outside routine analysis.
