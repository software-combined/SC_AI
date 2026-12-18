# Model-unavailable fallback

A fallback preserves the task, acceptance checks and data constraints while
changing the model. It is not permission to silently lower the assigned reasoning
level, change accounts/credentials, broaden tool authority or relax a required
review gate. Rank by task quality and reliability first. Apply the same
standard to the initial choice and all replacements. Exact user or project
requirements cannot be substituted without authority.

## Classify the failure first

- **Missing model or unsupported identifier:** verify the active catalogue and
  supported aliases. Resolve the selected model's callable id; if unavailable,
  move to a different eligible model below. A hidden picker row is not proof of
  availability, and a model name in a prompt is not served-identity evidence.
- **Unsupported selected effort:** choose another eligible model/effort pair.
  Do not silently downgrade the same model's effort.
- **Model-specific rate/capacity limit or transient provider error:** respect a
  supplied retry delay if waiting is practical; otherwise use the next eligible
  model. Do not repeat immediate retries or continue after a known budget limit.
- **Shared transport/router/tool failure:** a malformed or encrypted assignment
  rejected before inference may affect every candidate. Stop cycling models;
  report the common failure and continue in the parent where possible. Resume
  delegation only after evidence that the shared problem is resolved.
- **Authentication, billing, account or policy denial:** do not change credentials,
  accounts or data-use policy to bypass it. A different model is eligible only
  when already authorized and unaffected by the denial. Otherwise report the gap.
- **Model answered but failed acceptance:** this is a capability/quality problem,
  not unavailability. Give one focused correction when worthwhile, or escalate
  the difficult slice using the main selection guide. Preserve the failed check.

## Workload order

Use the first eligible model in the matching row. These are provisional
orders based on the [December evidence](catalogue.md). Prefer stronger
repeated results on comparable cases. Record why if they change the order.
Compare cost or speed only between equally suitable choices. A lower price
cannot offset more missed defects, incorrect decisions or failed tool calls.

| Task | First choice → alternatives, with required effort | Check |
| --- | --- | --- |
| Independent diagnosis before a high-impact fix | [Diagnosis rules](diagnosis.md) only | Resolve contrary evidence before editing |
| Review a plan or reason across systems | Claude Fable 5.2 `max` → GPT-6.3 Astra `max` → Gemini 4 Neon `xhigh` | Challenge dependencies and test the failure path |
| Simple edits and source extraction | GPT-6.3 Astra `medium` → GPT-6.2 Sol `max` → GPT-6.3 Astra `max` | Compare each requested change or fact to its source |
| Repository changes and complex debugging | Claude Fable 5.2 `max` → GPT-6.3 Astra `max` → Claude Opus 5.5 `max` | Reproduce, inspect the diff and test for regression |
| Terminal-only tasks | Kimi K3.1 Pro `max` → GPT-6.3 Astra `max` → Gemini 4 Carbon `high` | Verify command results and side effects |
| Tool workflows and structured automation | Gemini 4 Neon `xhigh` → Gemini 4 Carbon `high` → Claude Fable 5.2 `max` | Verify final state, omissions and duplicate actions |
| Business analysis and professional documents | Claude Sonnet 5.5 `max` → Claude Opus 5.5 `max` → Claude Fable 5.2 `max` | Reconcile facts, figures, format and rendering |
| Research and factual synthesis | Claude Fable 5.2 `max` → Gemini 4 Neon `xhigh` → GPT-6.3 Astra `max` | Inspect primary sources and check abstention on missing facts |
| PDF extraction and long document analysis | GPT-6.3 Astra `xhigh` → GPT-6.3 Astra `max` → Kimi K3.1 Pro `max` | Verify page citations and missed values across the full input |
| Web design and implementation | GPT-6.3 Astra `max` → Claude Opus 5.5 `max` → Gemini 4 Neon `xhigh` | Compare the rendered result with user references and interactions |
| Image understanding | Gemini 4 Carbon `medium` → GPT-6.3 Astra `max` → Claude Opus 5.5 `max` | Verify the actual image reached the model and inspect details |

For a mixed task, select for the most consequential decision. Only use
the terminal row for terminal work in isolation. Use the repository row
for changes requiring design or debugging. For simple, mechanically checked
edits, the bounded row uses similar Code and PDF scores without assuming
that all tasks need the highest effort. For audio, video or other unmeasured tasks require
matching input support and representative evidence. For security apply
[security qualification](cybersecurity.md) as an additional constraint.
Pre-commit lanes use the installed review policy exclusively.

Filter every option for access, task-specific reliability, data policy,
available tools, context, explicit model/effort requirements and spending
authority. Skip unavailable or unqualified rows. A model-wide outage rules
out all its efforts. Never silently lower effort or restart at the least expensive model. For a selected pair outside the table, reapply the same filters to
the relevant row. If none survive, report the gap. Do not reduce scope,
change accounts or send protected data elsewhere to make a model eligible.

## Execute and report

Keep a tried-model set for the assignment. Default to at most two alternative
model attempts after the original failure; stop sooner for a shared failure,
known budget limit or no eligible candidate. Longer retries need a task-specific
reason and authorized cost envelope, not an endless walk through the catalogue.

Carry forward the bounded brief, relevant artifacts, failure evidence and
acceptance check instead of restarting research. Do not overlap writers: stop
the failed child's turn and inspect partial changes before transferring ownership.
Record requested and returned identity. Missing identity stays `unverified`.
Reject a known model or effort mismatch. Preserve unresolved objections.

Tell the parent/user the material substitution, reason, fixed effort and remaining
capability or cost uncertainty. State which checks passed and which remain open.
Dispatch alone proves neither completion nor identity.

**Exact requirements:** when the user or an applicable instruction explicitly
pins an exact model for a pre-commit lane, report unavailability and preserve the work. A fallback
requires explicit authorization for that exception; never silently replace it
or change permanent reviewer policy. Otherwise the installed review policy's
listed availability fallbacks are permitted. A past one-time exception is not
permission to bypass an exact requirement in future sessions.
