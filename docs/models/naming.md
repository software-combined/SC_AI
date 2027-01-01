# Model naming

How model rows are named in the picker, the client's model list. Paths are
relative to `router/`. To add a row, see [Adding a model](adding-a-model.md).

## Picker labels

Picker labels read `<Vendor>: <Model> <Version?>`, for example
`Z.ai: GLM 5.3 Flash`. The prefix always equals the row's `vendor` field, with
one redundant leading vendor word dropped: `DeepSeek: DeepSeek V4 ...` becomes
`DeepSeek: V4 ...`.

`display_name` is stored fully qualified with a ` · <Provider label>` suffix.
The built-in external provider uses ` · OpenRouter`, from
`provider_defs.label_for`.

## Exact versions and family choices

For a family choice, the picker shows the current version, such as
`Anthropic: Claude Sonnet 5.6 · OpenRouter`. The client keeps a stable family
ID. Router resolves `~anthropic/claude-sonnet-latest` to the concrete ID in
OpenRouter's `alias_target` and sends that exact ID on both protocols.
OpenRouter selects the target for its [published aliases](https://openrouter.ai/docs/guides/features/latest-resolution).

For approved families without a published alias, Router uses a local ID
such as `scg/qwen-max`. It selects the highest compatible version in the
current key's model list. A family matches one product and tier, so MiMo
Flash and MiMo Pro advance independently. Only the concrete model ID goes
to OpenRouter. A new naming scheme needs a matching rule before it can
replace the current choice.

Router refreshes the picker files at startup and every five minutes. Reopen
Codex to load new labels. A chat that selected a family follows its current
target on the next request. An older chat with an exact ID keeps that version.

Published aliases require both the alias and its target in the key's list.
If a family has no compatible target, the picker can still show the approved
exact version when available. A policy that grants only an exact ID keeps
that choice. It does not grant automatic upgrades. Other providers and
subscription choices keep their own IDs.

## Local family rules

Define a stable `scg/` ID in `model_metadata.LOCAL_FAMILIES`. Pair a verified
exact row with a pattern that matches the full provider and product ID.
Capture the numeric version and, if needed, a snapshot number. Keep tiers
and preview status explicit. Test a successor and a similar ID that must
stay separate.

Router compares numeric versions first, then snapshots within each version.
It skips versions older than the verified row, ambiguous matches, retired
IDs and separate registry entries. The exact row can use its verified
reasoning settings if the catalogue omits them. A local upgrade must support
the release's input types and default reasoning setting. Its context window
must exceed any configured automatic compaction threshold.

## Custom versions

Custom starts with the concrete versions in Crafted. Ticking a model keeps
that exact version on the selected provider. Router shows an unverified
choice as Preview. Each provider gets a separate tick if two keys return
the same model ID. If names on one provider match, Router also shows the
model ID in brackets. A provider alias cannot replace a ticked version.
A grant for a family alone does not grant a separate exact route.

## Checks

`models add` and `live_refresh` must produce conforming rows. The registry
naming test enforces this convention.
