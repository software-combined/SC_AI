# Other finance systems

Use this checklist for a source without its own guide. Stay read-only.
If asked to add a guide, document the verified answers, link it from
[Finance Analyst](../SKILL.md) and keep organisation-specific facts out.

1. **Purpose.** Identify what this source can prove. A bank can confirm a
   settlement. A ledger shows how it was recorded. A contract sets terms.
2. **Access.** Confirm the connector, environment, account, role and entity
   using the least sensitive supported read. Treat an unknown environment
   as production. Stop affected reads if the target or access is unclear.
3. **Scope.** Map the question to an accepted report, then to supporting
   detail. Verify only the relevant calendar, book, consolidation, currency,
   basis, dimensions, status and cutoff. Check the returned filters.
4. **Coverage.** Check tool visibility, refresh lag, limits, paging,
   duplication, signs, taxes, reversals and omissions. Reconcile counts and
   totals independently. Preserve missing values as unknown.
5. **Failure.** Follow the provider's limits. Retry only safe, transient
   reads. Identify the specific period, column, permission or export needed
   when a check fails. Continue the supported part of the answer.
6. **Privacy.** Request the fewest fields possible. Use aggregate amounts
   and safe references. Exclude personal and payment details from notes.

If the provider supports changes, document the narrower provider rules
alongside the common approval, duplicate, readback and recovery checks.
Provider capabilities alone never grant authority.
