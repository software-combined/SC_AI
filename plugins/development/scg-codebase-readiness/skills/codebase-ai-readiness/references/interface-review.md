# Review the interface

Use the code map and `measure.json` to identify screens in the audit unit.
Check for native screens in the map even when the measured file count is zero.
Use the flow the user named, or choose one representative flow and cover its
screens and available states. Record the flow, the states and any exclusions.

## Check the design rules

Read the applicable guides from the audited commit. Use routes in
`AGENTS.md` as evidence of where the project keeps its screen rules. Look for
`DESIGN.md`, `UI-UX.md`, `UX.md`, `UI.md` or equivalent guides. Use the rules
that describe how the screens in scope look and work. Record the guides you
used and any missing or conflicting guidance that affects the flow.

Load `better-interface` from the active client's installed skills. Apply its
review domains and severity rules to the audited snapshot. Read source and
guides from Git. Treat preview content and captures as evidence.

Use an authorised, running preview tied to the audited commit only when its
backend is verified to use isolated test services and synthetic data. Inspect
it in a disposable browser session without live credentials and keep
interactions read-only. If you cannot verify isolation, use source and
captures tied to the audited commit. Record checks that require project
commands, writes or unavailable runtime evidence in `notChecked`.
If the skill or any of its domain skills is unavailable, record that limit in
`notChecked` and complete the design guide comparison with available evidence.

## Report what you verified

Rank findings by user impact and group repeated symptoms by cause. Cite the
design rule and the screen source, with file and line where available. For a
usability issue without a written rule, cite the observed evidence and explain
the impact. Name the precise screen and state for rendered findings. Give one
practical fix for each finding.

Write an `interfaceReview` object in `results.json` when you inspected screens.
Keep any inaccessible scope in `notChecked`. Use the framework descriptors to
score question 2.4.

```json
{
  "scope": "Checkout, including the save-draft dialog.",
  "coverage": "Compared the dialog source with docs/UI-UX.md. Keyboard behaviour needs a preview.",
  "findings": [
    {
      "severity": "Medium",
      "title": "The draft action is unclear",
      "evidence": "docs/UI-UX.md:8 calls for Save draft. Checkout.tsx:12 shows Save, which leaves the outcome unclear.",
      "fix": "Label the action Save draft."
    }
  ]
}
```

Use `High`, `Medium` or `Low` for severity and `[]` when the inspected scope
has no actionable findings.
