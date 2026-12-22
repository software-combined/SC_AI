# Contributing

Thanks for taking the time. This page covers the mechanics; `AGENTS.md`
routes coding agents to the guides in `docs/`, and `docs/ARCHITECTURE.md`
says where new code belongs.

## Before you start

- Bugs and feature requests go through GitHub issues. For a suspected
  vulnerability, follow [SECURITY.md](SECURITY.md) instead.
- Small fixes can go straight to a pull request. For anything larger, open an
  issue first so the approach can be agreed before the work.

## Set up

The runtime and installer need Python 3.14 and nothing else. Clone SC_AI and
run the gates from `router/`:

```sh
cd router
python3.14 tools/plugin_verification.py --base origin/development --run
python3.14 -m compileall -q ai_router tools tests packaging
python3.14 tools/check_source_limits.py
python3.14 tools/check_policy_scans.py
```

All tests run offline; nothing in `tests/` may reach the network or touch a
real router home.

The selector permits only registered plugin Markdown and version-only manifest
changes to use plugin, package, delivery and public-content tests. It checks each
Git state separately and retains full discovery for mixed, executable, policy,
deleted, renamed or uncertain inputs. `--full --run` explicitly runs full discovery.
Scoped main releases use `--base origin/main`; always use the intended integration
base. Plugin manifest and skill validation, secret scans and reviews still apply.

Main acceptance uses the same selector in two isolated processes within one
Ubuntu job. `tools/ci_unittest.py` splits the discovered order once, between
modules, so class and module fixtures stay together. It retains duplicate test
executions and records outcomes and skips. Both workers must finish; a failed
or interrupted worker fails the job. Use `--workers 1` for an instrumented
single-process comparison. The local commands above remain the required gates.

On Windows, run the checks with Python's `-X utf8` option so repository
documentation fixtures use their UTF-8 encoding. The Windows encoding
regressions explicitly disable UTF-8 mode to cover the default runtime.

## Desktop changes

Follow the [desktop design system](docs/DESIGN.md#desktop-design-system) and
[design checks](docs/TESTING.md#desktop-design-checks). Include the visual run
and the screens you reviewed in the pull request. Call out any platform that
still needs review. Use sample data only.

## Branches and pull requests

- Fork the repository, branch from `development`, and target `development` for normal
  contributions. Develop pull requests run fast static checks, so run the suite
  locally first. Pull requests opened against `main` are welcome and run the
  required release acceptance; a maintainer retargets them to `development` before
  merging. `main` receives release merges from `development`.
- Cyril (`SC-Cyril`) and Brent (`BrentJMaxwell`) are the release maintainers.
  Only they merge pull requests, create tags, and run or rerun releases.
  The one exception is the [website agent](website/infra/README.md), which
  merges its own website edits into `development` when their checks pass.
  Other contributors can open issues and pull requests; repository triage
  access also allows issue and pull-request management.
- Commit subjects use `<type>: <short summary>` with type `feat`, `fix`,
  `refactor`, `test`, `chore` or `docs`.
- Every user-visible Router change updates `router/CHANGELOG.md` and
  `router/packaging/VERSION`. The rules are in
  [versions and changelogs](docs/release/releasing.md#versions-and-changelogs).
  Release tags are in [how to ship](docs/release/releasing.md#how-to-ship).
- Keep the [source limits](docs/RULES.md#source-limits).
  `tools/check_source_limits.py` reports the numbers.
- A change to `ai_router/models.json` needs the
  `python3.14 -m ai_router.models check` output and a probe result in the
  pull request, or a deliberate `tier: preview`.

### Agent sessions

- Use one writable worktree per agent session, never the primary checkout.
  Record its path, branch, owning task and integration target, and reuse it
  for follow-ups. Clean it up after verified integration.
- Base every branch on `development` and target every pull request at
  `development`, except release pull requests from `development` to `main` and
  the [scoped plugin release](docs/plugins/agent-plugins.md#scoped-plugin-release-to-main).
  Never push directly to `main`.
- Keep in sync, because several people and agents push to `development` each
  day. Fetch `origin` at session start, before you stage a commit and before
  you push. Catch up with your own `origin/<branch>` first: use
  `git merge --ff-only origin/<branch>` if only the remote has new commits,
  otherwise prepare a merge. Then catch up with the branch's base:
  `origin/development` for normal work. For a scoped release based on `main`,
  catch up only with `origin/main`, never with `origin/development`. Prepare
  each merge with `git merge --no-commit --no-ff <ref>` and commit it through
  the `pre-commit-review` skill's prepared-merge step before you stage your own
  change. A plain `git merge` or `git pull` commits at once and skips that
  review. Do not rebase or force-push a pushed branch without explicit approval.
- Never run `git reset --hard` or `git checkout --` without explicit approval.

### Existing clones after the branch rename

The integration branch is now `development`. Keep any local work intact. If your clone still has a local `develop` branch, rename it and update its upstream:

```bash
git fetch origin
git branch -m develop development
git branch --set-upstream-to=origin/development development
```

## Refreshing model capabilities

On a branch based on `development`, run `python3.14 -m ai_router.live_refresh
--fetch`, inspect the `ai_router/models.json` diff, and submit it through the
normal pull-request checks and model-probe requirements above. This command
uses the public upstream catalogue and needs network access. There is no
scheduled bot PR: the organisation disables Actions-created pull requests.

## Design rules pull requests are checked against

- Runtime code uses the standard library only.
- An upstream provider is one entry in `ai_router/provider_defs.py`
  consumed by adapters; a provider with a different wire format is a new
  adapter, never a branch in the request path. Provider hosts, key names and
  catalogue URLs live nowhere else under `ai_router/`.
- Loopback only, per-install path token, subscription headers never
  accompany an externally billed request, and no request content in logs.
- Never commit state files, activation receipts, catalogues, logs, keys or
  tokens.

## Licence

By contributing you agree that your contributions are licensed under the
[Apache License 2.0](LICENSE), as section 5 of that licence provides.
