# How to write and check the report

## Write for a busy manager

Follow the style of ASD-STE100 Simplified Technical English.

- Use short sentences with one idea each. Use at most 20 words in an
  instruction and 25 in any other sentence.
- Use active verbs. Say who can do what: “Any customer can open another
  customer's order”, not “Orders lack a customer check”.
- Use plain words where possible. Explain each technical term on first use.
- Use the same word for the same thing.

A manager must understand everything up to and including “Fix these first” in 30
seconds. Keep file paths, tool names and the audit process out of that part. The
[example](../assets/report-example.md) shows the length and tone.

## Rate each issue

Serious harm means lost or stolen customer data or money, or someone taking
control of a system.

| Rating | Meaning |
| --- | --- |
| Critical | Serious harm is happening, or an outsider or ordinary user could cause it now. Tell the person straight away and keep going. |
| High | Serious harm needs one more step, such as a stolen password. Or a key protection does not work: backups, alerts or a second sign-in step. Fix it within days. |
| Medium | Serious harm needs several steps, or the harm is smaller, such as a short outage or one lost file. Plan the fix. |
| Low | Little harm on its own. Fix it when convenient. |

Rate a code issue as if the code is live, unless you know that it is not. Show
doubt with the label, never with a lower rating. Use **Confirmed** when you saw
the problem and nothing stops it. Use **Likely** when the signs are strong, and
say what would confirm it. Include likely issues.

## Fill in the template

- **Fix these first.** Give up to five actions, most urgent first.
- **Issues.** Put the most serious first and number them 1, 2, 3. In a recheck,
  keep the old numbers. Write one issue per fix. Group the same problem in
  several places. Write critical and high issues in full. Give each medium or
  low issue one row under “Smaller issues”. If you found none, say what that
  covers.
- **Labels.** Use the exact rating and result words from this guide. Put “ · ”
  between a label and any other words. The page shows the labels in red, amber
  or green.
- **Owner.** Name a role, such as “Platform lead”. If you do not know, write
  “Owner to confirm”.
- **Evidence.** Give the file, line and version, or the setting and the date you
  saw it. Leave out secret values, personal details and account numbers.
- **Requested scope.** Start with `Full`. Use `Limited · <the person's instruction>`
  only for a limit they set, including a sample or a recheck of named issues.
  Show what that leaves out. A missing permission never narrows the request.

## Account for the work

Keep the template headings, columns, areas and labels. Use one row per area.
In the private working list, match each target to its applicable areas,
evidence references, results and remaining work. Reconcile that list against
the source registers and the request. Include new targets as they appear.

In **Scope inventory**, group targets once per step. Identify the group and
dated source. Include applications, repositories and versions for Step 1.
Account for environments, accounts, services and ticket sources for Step 2.
Count a target as **Reviewed** only when all its applicable checks are done.
Count it once as **Blocked** if only unavailable checks remain. Never count
it in both columns. Leave accessible work outstanding until you finish it.
Before handover, Reviewed plus Blocked must equal In scope in every row.
Omit inventory rows for a wholly excluded step. Never invent totals. If the
inventory itself is unknown, describe the missing source and return a draft.

In **Details**, identify the evidence and its reach. Give the issue number
where relevant. For each gap, say which targets remain, what you tried and
what you learned. Explain exclusions with evidence or the person's instruction.

| Result | Meaning |
| --- | --- |
| Checked | You examined the controlling code or settings for every applicable target in scope. A sign-in, policy or sample alone cannot establish full coverage. |
| Partly checked | You saw only some of the evidence or only the plan. |
| Not checked | You saw none of the necessary evidence. |
| Not applicable | Evidence shows the feature or system is absent. |
| Outside scope | The person explicitly excluded this area. |

Use **Remaining work** as follows.

- `To do` means accessible work remains. Finish it, including after a worker
  stops early. Effort, elapsed time and representative examples are never blockers.
- `Blocked · <specific reason> · <owner and next check>` applies only after
  permitted alternatives run out. Respect safety limits and owner restrictions.
  Use this for each remaining Partly checked or Not checked area.
- `None` applies to Checked, Not applicable and Outside scope.

Count only Checked areas in the numerator. Exclude Not applicable and Outside
scope from the denominator. A finding can remain open in a fully checked area.

## Check the facts and coverage

The independent reviewer uses the [checklist](checks.md) and the same read-only
limits. Return corrections and two separate decisions.

1. Open the evidence for every issue. Try to prove the issue wrong. Look for a
   control that already stops it. Check the numbers, rating and owner.
2. Check the evidence behind every “Checked”. Independently compare the request
   and source registers with the working list, inventory, exclusions and totals.
   Match each applicable row to its worker's return or the lead's documented
   fallback. Return any missing evidence to the lead.
   Challenge each partial, unchecked or excluded area. Look for omitted targets,
   unused authorised sources and samples presented as full coverage. If a step
   has zero fully checked areas, explain why each gap is unavoidable or send
   the accessible work back to the lead.
3. Read only the top part. Say what is wrong, what to do first and who does it.
   If that is hard, say what to cut.
4. List long sentences, unexplained terms and repeated points. Suggest simpler
   words. Point out any secret, personal detail or account number.

Correct errors and explain any remaining uncertainty. Mark **Fact check**
`Done` only after the reviewer verifies the evidence for all findings and
Checked areas. Mark **Coverage review** `Done · <what the reviewer reconciled>`
only after the reviewer accounts for every target, exclusion and blocker.
Otherwise use `Not done` and describe what remains. Reopen both decisions
when evidence, scope or conclusions change.

## Hand over the report

Run the report script with `--final` after the reviews and after any correction.
The script checks the declarations. Only the reviewer can verify their truth.

- Exit 1 means **Draft**. Correct the stated problem, finish accessible work
  and run the check again. Never treat a saved page as proof of completion.
- Exit 3 means **Partial audit**. Return the findings with the verified
  blockers, owners and next checks. Keep the full request open.
- Exit 0 means **Full audit** or **Limited review**. Use the exact status
  shown. A limited review covers only the person's narrower request.
- If the script cannot run or save the page, return the Markdown as **Draft**.

Use the same status in the reply, report summary and any export. If asked to
send the report when complete, a draft or partial result does not qualify.
Follow the privacy and handover instructions in the skill.
