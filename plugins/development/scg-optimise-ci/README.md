# Optimise CI

Makes the automatic checks on your pull requests faster and cheaper, and still safe. It is not
tied to one language, test runner or CI provider.

- **Audit:** it reads your real CI runs, shows where time and money go, and says what to fix
  first. An audit changes nothing.
- **Split:** a small [script](scripts/ci_checks.py) divides your tests evenly over several
  machines. You tell it once how your tests run. It needs only Python 3.9 or later and Git.
- **Gate:** the same script lets a pull request pass only when every planned test really ran and
  passed. A machine that sends nothing back counts as a failure.
- **Your own cloud, if it pays:** a second [script](scripts/ci_cloud.py) starts the machines in your
  AWS or Azure account and brings the results back. Ready files set up everything else.

## Install

The SCG Router already includes this plugin. Without the Router:

Claude Code 2.1.275 or later:

```text
/plugin install scg-optimise-ci --marketplace software-combined/SC_AI
```

Codex:

```sh
codex plugin marketplace add software-combined/SC_AI --ref main
codex plugin add scg-optimise-ci@scg-agent-plugins
```

## Use

Open Claude Code or Codex in your repository and ask:

> Use the optimise-ci skill to audit this repo's CI. Read only, change nothing yet.

Read more in [the skill](skills/optimise-ci/SKILL.md), [how to split tests](skills/optimise-ci/references/split.md)
and [how to use your own AWS or Azure](skills/optimise-ci/references/connect.md).
