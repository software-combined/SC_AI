# Router verification pipeline

The **Auto: verify pull requests and development** workflow runs static checks
alongside the offline suite and native checks during main acceptance.
The required `Test` job checks their results. Missing results, failures,
cancellations and unexpected skips fail the gate. Development requires only
the static checks. Local verification is still required before each commit.

Main acceptance runs only on pull requests into `main`; a stable tag reuses
that run (see [releasing](releasing.md)).
Title and body edits cannot create a successful required `Test` check.
No push to a branch publishes a router release; publication requires a tag.

The installer and desktop menu checks cover both Windows x64 and ARM64.
The ARM64 release package is also built on a native Windows ARM64 runner.

## Offline and hook tests

Run `python3.14 -m unittest tests.test_ci_unittest tests.test_ci_pipeline`
from `router/` to check the split and the gate. The
[full run before the split](https://github.com/software-combined/SC_AI/actions/runs/53073330590)
spent 266 and 361 seconds in two Ubuntu workers. The later plugin tests start
many subprocesses. Four workers on the same runner now split discovery at
the module boundaries nearest 35%, 60% and 75%. Their inventories must agree.
Their selections must reproduce the original order, including duplicates.
For a serial comparison, use `--workers 1` with the same selector and report.

The shared HTTP test servers check for shutdown every 10 milliseconds.
This shortens teardown without changing application behaviour or timeouts.
The Windows hook tests spend most of their time starting Git and Python.
Two runners split the same discovery at the module boundary nearest 50%.
Ubuntu runs the entire hook suite. For a serial Windows comparison, remove
both worker arguments and use one Windows entry in the hook matrix.

## macOS installer acceptance

Run `python3.14 -m unittest tests.test_loopback_dns tests.test_systemd_runtime`
from `router/` for a local check. The hosted macOS job still runs the full
installer list and feeds the required `Test` result.

On GitHub-hosted Macs the first reverse lookup of `127.0.0.1` took 35 seconds
per Python process. The server fixtures supply `localhost` for that address
during server construction. The migration test also loads the fixture from a
temporary directory in each of its five service processes. They use a fresh
setup nonce and a disposable home. The test still starts the bundled Router,
checks real loopback responses and exercises update, rollback and removal.
Set `HOSTED_MAC` to `False` in `tests/loopback_dns.py` to compare with the
system resolver. Local runs use the system resolver by default.

## Windows standard-user acceptance

Windows acceptance uses four selections: `core-first`, `core-second`,
`native-runtime` and `native-shortcuts`. Each has a separate disposable runner
and standard account, keeping profile and process state isolated.
All four matrix entries reach the required `Test` gate. One failure does not
cancel the others; failed and cancelled results cannot satisfy acceptance.

`tools/run_windows_standard.ps1 -Python <interpreter> -Suite core-first` runs
the first core partition; `core-second` runs the rest. Partitions preserve
module fixtures, discovery order and duplicate occurrences. `native-runtime`
runs the lifecycle, access-control and task-cohort modules; `native-shortcuts`
runs shortcut recovery. `-Suite core` and `-Suite native` run complete selections.
Omitting `-Suite` runs core followed by native. Every selected suite must
report positive test counts and success; native contracts permit no skips.
The launcher keeps its standard-user identity checks and account cleanup.
Its default child timeout is 20 minutes; tests can request a shorter timeout.

The first core job takes the module boundary nearest 58% of discovered cases.
[Windows timings](https://github.com/software-combined/SC_AI/actions/runs/52969452039)
showed that later modules take longer per case. Other two-worker runs still
split at 50%. If the jobs drift apart, compare both core jobs with
`--durations 0` on a diagnostic branch. Keep the same ordered cases and
skip reasons when adjusting `first_percent` in `tools/windows_standard.py`.

The launcher sets `PSModulePath` only for the disposable child. It lists
Windows PowerShell's built-in modules before the shared modules. Omitting
the shared directory let Windows put it first and delayed command lookup.
To roll back, restore the default core split and remove the child override.
Revert the matching changes in `tests/test_windows_core_partitions.py` and
`tests/test_windows_standard_ci.py` at the same time. Run the following
from `router/`, then check all four jobs and the Windows launch tests in CI.

```sh
python -m unittest tests.test_windows_core_partitions tests.test_windows_standard_ci
```

Diagnostic runs cannot produce the required `Test` check. The production
matrix needs no diagnostic native aggregate: the matrix dependency makes `Test`
wait for all four selections.

## Windows installer acceptance

Both Windows architectures run the real Task Scheduler checks. Windows x64
runs the full selection in three parallel jobs, including for catalogue changes.
The [x64 timings](https://github.com/software-combined/SC_AI/actions/runs/52973276155/job/164014310263)
showed that the two Scheduler modules took about as long as the preceding
110 modules. The selector keeps whole modules in their original order.

| Windows x64 job | Checks |
| --- | --- |
| `install` | All modules before Task Scheduler ownership |
| `scheduler` | Task ownership and migration, including retry and restart |
| `recovery` | The remaining modules, then the separate PowerShell packaging, account cleanup and access control checks |

Each job uses its own hosted runner. Keep the account cases together and
in sequence because they inspect all temporary accounts on that machine.
The required `Test` gate waits for the entire matrix. If installer checks
are required, a skipped Windows matrix cannot satisfy the gate.

To compare with one job, run `python tools/ci_scope.py --installer-tests all`
on Windows and pass the listed modules to `python -m unittest -v`. Run the
three PowerShell steps afterwards. To restore the previous layout, revert
the x64 matrix change with its workflow, tests and catalogue helper.

For a full installer change, Windows ARM64 runs five jobs in parallel.
The general job runs the remaining installer tests. Four jobs cover
ownership, restart, migration recovery and migration retry. The shorter retry
job runs the three PowerShell checks in sequence after its migration tests.
Catalogue-only changes keep these checks on the catalogue job. To restore
the previous placement, move the checks from retry to general in
`tools/ci_scope.py` and update the matrix test in `tests/test_ci_pipeline.py`.
Each job uses its own runner, task names and child processes.
The migration and retry fixtures prepare the three independent tasks in
parallel. Each task keeps its operation order. Setup waits for all workers
before migration or cleanup. Independent state queries can overlap after
the installer returns. The tests release each child through a gate file
after checking its process state.
The selector tests compare each architecture's full selection with the
complete Windows installer inventory.

Windows ARM64 installer tests put the built-in Windows PowerShell modules
first in `PSModulePath` and keep every inherited directory. The
[timing probe](https://github.com/software-combined/SC_AI/actions/runs/52952044311/job/163943848282)
spent 22 seconds on the first command lookup in a fresh process. With the
system modules first, the complete probe took 0.60 seconds.
`tests/__init__.py` applies this order only on Windows ARM64 runners when
the installer step sets `INSTALLER_SHARD`. Each call still starts a fresh
system PowerShell process. The installed Router and separate packaging
steps keep their existing environment.

From `router/`, run `python3.14 -m unittest tests.test_ci_scope` to check
the search order and test selection. For a native comparison, run the
same selection with `INSTALLER_SHARD` unset to restore the default order.

The Windows notice tests check that a held worker lock prevents a second
dialog. The live process-ID reuse check covers the macOS and Linux path.

## Why overlap these jobs

The static checks, offline suite and native checks consume no shared
generated output. Running them together leaves only the result check at the
end. The additional Ubuntu gate and Windows hook runner each have a setup
cost. Compare total runner time separately from elapsed time.

## Diagnostic source comparisons

`ci-source-benchmark.yml` compares a baseline source commit with the current
layout through `windows-ci-benchmark.yml`. The benchmark keeps its original
target matrix so it can run against source from before Windows ARM64 support. The repository variable
`HISTORICAL_SOURCE_REPOSITORY` must name the archive that holds the baseline
commit; the job fails before checkout if it is missing. A private archive also
needs authorised cross-repository read access, which the repository token does
not provide. These diagnostic jobs do not replace normal acceptance checks.

## Verification

`tests/test_ci_pipeline.py` checks that the full suite has no native dependency,
runs once with installer coverage enabled, and reaches the required gate.
`tests/test_workflows.py` keeps the main/development, text-edit and release guards.

Use the actual main pull-request workflow to measure the result.
Compare completed runs with equivalent source, coverage and runner classes.
Record queue time, individual steps, aggregate runner time and failures separately.
Timing from runs that are not equivalent does not prove a controlled improvement.

A push to `cyril/windows-arm-ci-proof-*` runs the same job graph against
`origin/main` for timing. The final job is named
`Diagnostic acceptance (Windows ARM64)`. Stable publication still requires a
successful pull-request acceptance run.
