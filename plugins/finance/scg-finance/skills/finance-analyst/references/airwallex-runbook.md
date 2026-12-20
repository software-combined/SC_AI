# Airwallex

**Read-only, including when asked to make a change.** Refer beneficiary,
payment, card, billing and other changes to the authorised approval process.
Never use a write to test access. Apply [Finance Analyst](../SKILL.md).

Verify account, legal entity, environment, role and tool schema. Assume
production until verified. Use safe account metadata. Avoid personal details,
bank numbers, routing data and card information. Keep any logged rationale
short and free of sensitive data.

## Match the evidence to the question

| Question | Read | What to reconcile |
| --- | --- | --- |
| Funds | `get_account_balances` | Available and total separately by currency, legal entity and account type. Exclude pending, reserved or unavailable funds from spending capacity. Check cash, yield and credit separately. |
| Cash movement | `list_balance_history` | Opening plus signed movements to closing for the same currency, account and instant. A current balance cannot prove a historical close. |
| Bills and payouts | `list_spend_bills`, `retrieve_spend_bill`, `list_transfers` | Match the commitment, funding, transfer, actual debit, fee, return and ledger entry. Avoid counting one obligation twice. Distinguish paid from received. |
| Card spend | `list_spend_card_expenses` or `list_issuing_transactions` | Match authorisations to settled amounts, reversals, refunds and posted expenses. Separate outstanding holds. |
| Billing | `list_billing_invoices`, `list_billing_transactions`, `list_refunds` | Check finalisation, partial payments, voids and refunds. Reconcile earned revenue separately. |
| Currency conversion | `list_fx_conversions` and amendments | Use executed rates, amounts and settlement state. Keep indicative quotes from `get_fx_rate` separate. |

A sync flag describes the integration's last known state. A failed sync
may coexist with a ledger entry. A success may be followed by a reversal.
Match the destination document, reference, dates, currency and amount before
concluding anything is missing or proposing a correction. For uncertain
outcomes hold the item, check both systems and never replay blindly.

For foreign exchange cost hold one side of the trade constant. For the same
amount received, compare actual source currency paid with the source amount
at a contemporaneous midpoint. Divide the receipt by a rate quoted as
destination units per source unit. Multiply for the inverse quote. Show fees
once, identify the comparison currency and keep this estimate separate from
booked gains and losses.

## Cover the window

- Check the live schema. Historical connector limits were seven days for
  balance history and 30 days for transfers. Use consecutive windows with
  explicit timezone and verified inclusive or exclusive boundaries.
- Follow all relevant cursors (often `page_after` passed as `page`) or
  `page_num` and `has_more`. Check stable keys for gaps and duplicates.
  Filter statuses may differ from returned values. Check a permitted
  unfiltered slice before interpreting an unexpected empty page.
- Default to 20 reads including paging and retries unless authorised to
  expand. Respect tighter limits. On a rate limit wait and retry a safe
  read once. Correct a window error before a new read. Never retry denied
  access. If coverage is incomplete, identify the missing interval or pages.
