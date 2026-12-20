<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/sc-logo-wide-dark.png">
    <img src="docs/assets/sc-logo-wide.png" alt="Software Combined" width="380">
  </picture>
</p>

<h1 align="center">SC_AI</h1>

<p align="center">The shared AI setup for Software Combined.</p>

SC_AI brings together the local Softcom Router, agent plugins, reusable skills,
and the checks used to maintain them. Router connects supported assistants to
subscription models and approved external providers. Plugins teach assistants
how to complete work within the team's rules.

| About the project | Details |
|---|---|
| Who it is for | Software Combined staff and contributors using AI assistants |
| Maintained by | Software Combined Technology |
| Status | Router and plugins have separate build, release, and acceptance gates; see [tested setups](docs/release/compatibility.md) |

## Why use SC_AI

Teams often juggle separate AI assistants, API keys, model lists, and
hand-copied instructions. SC_AI replaces that manual setup with one local
router and a shared set of team plugins that stay up to date on your computer.

| Area | What it gives you |
| --- | --- |
| Multiple models in one assistant | Use your ChatGPT or Claude subscription alongside approved external models from OpenRouter (and optional AWS Bedrock preview) without patching your assistant. |
| Clear credential boundaries | Subscription traffic stays on OpenAI or Anthropic. External models use separate keys, so subscription logins never go to third-party providers. |
| One-click desktop controls | Install with a native macOS, Windows, or Linux package that bundles Python. Switch connections, check status, update, or export a redacted support bundle from the Softcom Router app. |
| Shared team skills, kept current | Softcom Router delivers and refreshes the [agent plugins](plugins/README.md) across Codex and Claude Code, covering code review, documentation, finance, sales, operations, support, and agent workflows without Git or manual installs. |
| Controlled model routing | Pick a named model inside your assistant, or use OpenRouter's optional Auto Code and Auto Router. On managed installs, automatic choices stay within the company-approved model pool. |
| Local-first operation | The router accepts connections only from your own computer. Each install has its own token. It uses the Python standard library alone and keeps prompts and keys out of its logs. |

Two limits apply up front. External models bill their own key, and Claude Code
and AWS Bedrock support remain in preview. See [tested setups](docs/release/compatibility.md)
and [integration scope and data flows](docs/legal/publication.md) for current boundaries.

## Get started

Have Codex or Claude installed. You need your own subscription for subscription
models. External providers require a separate key and charge for usage.

1. Open [Install Softcom Router](https://hub.softwarecombined.com/install) and choose your computer.
2. Open the installer. It asks no questions about your assistants: it connects Codex, Claude Code and the Claude desktop app when it finds them. If it needs a key, it asks how to set up model access. Use the work-account route only when your organisation has enabled it.
3. Restart the assistants that the closing notice names, select an available model, and send a short greeting.

You should receive a reply. Installation alone does not prove the connection works.
See [setup options](docs/start/setup.md) and [desktop controls](docs/start/desktop-menu.md)
for platform requirements, connections, and recovery.

Read each [agent plugin's](plugins/README.md) guide before use. A skill does
not grant permission to change production systems.

## Use and limits

External calls cost money; a personal key has no local spend cap. Never paste
keys into chats or support tickets.

OpenRouter's **Auto Code** and **Auto Router** choose the underlying model and
reasoning effort automatically, and charge that model's OpenRouter rate. Auto
Code focuses on coding; Auto Router handles general tasks. Subscription
defaults stay unchanged. Use a named model when a task or review requires a
specific model and effort. On managed installations, an empty approved pool
refuses the request.

Third-party models in Claude Code sit outside Anthropic's supported model
scope. See [integration scope and data flows](docs/legal/publication.md) before
deciding to deploy.

## For maintainers

Router source, installers, tools, tests, and infrastructure live in `router/`.
Plugins remain under `plugins/`. The root setup plugin keeps its
`scg-openrouter` identity. See [architecture](docs/ARCHITECTURE.md) for
boundaries and compatibility.

Use Python 3.14 or later. Run Router checks and builds from `router/`:

```sh
cd router
python3.14 tools/plugin_verification.py --base origin/development --run
python3.14 -m compileall -q ai_router tools tests packaging
python3.14 tools/check_source_limits.py
python3.14 tools/check_policy_scans.py
```

The unit suite stays offline. Build locally with
`python3.14 packaging/release.py --out dist`; this does not publish or install.
See [contributing](CONTRIBUTING.md) for reviews, plugin validation, and releases.
Normal pull requests target `development`; `main` is the release branch.
Router and plugins retain separate version and release rules.

## Historical contributors

SC_AI builds on work by the contributors below. These credits preserve their
contributions before the repository moved to clean history on 1 November 2026.

- Cyril Allart ([SC-Cyril](https://github.com/SC-Cyril))
- Brent Maxwell ([BrentJMaxwell](https://github.com/BrentJMaxwell), [SC-Brent](https://github.com/SC-Brent))
- [activate-craigmassey](https://github.com/activate-craigmassey)
- [activate-robbieburke](https://github.com/activate-robbieburke)
- Jack Davis ([JackSoftcom](https://github.com/JackSoftcom))
- Puja Soham ([puja-sc](https://github.com/puja-sc))
- Guy Bane ([gbane-softcom](https://github.com/gbane-softcom))

This list is separate from GitHub's automatic Contributors panel. The old
commit history is not included in this repository.

## Help and licence

Start with [troubleshooting](docs/troubleshooting/README.md) or [repair](docs/start/repair.md).
Report vulnerabilities through [the security policy](SECURITY.md).
Include the error and what you tried; leave out keys and personal data.

Repository code uses [Apache 2.0](LICENSE), with component notices in
[NOTICE](NOTICE) and [third-party notices](THIRD_PARTY_NOTICES.md).
Plugins retain the licences in their own manifests.
