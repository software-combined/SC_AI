# Review the interface

Use the code map and `measure.json` to identify screens in the audit unit.
Check for native screens in the map even when the measured file count is zero.
For a whole repository, include a user-facing site it builds and publishes,
including a documentation site. A stylesheet alone does not establish a screen.
For a library-only unit, exclude separately shipped sites and record that scope.
Use the flow the user named, or choose one representative flow and cover its
screens and available states. Record the flow, the states and any exclusions.

## Check the design rules

Read the applicable guides from the audited commit. Use routes in
`AGENTS.md` as evidence of where the project keeps its screen rules. Look for
`DESIGN.md`, `UI-UX.md`, `UX.md`, `UI.md` or equivalent guides. Use the rules
that describe how the screens in scope look and work. Record the guides you
used and any missing or conflicting guidance that affects the flow.

## Get evidence for the flow

Read source and guides from Git. Look for a preview or capture for the audited
commit in the code host's preview records, pull request links or tracked
design evidence. Record which sources you checked. Verify the built commit
from the deployment record, job output or artifact metadata. A PR head and
the merge commit used for its build can differ.

Use an authorised, running preview only when you can verify both its commit
and its isolation from live services and data. Check the preview configuration
or ask the environment owner for evidence of isolated services and synthetic
data. Keep interactions read-only in a disposable session without live
credentials. If either proof is missing, use the source and any captures tied
to the audited commit. A capture shows
the states it records. Use a runtime to verify keyboard, screen reader and
motion behaviour. Record checks that require project commands, writes or
unavailable runtime evidence in `notChecked`.

## Review checklist

1. **Flow and wording.** Find the start of the task and its next action.
   Check loading, empty, error, retry and success states where the flow has
   them. Labels must tell people what an action does or what a value means.
2. **Layout and text.** Check reading order, grouping, clipping and overlap.
   In a preview, use a narrow viewport and zoom or increase the system text
   size. Check whether long labels and values remain readable and controls
   remain reachable. Inspect both themes when the flow supports them.
3. **Input and focus.** Check keyboard order, visible focus, keyboard access
   to controls and focus return when an overlay closes. Check whether touch
   targets have enough space and whether gestures have a usable alternative.
4. **Assistive technology.** Check that controls expose names, roles and
   states and that errors and important updates are announced. Inspect the
   semantics in source. Verify what a screen reader announces in a preview
   only when the relevant assistive technology is available.
5. **Visual cues and motion.** Check shared styles and consistent control
   states. Check that text, shape or icons convey essential meaning alongside colour. For
   web text, check rendered contrast against 4.5:1 for normal text and 3:1
   for large text under [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/#contrast-minimum).
   Verify that the flow remains usable with reduced motion enabled.

## Rank by impact

- **High** when the problem blocks the task, hides essential information
  from users, or can lead them to act on the wrong state.
- **Medium** when the task remains possible but users face a meaningful
  obstacle, an unclear next action or repeated friction.
- **Low** when the problem is an isolated inconsistency with little effect
  on task completion.

## Report what you verified

Rank findings by user impact and group repeated symptoms by cause. Cite the
design rule and the screen source, with file and line where available. For a
usability issue without a written rule, cite the observed evidence and explain
the impact. Name the precise screen and state for rendered findings. Give one
practical fix for each finding.

Write an `interfaceReview` object in `results.json` when you inspected screens.
In `coverage`, name the source, capture or runtime checks you completed. Give
the reason for each unchecked item in `notChecked`. State whether preview
records were inaccessible, had no match or did not establish isolation. Use
the framework descriptors to score question 2.4.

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
