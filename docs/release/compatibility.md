# Compatibility

This page records the client versions the router is checked against and the
result of the latest release checks. After any Codex desktop or Claude Code
upgrade, follow the compatibility rule and replace the versions and results
below.

## Compatibility rule

After any Codex desktop or Claude Code upgrade, and before publishing a
release, run the paid probe from `tools/probe_codex_runtime.py` on one
OpenRouter model and one OpenAI model. Also run one OpenRouter model and one
subscription model through a real Claude Code session (see
[Claude Code reference](../clients/claude-code-reference.md)). Record both
client versions on this page.

## Current clients

| Client | Version |
| --- | --- |
| Codex desktop | Codex desktop `26.1218.102019` (bundled CLI `0.180.0-alpha.5.1`) |
| Claude Code | Claude Code `2.1.358` |

`tools/check_acceptance_ledger.py` reads the highest backticked version of each
client on this page. Keep the `Codex desktop` and `Claude Code` labels beside
each recorded version.

## Latest release checks

All four checks passed for the Router 1.7.44 candidate on 1 January 2027.
Each used a synthetic prompt and low effort on the same Mac. No check was retried.

| Client and route | Model requested | Result |
| --- | --- | --- |
| Codex through OpenRouter | `deepseek/deepseek-v4.1-flash-1214` | Discovery and selection passed. Two upstream calls, one tool call and the exact final marker. Both provider reports matched the requested model. |
| Codex through ChatGPT | `gpt-6-luna` | The client listed and selected the model. One tool call returned the exact final marker. |
| Claude Code through OpenRouter | `deepseek/deepseek-v4.1-flash-1214` | Two upstream calls. One Read matched its result and returned the exact marker. Both provider reports matched the requested model. |
| Claude Code through its subscription | Sonnet | Two turns and one Read. The result ID and exact marker matched. The client reported `claude-sonnet-5-6`. |

Both Codex checks used `tools/probe_codex_runtime.py --effort low`.
The ChatGPT check used the existing subscription with `--live-home`.
Each Claude Code session allowed only Read and set a US$0.25 budget.
The OpenRouter checks used isolated Router instances with temporary profiles.
Each allowed two upstream calls, including the tool result, with a price
limit and no provider fallback. The output limits were 4,096 tokens per call
for Codex and 2,048 for Claude Code.

The bundled Codex CLI also ran the dynamic tool, model switch and compaction
scenarios against a simulated provider. The top-level request fields, input item
types and developer message prefixes matched the previous capture. The nested
`x-codex-turn-metadata` now includes `sampling_request_id` and, on some
requests, `predecessor_response_ids`.

The [acceptance ledger](acceptance-ledger.json) records model onboarding
results and their Router runtime fingerprints.

## What these checks do not show

- The checks verified client selection and tool results. They did not
  independently verify the effort served on any route.
- Provider reports name the model but do not attest model weights or
  reasoning compute.
- These synthetic checks do not prove
  installed delivery, fleet uptake or desktop switching.
- Native desktop acceptance on each platform follows the
  [native acceptance matrix](native-installers.md#acceptance-matrix).
- AWS Bedrock rows have offline route checks only. They stay preview and
  unlisted until a bounded live probe passes for each row's protocol; see
  [adding a model](../models/adding-a-model.md).
- Auto Code and Auto Router report the provider's selection, which is not a
  fixed-model identity match. The checks do not cover multimodal input on
  those routes.

## Verification after a Codex upgrade

Capture what the new client sends before anything else:

```sh
python3.14 tools/capture_codex_shapes.py
```

It drives the installed app-server through a dynamic-tool turn, a model
switch and a V2 compaction against an in-process router and a fake
upstream, so it is free, makes no network call and reads no credential.
The sanitised request bodies land in
`tests/fixtures/replay/captured/<codex version>/`, and the drift report
lists the item types, top-level request fields and developer-message
openings added or removed since the newest earlier capture. Read that
report first and check the new files for personal paths or text (the
report compares only names), then commit the new directory;
`tests/test_switch_marker.py`
checks that the router still finds the switch marker in every capture.

Next, run the suite, then the base probe against the installed router and
confirm discovery, one exact callback, and the marker in the final
answer. If the app-server protocol changed, probes fail before any
user task does; do not ship model changes until the base probe passes.

`tests/test_replay_golden.py` pins the exact body each route sends for a
set of synthetic histories. Regenerating those goldens with
`REPLAY_GOLDEN_UPDATE=1` changes behaviour on purpose: explain the golden
diff in the PR, and in `CHANGELOG.md` when users see the change.
