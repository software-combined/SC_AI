# Testing

Run Router commands from `router/`. The unit suite runs offline.

## Coding agent rules

- Start with the smallest relevant test from `router/`. For plugin delivery,
  run `python3.14 -m unittest tests.test_plugin_layout`. Reproduce a plausible
  defect and show the test fails on it and passes on the fix. Extend an
  existing case when possible. Report added wait and recurring cost, or
  identify missing measurements. Keep unique failure and platform guards.
- Run [all four pre-commit checks](#before-every-commit) even after a local
  pass. Use the full path for shared or uncertain impact. Follow the plugin
  rules for both clients. Local feedback cannot replace the required hosted
  `Test` result on the final candidate or native release checks.
- For CI optimisation, verify at least 90% of executable production lines
  in each measurable unit, including unloaded files. Keep stricter gates
  such as the [100% UI checks](#test-layers). Report missing
  evidence. A scoped pass cannot prove repository-wide coverage.
- Batch related fixes before pushing. Diagnose the original failure before
  retrying. Only confirmed infrastructure loss qualifies for a replacement.
  A passing retry cannot clear a failed assertion. Keep release approval and
  [release checks](release/releasing.md) separate from diagnostics.

## Before every commit

Run all four checks. The shared selector runs the full core suite unless every
change qualifies for the narrow plugin documentation path:

```sh
python3.14 tools/plugin_verification.py --base origin/development --run
python3.14 -m compileall -q ai_router tools tests packaging
python3.14 tools/check_source_limits.py
python3.14 tools/check_policy_scans.py
```

For a scoped release based on `main`, use `--base origin/main`. Use the actual
integration base, never `HEAD` to hide committed changes. `--full --run` keeps
explicit full discovery available.

The narrow path permits Markdown skills and references in registered marketplace
plugins, `plugins/CHANGELOG.md`, and existing paired manifests whose only changed
field is `version`. It runs plugin, package, delivery and public-content contracts.
Strict Claude manifest validation and skill-creator validation
([agent plugins](plugins/agent-plugins.md#plugin-rules)) remain separate
required gates. Keep the secret scan and all five review lanes.

Mixed Router changes, executable plugin changes, unknown paths, policy or workflow
changes, deletions, renames, symlinks, mode changes and uncertain history retain
full verification. The selector examines committed, staged, unstaged and untracked
changes separately; opposing edits cannot cancel out of selection. Missing expected
plugin suites fail. This verification policy itself always requires full checks.

Then run the installed
[pre-commit-review skill](../plugins/development/scg-review/skills/pre-commit-review/SKILL.md).
Its [setup guide](../plugins/development/scg-review/skills/review-setup/SKILL.md) covers the
required hooks and scanner. Commit subjects use `<type>: <short summary>` with
type `feat`, `fix`, `refactor`, `test`, `chore` or `docs`.

## In continuous integration

Test discovery runs the fast core suite. Installer tests are opt-in with
`SCG_RUN_INSTALLER_TESTS=1`; native CI runners cover them on scope for release
pull requests into `main`. Before a beta tag that changes `packaging/`, run
them as [releasing](release/releasing.md#how-to-test-first) describes.

For installer-scoped releases limited to the catalogue, version metadata,
plugin documentation and manifests, Windows ARM runs catalogue, configuration
and state tests plus the native PowerShell contracts. Windows x64 and macOS
retain their full installer suites. The [three Windows x64 jobs](release/ci-pipeline.md#windows-installer-acceptance)
run in parallel. Any path outside the allowlist in `router/tools/ci_catalogue.py`
restores all five Windows ARM groups.

When all five groups run, the **Change scope** summary records the base and
candidate commits, the groups selected and a proposal for the same diff.
The proposal tests whether a skill release could use the existing catalogue
group. It requires matching Router version edits, a registered skill change
and only the paths allowed by `router/tools/ci_skill_report.py`. Every
scheduled job still runs, even if the comparison fails.

For each proposal, compare the actual Windows ARM results and durations in
that run. Investigate any failure the proposal would have missed. Parallel
job times measure runner use. Use the last required job to measure wait
time. A smaller proposed list alone cannot establish time saved.

Development continuous integration (CI) runs fast static checks. Main
acceptance runs on pull requests into `main`, uses the same selector and
retains full remote regression outside the narrow plugin documentation path.
Static checks run in parallel with the selected suites. The required `Test`
gate verifies each result. See the [CI pipeline](release/ci-pipeline.md)
for the worker layout and serial comparison commands.
A push to `main` runs no second copy. The tag gates that reuse these runs are in
[releasing](release/releasing.md#how-to-ship). Local pre-commit requirements
still apply.

## Desktop design checks

From `router/`, run the offline checks before capturing screens.

```sh
python3.14 -m unittest tests.test_desktop_design tests.test_desktop_app tests.test_desktop_prompts tests.test_popup_style
```

The checks compare the shared palette with the [desktop guide](DESIGN.md#desktop-design-system),
measure contrast and flag desktop code that creates a separate palette or root window.
The [visual workflow](UI-UX.md#desktop-visual-checks) captures light and dark
samples on native runners. In GitHub Actions, open **Auto: Check desktop visuals**
for the reviewed commit. Download the three desktop artifacts and open each
`index.html`. If a job fails, its artifact can be partial. Check the failed step
before treating any missing screen as covered.

## Test layers

| Layer | Where it is described |
|---|---|
| Main acceptance and Windows standard-user acceptance | [Verification pipeline](release/ci-pipeline.md) |
| Native installer acceptance on each platform | [Acceptance matrix](release/native-installers.md#acceptance-matrix) |
| Captured Codex request shapes and replay goldens | [Verification after a Codex upgrade](release/compatibility.md#verification-after-a-codex-upgrade) |
| New model rows: offline conformance and the real-client probe | [Adding a model](models/adding-a-model.md) |
| Claude Code limits with a fake upstream | [Bounded Claude Code verification](clients/claude-code-reference.md#bounded-claude-code-verification) |
| Claude desktop probes | [Bounded desktop verification](clients/claude-desktop-limits.md#bounded-desktop-verification) |
| Media routes | [Media generation verification](models/media-generation.md#verification) |
| Context recovery | [Context recovery verification](clients/context-recovery.md#verification) |
| Codex thread spend | Router, native panel and viewer contracts in `tests/test_thread_spend*.py` |
| Client versions and the latest release checks | [Compatibility](release/compatibility.md) |

To check the spend companion's browser coverage with a recent Node.js version,
run from `router/`:

```sh
node --test --experimental-test-coverage --test-coverage-include=ai_router/thread_spend_ui/app.mjs \
  --test-coverage-lines=100 --test-coverage-branches=100 --test-coverage-functions=100 \
  tests/thread_spend_ui.test.mjs
```

The native panel tests run in the core suite when Node.js is available.
They require full line, branch and function coverage of the panel module.

## Live probes

When a regression depends on real client or model behaviour that offline tests
cannot prove, add a separately invoked live probe using synthetic task data.
Paid probes are permitted when necessary for authorised work. Keep the unit
suite offline; require hard caps on call count and token or cost spend, and
never add unbounded retries.

Use the cheapest suitable model and low reasoning effort where supported.
Prefer Luna, DeepSeek Flash or GLM Flash; use Sonnet at low effort when the
Anthropic-specific contract needs it. Resolve current IDs and supported effort
from the catalogue; expand model coverage only for a demonstrated need.
Record the client version, requested model and effort, served identity when
exposed, call count, and result. Reuse passing evidence for unchanged paths;
rerun only after a relevant change or failure. These probe defaults do not
change explicit pre-commit model or effort requirements or waive the
[compatibility rule](release/compatibility.md#compatibility-rule).
