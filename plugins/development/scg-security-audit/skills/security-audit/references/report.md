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
- **What we checked.** Give every area one of the results below. Say what you
  saw. Start with the worst issue, such as “High · Issue 1.” For a gap, say what
  you tried, what is missing and who can help.

| Result | Meaning |
| --- | --- |
| Checked | You read the code or live settings that control this area. In a large product, search all of it and read the parts that matter. A policy, ticket, setup file or sign-in is not enough. |
| Partly checked | You read some of it, or only the plan for it. |
| Not checked | You could not read it, or did not get to it. |
| Not applicable | The product does not have it. |

A step is Checked only when all its areas are Checked or Not applicable.
Otherwise add the count: “Partly checked · 6 of 9 areas fully checked”. Do not
count areas that are not applicable. Keep all the headings, areas, table columns
and labels. The rest can change to suit the audit.

## Check the facts

The fact checker uses the [checklist](checks.md) and the same read-only access.
It replies with corrections.

1. Open the evidence for every issue. Try to prove the issue wrong. Look for a
   control that already stops it. Check the numbers, rating and owner.
2. Open the code or settings behind every “Checked”. Use the checklist to look
   for serious problems that the report missed. Start with customer data, admin
   actions and anything open to the internet. Check that every gap says the
   right thing.
3. Read only the top part. Say what is wrong, what to do first and who does it.
   If that is hard, say what to cut.
4. List long sentences, unexplained terms and repeated points. Suggest simpler
   words. Point out any secret, personal detail or account number.

Then correct the report. Remove what is wrong. Change what is not proven to
“Likely”. If you still disagree, say so in the issue. Mark the fact check “Done”
only when the checker saw the evidence behind every issue and every “Checked”.
Otherwise write “Partly checked · ” and the part it did not see.
