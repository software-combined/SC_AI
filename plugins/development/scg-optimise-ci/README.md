# Optimise CI/CD

Makes the automatic checks on your pull requests (CI) faster and cheaper, and lets your releases
(CD) go live by themselves. Both stay safe. It is not tied to one language, test runner or provider.

- **Audit:** it reads your real CI runs, shows where time and money go, and says what to fix
  first. An audit changes nothing.
- **Split:** a small [script](scripts/ci_checks.py) divides your tests evenly over several
  machines. You tell it once how your tests run. It needs only Python 3.9 or later and Git.
- **Gate:** the same script lets a pull request pass only when every planned test really ran and
  passed. A machine that sends nothing back counts as a failure.
- **Your own cloud, if it pays:** a second [script](scripts/ci_cloud.py) starts the machines in your
  AWS or Azure account and brings the results back. Ready files set up everything else.
- **Your own computer:** a third [script](scripts/ci_local.py) runs the tests of a pull request on a Mac or
  Linux computer you own. GitHub blocks the merge until that exact commit has passed.
- **Release:** a guide shows how a push to your release branch goes live by itself, and lets you
  decide which changes still need a person.

## Install

Softcom AI already includes this plugin. Without the app:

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

Read more in [the skill](skills/optimise-ci/SKILL.md), [how to split tests](skills/optimise-ci/references/split.md),
[how to use your own AWS or Azure](skills/optimise-ci/references/connect.md),
[how to use your own computer](skills/optimise-ci/references/local.md) and
[how to release on every push](skills/optimise-ci/references/deploy.md).
