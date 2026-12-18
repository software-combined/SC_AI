# Independent diagnosis before a high-impact fix

A wrong diagnosis is high-impact if it could materially affect availability,
security, financial accuracy, data integrity, shared infrastructure or multiple
users. After reproducing or documenting the symptoms, and **before implementing
the fix**, require one independent, read-only review in a fresh context.
Incident procedures take precedence. Never delay authorised emergency containment.

## Select the reviewer

1. Apply exact user and project requirements, [security qualification](cybersecurity.md)
   and other specialist constraints first. Preserve data boundaries, permitted
   tools, context and approved spend. An exact requirement has no automatic substitute.
   Respect spending limits and confirm paid costs before dispatch.
2. Prefer a reviewer with repeated, independently checked results on comparable
   diagnoses. Check missed causes, invented objections, unsupported certainty
   and whether the proposed check actually separates competing explanations.
3. Without stronger local evidence, use the following provisional order.
   Never select on price before quality and reliability.

| Main uncertainty | First reviewer | Independent fallback |
| --- | --- | --- |
| Runtime symptoms, timelines, logs, configuration or traces | GPT-6.3 Astra `max` | Claude Fable 5.2 `max` |
| Code paths, interacting services, faulty assumptions or mixed evidence | Claude Fable 5.2 `max` | GPT-6.3 Astra `max` |

Astra has stronger Terminal-Bench 4.1 evidence in this pair. Fable leads
on Arena Agent Code and narrowly on FrontierCode. Neither has a matched
[ITBench-AA](https://artificialanalysis.ai/evaluations/itbench-aa) result in
the [snapshot](catalogue.md). That benchmark tests direct Kubernetes diagnosis.
It does not measure critique of another agent's explanation. These starting
choices do not confer specialist qualification or access.

A fresh reviewer may use the same model as the investigator. When equally
qualified, prefer a different model to reduce shared assumptions. On a model failure, follow the [failure rules](fallbacks.md) and use only
a qualified replacement. Never fall through to routine plan or coding rows.

## Give a falsifiable brief

Send the observed symptoms, timeline, sanitised primary evidence and its
limits, proposed cause and permitted read-only sources. Exclude the prior
conversation and proposed patch. No writes, external messages or delegation.

> What evidence contradicts the suspected cause? Give the strongest plausible
> alternative and a safe check whose expected result differs between them.
> Cite the evidence inspected. Separate observations from inferences.
> Return supported, contradicted or inconclusive, with the material gaps.

For example, if a release appears to cause timeouts, compare similar requests
on the old and new versions over the same interval. A shared rise suggests a
common dependency. A release timestamp alone cannot establish causation.

The parent verifies the checks and records how it resolved material objections.
Reopen investigation if the evidence contradicts the cause. Have a materially
different diagnosis challenged before implementing it. Do not retry a valid objection with a different reviewer. If review is unavailable,
incomplete or inconclusive, continue authorised investigation, pause implementation
and report the missing proof. Self-review, a dispatch receipt, a plan review
or a later commit review cannot substitute. No reviewer grants authority.

Before promoting a default, test correct, incorrect and ambiguous explanations
on blinded, sanitised incidents with known outcomes. Compare repeated results
and false challenges on clean controls under the [same conditions](refresh.md).
