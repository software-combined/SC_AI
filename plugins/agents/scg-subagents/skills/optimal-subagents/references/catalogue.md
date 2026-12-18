# Model evidence, 18 December 2026

Use [workload selection](fallbacks.md#workload-order) to choose a model.
Compare task quality and reliability before cost, including for fallbacks.
These public results support a shortlist. They do not measure reliability
on your own tasks or establish access, safety or permission to spend.

## Match the decision to the evidence

- Repository changes: compare FrontierCode-AA 2.0 with [Arena Agent Code](https://arena.ai/leaderboard/agent/code)
  on 16 December. Claude Fable 5.2 max and GPT-6.3 Astra max scored 1496
  and 1426 on Arena. The small FrontierCode gap alone would be weak evidence.
  Kimi K3.1 Pro max leads this set on Terminal-Bench 4.1 but trails on repository changes.
- Automation: Gemini 4 Neon xhigh leads these measured AutomationBench-AA
  pairs. For factual research, check both correct answers and errors when
  uncertain. Fable max had higher Omniscience accuracy than Neon xhigh
  (79.1% vs 60.5%) but also a higher hallucination rate (59.3% vs 14.4%).
  Verify sources and test abstention on missing facts.
- Documents: distinguish professional work (Briefcase), PDF values (GDP.pdf)
  and visual understanding (MMMU-Pro). For example, Carbon medium scored
  89.25% on MMMU-Pro. Carbon high has no matching vision result here.
- [Arena WebDev](https://arena.ai/leaderboard/code/webdev) on 15 December
  scored Astra 6.3 max 1949 and Opus 5.5 max 1818. Check the rendered
  result. Reference-based design and Agent Code use separate scores.
  The selected public summaries lack vote counts and confidence bounds.
- [ITBench-AA](https://artificialanalysis.ai/evaluations/itbench-aa) scores
  average precision at full recall across 59 Kubernetes incidents with
  three runs each. Missing any causal entity gives that run zero. It is
  separate from the index. Do not infer [diagnosis review](diagnosis.md)
  accuracy from a ranking, the number of turns or a predecessor's result.

## Current matched measurements

[Artificial Analysis (AA) methodology](https://artificialanalysis.ai/methodology/intelligence-benchmarking)
and [leaderboard](https://artificialanalysis.ai/leaderboards/models).
Index v5.0.2, TB = Terminal-Bench 4.1, Code = FrontierCode-AA 2.0,
Auto = AutomationBench-AA, PDF = GDP.pdf all-pass, BC = Briefcase v1.1 Elo,
IT = ITBench-AA. A dash is missing evidence. USD/task is AA's weighted
index suite bill, independent of any single benchmark or customer invoice.

| Model / effort | Index | TB % | Code % | Auto % | PDF % | BC | IT % | USD/task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Fable 5.2 / max | 64.77 | 61.62 | 48.76 | 76.42 | 24.20 | 1776.06 | — | 26.54 |
| Claude Haiku 5.5 / max | 36.54 | 33.33 | 34.93 | 35.41 | 20.80 | 1567.27 | — | 1.87 |
| Claude Opus 5.5 / max | 59.12 | 59.09 | 46.90 | 69.54 | 26.20 | 1789.47 | 38.23 | 10.04 |
| Claude Sonnet 5.5 / max | 54.73 | 65.15 | 41.94 | 71.77 | 25.80 | 1804.28 | — | 10.02 |
| Claude Sonnet 5.5 / xhigh | 49.87 | 56.57 | 35.65 | 65.52 | 24.60 | 1729.84 | — | 4.09 |
| DeepSeek V4 Pro 0813 / max | 23.06 | 14.14 | 17.07 | 56.71 | 11.40 | 1250.32 | — | 1.77 |
| DeepSeek V4.1 Flash 1214 / max | 40.64 | 53.03 | 28.40 | 73.42 | 22.80 | 1634.73 | — | 0.86 |
| Gemini 4 Argon / high | 50.51 | 58.08 | 25.71 | 77.51 | 21.80 | 1481.06 | — | 7.06 |
| Gemini 4 Carbon / high | 60.13 | 66.16 | 40.56 | 77.82 | 28.40 | 1610.63 | — | 7.76 |
| Gemini 4 Carbon / medium | 58.36 | 61.62 | 39.45 | 77.60 | 29.60 | 1601.74 | — | 6.59 |
| Gemini 4 Hydrogen / xhigh | 54.07 | 55.05 | 38.96 | 76.14 | 27.60 | 1562.77 | — | 3.16 |
| Gemini 4 Neon / xhigh | 61.55 | 65.15 | 44.41 | 79.34 | 28.00 | 1691.62 | — | 6.44 |
| Muse Wonder / max | 43.73 | 53.54 | 27.88 | 68.09 | 30.60 | 1658.65 | — | 6.95 |
| MiniMax-M3.1-Flash / max | 29.06 | 25.76 | 20.82 | 72.52 | 20.80 | 1472.16 | — | 0.49 |
| Kimi K3.1 Pro / max | 46.55 | 68.18 | 25.45 | 73.30 | 31.40 | 1663.20 | — | 3.68 |
| GPT-6 Luna / max | 27.86 | 12.63 | 25.17 | 53.17 | 22.80 | 1334.86 | — | 0.20 |
| GPT-6.1 Terra / max | 51.39 | 56.57 | 42.08 | 60.17 | 28.60 | 1396.21 | — | 0.96 |
| GPT-6.1 Terra / high | 42.54 | 42.93 | 37.46 | 58.46 | 28.00 | 1264.33 | — | 0.26 |
| GPT-6.2 Sol / max | 57.26 | 60.10 | 44.38 | 71.28 | 30.00 | 1607.74 | — | 1.01 |
| GPT-6.2 Sol / high | 54.84 | 58.08 | 40.22 | 69.85 | 28.80 | 1536.08 | — | 0.56 |
| GPT-6.3 Astra / max | 64.03 | 66.16 | 48.36 | 76.17 | 31.60 | 1751.22 | — | 6.13 |
| GPT-6.3 Astra / medium | 57.24 | 60.61 | 44.78 | 72.32 | 32.40 | 1485.98 | — | 1.01 |
| GPT-6.3 Astra / high | 61.05 | 64.14 | 44.95 | 74.07 | 32.00 | 1644.31 | — | 1.95 |
| GPT-6.3 Astra / xhigh | 62.17 | 66.67 | 44.65 | 74.71 | 33.20 | 1689.20 | — | 2.74 |
| Grok 4.7 / xhigh | 35.37 | 24.24 | 28.88 | 65.56 | 20.00 | 1629.40 | 42.08 | 12.43 |
| GLM-5.3-Flash / max | 27.74 | 32.83 | 17.20 | 60.37 | 15.40 | 1445.60 | 51.24 | 0.58 |

## Identities and price references

Comparison efforts are separate from the provider default. Check the actual
runtime catalogue, effort support, data terms, context and tools before use.
The [snapshot](model-evidence.json) records measured variants, URLs, Briefcase
intervals where available, legacy metrics, price conditions and exclusions.
AA's default-fallback Claude results describe that harness. They do not
attest the model that will serve a particular request.

The [OpenRouter models API](https://openrouter.ai/api/v1/models) supplies
starting USD per million input/output tokens. Native entries use the matching
public model for price comparison only. Cache, context tiers, tools, discounts
and endpoint terms can change the bill. Use matching subscription access for
GPT where required by the host. A listing does not grant a paid budget.

| ID | Comparison effort | Input / output USD | Source and status |
| --- | --- | ---: | --- |
| `amazon/ergo-1.0` | `max` | 1 / 3 | [AA](https://artificialanalysis.ai/models/amazon-ergo) effort unknown |
| `anthropic/claude-fable-5.2` | `max` | 8 / 40 | [AA](https://artificialanalysis.ai/models/claude-fable-5-2) current |
| `anthropic/claude-haiku-5.5` | `max` | 0.1 / 0.5 | [AA](https://artificialanalysis.ai/models/claude-haiku-5-5) current |
| `anthropic/claude-opus-5.5` | `max` | 4 / 20 | [AA](https://artificialanalysis.ai/models/claude-opus-5-5) current |
| `anthropic/claude-sonnet-5.5` | `max` | 2 / 10 | [AA](https://artificialanalysis.ai/models/claude-sonnet-5-5) current |
| `deepseek/deepseek-v4-pro-0813` | `max` | 0.66 / 1.98 | [AA](https://artificialanalysis.ai/models/deepseek-v4-pro) current |
| `deepseek/deepseek-v4.1-flash-1214` | `max` | 0.034 / 0.46 | [AA](https://artificialanalysis.ai/models/deepseek-v4-1-flash) current |
| `google/gemini-3.1-pro-preview` | `high` | 2 / 12 | [AA](https://artificialanalysis.ai/models/gemini-3-1-pro-preview) effort unknown |
| `google/gemini-3.8-flash` | `high` | 0.825 / 4.125 | [AA](https://artificialanalysis.ai/models/gemini-3-8-flash) retired |
| `google/gemini-4-argon` | `high` | 4 / 20 | [AA](https://artificialanalysis.ai/models/gemini-4-argon) current |
| `google/gemini-4-carbon` | `high` | 4 / 20 | [AA](https://artificialanalysis.ai/models/gemini-4-carbon) current |
| `google/gemini-4-hydrogen` | `xhigh` | 1.5 / 7.5 | [AA](https://artificialanalysis.ai/models/gemini-4-hydrogen) current |
| `google/gemini-4-neon` | `xhigh` | 3 / 15 | [AA](https://artificialanalysis.ai/models/gemini-4-neon) current |
| `gpt-5.3-codex-spark` | `xhigh` | — | — unmatched |
| `gpt-5.4-mini` | `xhigh` | 0.75 / 4.5 | [AA](https://artificialanalysis.ai/models/gpt-5-4-mini) retired |
| `gpt-5.5` | `xhigh` | 5 / 30 | [AA](https://artificialanalysis.ai/models/gpt-5-5) retired |
| `gpt-5.6-luna` | `max` | 0.2 / 1.2 | [AA](https://artificialanalysis.ai/models/gpt-5-6-luna) retired |
| `gpt-5.6-terra` | `max` | 2 / 12 | [AA](https://artificialanalysis.ai/models/gpt-5-6-terra) retired |
| `gpt-6-sol` | `max` | 2 / 10 | [AA](https://artificialanalysis.ai/models/gpt-6-sol) retired |
| `meta/muse-ember` | `max` | 0.1 / 0.5 | [AA](https://artificialanalysis.ai/models/muse-ember) retired |
| `meta/muse-ember-1.1:free` | `max` | — | — unmatched |
| `meta/muse-spark-1.3` | `max` | 1.25 / 4.25 | [AA](https://artificialanalysis.ai/models/muse-spark-1-3) retired |
| `meta/muse-spark-1.3-contributor` | `xhigh` | — | — unmatched |
| `meta/muse-wonder` | `max` | 4 / 20 | [AA](https://artificialanalysis.ai/models/muse-wonder) current |
| `minimax/minimax-m3.1-flash` | `max` | 0.075 / 0.3 | [AA](https://artificialanalysis.ai/models/minimax-m3-1-flash) current |
| `moonshotai/kimi-k3.1-pro` | `max` | 0.207 / 8.1 | [AA](https://artificialanalysis.ai/models/kimi-k3-1-pro) current |
| `openai/gpt-6-astra` | `max` | 10 / 50 | [AA](https://artificialanalysis.ai/models/gpt-6-astra) retired |
| `openai/gpt-6-luna` | `max` | 0.1 / 0.5 | [AA](https://artificialanalysis.ai/models/gpt-6-luna) current |
| `openai/gpt-6.1-sol` | `max` | 2 / 10 | [AA](https://artificialanalysis.ai/models/gpt-6-1-sol) retired |
| `openai/gpt-6.1-terra` | `max` | 1 / 5 | [AA](https://artificialanalysis.ai/models/gpt-6-1-terra) current |
| `openai/gpt-6.2-astra` | `max` | 8 / 40 | [AA](https://artificialanalysis.ai/models/gpt-6-2-astra) retired |
| `openai/gpt-6.2-sol` | `max` | 2 / 10 | [AA](https://artificialanalysis.ai/models/gpt-6-2-sol) current |
| `openai/gpt-6.3-astra` | `max` | 8 / 40 | [AA](https://artificialanalysis.ai/models/gpt-6-3-astra) current |
| `qwen/qwen3.8-max-0902` | `xhigh` | 2 / 6 | [AA](https://artificialanalysis.ai/models/qwen3-8-max) retired |
| `stepfun/step-5` | `max` | 1 / 2.7 | [AA](https://artificialanalysis.ai/models/step-5) effort unknown |
| `x-ai/grok-4.7` | `xhigh` | 2 / 6 | [AA](https://artificialanalysis.ai/models/grok-4-7) current |
| `xiaomi/mimo-v2.6-flash` | `xhigh` | 0.14 / 0.28 | [AA](https://artificialanalysis.ai/models/mimo-v2-6-flash) effort unknown |
| `xiaomi/mimo-v2.6-pro` | `xhigh` | 0.435 / 0.87 | [AA](https://artificialanalysis.ai/models/mimo-v2-6-pro) effort unknown |
| `z-ai/glm-5.3` | `max` | 0.0697 / 1.4 | [AA](https://artificialanalysis.ai/models/glm-5-3) retired |
| `z-ai/glm-5.3-flash` | `max` | 0.042 / 0.184 | [AA](https://artificialanalysis.ai/models/glm-5-3-flash) current |

Retired refers to AA's deprecation flag, not provider availability. Unknown
efforts, unmatched tiers and retired evaluations stay outside current
comparisons. Historical results remain in the snapshot. Standard Muse
Spark 1.3 uses max for comparison. Keep xhigh measurements separate.
Contributor and free routes require independent privacy, training-use and
quality checks. No standard-tier score or price transfers to those variants.

The registry and runtime listings can differ. Hidden compatibility routes,
media-only rows, variable routers and modified variants without matching
evidence are excluded. A native alias maps only to its exact version.
The [refresh guide](refresh.md) describes how to update this snapshot.
