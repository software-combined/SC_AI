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

## Pinned rows and aliases

For a family choice, the picker shows the current version, such as
`Anthropic: Claude Sonnet 5.6 · OpenRouter`. The client keeps a stable family
ID. Router resolves `~anthropic/claude-sonnet-latest` to the concrete ID in
OpenRouter's `alias_target` and sends that exact ID on both protocols.
The provider's [family aliases](https://openrouter.ai/docs/guides/features/latest-resolution)
determine which version to use. Router never sorts version numbers to guess.

Router refreshes the picker files at startup and every five minutes. Reopen
Codex to load new labels. A chat that selected a family follows its current
target on the next request. An older chat with an exact ID keeps that version.

Both the alias and target must appear in the current key's model list.
If the alias is missing or unusable, the picker can still show the approved
exact version when available. A policy that grants only an exact ID keeps
that choice. It does not grant automatic upgrades. Other providers and
subscription choices keep their own IDs.

## Checks

`models add` and `live_refresh` must produce conforming rows. The registry
naming test enforces this convention.
