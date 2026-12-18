# Choose models for a project roster

Choose owners and workers for the decisions entrusted to them. Use the
[workload order](fallbacks.md#workload-order) for first choices and replacements.
The [catalogue](catalogue.md) owns versioned evidence and limitations.

## Select the owner and its workers

1. Start from the project's outcome, disciplines, phases and actual write areas.
   Reuse existing owners. Combine compatible duties on a small project; leave
   later roles planned until their work is ready. Do not create agents to fill
   this table or create a second owner for the same files.
2. Identify what the owner must judge: ambiguity, visual quality, source truth,
   implementation, independent evidence, or safe live operation. Separate that
   judgement from extraction, formatting, test execution and other bounded work.
3. Check required tools, input modalities, usable context, data terms and exact
   model/effort access. A text-only model cannot lead screenshot-based design
   review. A benchmark's million-token window does not enlarge the active route.
4. Prioritise accuracy and reliable completion for each decision. Only use
   price or speed to break a quality tie. Apply the same rule to bounded
   work and replacements. Honour exact requirements and review gates.
5. Give each owner one representative useful assignment. Verify the returned
   artifact, evidence and side effects before extending its scope. This is a
   smoke test, not a success-rate estimate. Paid comparative trials require the
   existing spending authority; do not invent a budget.

## Starting roster by responsibility

| Responsibility | Workload to use | Representative check |
| --- | --- | --- |
| Project manager | Plan review | Catch a missing prerequisite across teams and preserve ownership |
| Product | Plan review | Reconcile competing needs against acceptance criteria |
| UX/UI | Web design | Compare two viewport sizes against approved references |
| Engineering | Repository changes | Reproduce a failure and verify a regression check |
| QA and verification | Repository changes or tool workflows | Detect a seeded fault and accept a clean control independently |
| Release and operations | Tool workflows | Verify the target, recovery and final state in isolation |
| Data and integrations | Tool workflows | Reconcile inputs, timeouts, retries and duplicates |
| Research and analysis | Factual synthesis | Find contradictions and abstain on missing evidence |
| Content and documentation | Professional documents | Trace claims and inspect the rendered output |
| Domain specialist | Domain rules and matched evidence | Separate technical findings from reserved human decisions |

For high-impact fixes, use the [independent diagnosis rules](diagnosis.md).
A persistent owner cannot review its own diagnosis. Give a separate reviewer
a fresh context and the necessary evidence only.

Architecture normally stays with Engineering. CI investigation can be temporary
work under Engineering or Release. A product review, visual review, independent
QA result, deployed result and human acceptance are different evidence.
Required pre-commit lanes keep their installed model/effort policy; this table
does not assign or replace those reviewers.

## UX/UI: qualify taste separately

Taste is the ability to choose and sustain a coherent visual direction for the
intended audience. It is not established by passing code tests, generic design
advice or the general intelligence index. Use the project's references and
human preferences to make it concrete.

The [Arena reference-based design leaderboard](https://arena.ai/leaderboard/code/webdev/reference-based-design)
on 15 December 2026 scored GPT-6.3 Astra max 1994 and Claude Opus 5.5 max
1842. These preference scores inform the shortlist. They cannot establish
usability, accessibility or a particular audience's taste.

For a useful visual qualification, give the candidate a real page brief, the
existing design system and a small set of approved references. Ask for a
rendered page and a short explanation of its concrete choices. Inspect:

- Layout and hierarchy: the intended primary action is clear at both widths.
- Typography, spacing, colour and imagery: choices form one deliberate system
  and match the audience and references.
- Interaction: the complete task flow includes loading, empty, denied and error
  states; keyboard, focus, long text and text resize still work.
- Implementation fidelity: actual screenshots match the agreed direction and
  reuse existing tokens/components. The owner can identify and repair a visible
  mismatch instead of merely describing good design.

Let the human resolve a new material taste decision when precedent does not
settle it. Record the accepted direction once. The design owner keeps visual
direction and rendered acceptance; the code owner can delegate implementation with explicit references and
rendered acceptance checks. Do not delegate a redesign implicitly.

## Compare delivery quality

Check the complete result, including worker mistakes, retries, failed tools
and owner rework. Prefer repeated outcomes under comparable conditions.
Use cost per accepted result only for otherwise equivalent choices.

Different OpenRouter endpoints may use different quantisation, providers or
privacy terms from the evaluated route. Check the selected endpoint and qualify
representative quality before treating its advertised price as the same result.
Do not silently change provider filters or retention requirements to get it.
For GPT, prefer matching subscription access when host instructions require it;
this access preference does not change the model-quality comparison.

## Record and apply the choice

Keep the selection in the existing roster, alongside the owner's write area,
phase and real chat identity. Add only what future assignments need:

```text
Role: Engineering
Model and effort: Claude Fable 5.2, max
Why: Repository evidence and comparable regression work
Worker scope: Independent reproduction on a sanitised fixture
Qualification: Candidate; representative feature and regression checks pending
Runtime setting: Desired; not yet read back
```

Replace the example with the project's actual choice and evidence. Record the
selected exact version, effort, reason, qualification result and escalation
trigger. Persistent owners and temporary workers can use different models.
Use one owner for combined roles whose model meets all of their capability
floors; do not average away the harder responsibility.

A roster edit does not change an existing chat's model or effort. When the user
also authorises changing those settings, use the host's supported controls on
the existing owner chat, then read back both fields. Preserve its identity,
history, work allocation and paused state. Distinguish desired, applied,
read-back and upstream-reported identity. If the host cannot set or verify a
field, report that exact limit; do not claim it changed or edit global defaults
to force one owner's selection.

Escalate after a named failure: a missed dependency, unsupported source claim,
failed regression, unreconciled value or unsatisfactory rendered design. Give
one focused correction when useful, then reconsider effort or the model using
matched evidence. Do not automatically lower effort after a failure. Reassess
on version, price, route or task changes.

For custom roles, apply the same method. A game-design owner needs playable
mechanics and balance evidence; an art owner needs visual judgement and tools
that can inspect its assets; an audio owner needs auditionable output. Neither
text rankings nor a role label establish those capabilities.
