# Split checks and prove that each one ran

The bundled `ci_checks.py` runs a repository's checks side by side in equal parts. Then
it proves that each check ran and passed. A check is any command that passes or fails:
unit tests, browser tests, builds, type checks or linting. It works with any language and any CI
provider. It needs Python 3.9 or later and Git, and no service or account. It is tested on
Linux, macOS and Windows. Find it in `scripts`, two folders above this skill's folder.

This one list, one split and one gate is the layer to build on. Everything behind it can
change later: the test runner, the machines or the CI provider.

## 1. List the checks

Save this as `ci-checks.json` in the top folder of the repository, with your own suites:

```json
{
  "tests": ["**/*.test.*", "**/test_*.py"],
  "set": {"CI": "1", "TZ": "UTC"},
  "suites": [
    {"name": "web", "in": "web", "files": "web/**/*.test.ts",
     "run": ["npx", "vitest", "run", "--reporter=default", "--reporter=junit", "--outputFile={report}"]},
    {"name": "service", "in": "service", "files": "service/tests/**/test_*.py", "skips": 2,
     "run": ["python3", "-m", "pytest", "--junitxml={report}"]},
    {"name": "scripts", "files": "scripts/**/*.test.mjs", "each": true, "jobs": 4,
     "run": ["node", "--test-reporter=spec", "--test-reporter-destination=stdout",
             "--test-reporter=junit", "--test-reporter-destination={report}"]},
    {"name": "images", "files": "images/tests/test_*.py", "needs": {"Docker": ["docker", "info"]},
     "run": ["python3", "tools/ci_unittest.py", "{report}"]},
    {"name": "types", "run": ["npm", "run", "typecheck"]}
  ]
}
```

| Setting | Meaning |
| --- | --- |
| `tests` | The patterns of all test files. The tool stops if one of them is in no suite. A folder, such as `**/tests/**`, also notices a test that somebody renames. Then take its helper files away with `!`. |
| `set` | Every setting that can change a result, such as the time zone, the language or a memory limit. Each machine then uses the same values. |
| `in` | The folder where the command runs. |
| `files` | The test files of the suite. The tool adds them to the end of the command. Leave this out if the whole command is one check. |
| `run` | The command. Put `{report}` where the runner takes the path of its JUnit report. The path is new each time, so an old report never counts. |
| `each` | `true` starts the command once for each file. Use it for a runner whose report does not name files, such as Node's own. |
| `jobs` | How many commands of this suite run at the same time on one machine. The default is 1. Each needs its own memory, and must not change files that another one reads. Leave it out for a runner that starts its own workers, such as Vitest. |
| `needs` | What a machine must have, such as Docker, a database or one version of a language. Give each a name, and a command that succeeds only where it is present. Outside the suites, it counts for all of them. |
| `skips` | How many tests the suite may skip. The default is 0, so a new skip is noticed. |
| `notes` | Your own text, such as the reason why a test file runs nowhere. |

A suite with `{report}` runs many files in one command. Each file then needs a test of its
own that ran and passed. Without `{report}`, each file runs by itself and only its exit
code counts. Prefer a report, because an exit code does not show skipped tests.

| If the runner | Then |
| --- | --- |
| finds its own tests, as Go does | Use one command for each group of packages, such as `["go", "test", "./api/..."]`, and keep its files out of `tests`. |
| needs a build first | `["sh", "-c", "npm run build && npx vitest run --reporter=junit --outputFile=\"$0\" \"$@\"", "{report}"]` |
| takes the report path from a setting | Start it with `env NAME={report}`. |
| writes a folder of reports | Copy that folder to `{report}`. |
| cannot write a report, as Python's own `unittest` | Copy the bundled `ci_unittest.py` too: see `images` in the example. |

The first command often stops at test files that nothing starts today. Show them to the
owner. Then add them to a suite, or take them out of `tests` with `!` and give the reason in
`notes`. If the repository lists its own files, for example to control what it publishes,
add the script, the settings and the times there.

A file whose tests are all skipped is refused, and the message gives the reason. If it
needs another machine, such as Windows, give it a suite of its own and say so in `needs`.
If it runs nowhere, tell the owner, and take it out of `tests` too.

## 2. Run the parts

Copy the script into the repository, for example to `tools`. The script, the settings and
the workflow decide what counts as a pass, so the owner must approve each change to them.
**Commit the script and the settings first**: only committed files can prove anything.

```sh
python3 tools/ci_checks.py run --part 1 --of 1 --results ../results
python3 tools/ci_checks.py gate --results ../results --learn
python3 tools/ci_checks.py plan --setup 40
```

The first line runs everything once. Do not change files while it runs. The second proves
the result and saves the time of each check that passed in `ci-times.json`. Commit that
file. `plan` then compares the wait and the machine time for several numbers of parts. Give
it the seconds that a machine needs before its first check. If it says to keep one part,
stop here: a small project gains nothing from a split, but it can still use the gate.

No part can be shorter than the longest check, so split or speed up that one first. Each
machine works out its own share from the commit. No planning job comes first, because such
a job adds its own queue and set-up.

| Provider | Start the parts with | Part and total |
| --- | --- | --- |
| GitHub Actions | `strategy.matrix.part: [1, 2, 3]` | `${{ matrix.part }}` and `${{ strategy.job-total }}` |
| Azure Pipelines | `strategy.parallel: 3` | `$(System.JobPositionInPhase)` and `$(System.TotalJobsInPhase)` |
| GitLab | `parallel: 3` | `$CI_NODE_INDEX` and `$CI_NODE_TOTAL` |
| Any other | A fixed number of equal jobs | The number of the job, from 0 or from 1, and the total |

If the provider sells places instead of minutes, as Azure does, parts above that number
wait in a queue. Do not plan more parts than places. If you need more, let
[one small job](connect.md#start-all-parts-from-one-small-job) start them all.

The last job always runs, fetches every results folder and calls `gate`. For GitHub Actions:

```yaml
jobs:
  part:
    strategy:
      fail-fast: false # true stops the other parts at the first failure: cheaper, but it shows less
      matrix:
        part: [1, 2, 3]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - run: >
          python3 tools/ci_checks.py run --part ${{ matrix.part }}
          --of ${{ strategy.job-total }} --results "$RUNNER_TEMP/results"
      - if: always()
        uses: actions/upload-artifact@v4
        with:
          name: results-${{ matrix.part }}-${{ github.run_attempt }}
          path: ${{ runner.temp }}/results
  gate:
    needs: part
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/download-artifact@v5
        with:
          pattern: results-*
          path: ${{ runner.temp }}/results
      - run: python3 tools/ci_checks.py gate --results "$RUNNER_TEMP/results"
```

For Azure Pipelines:

```yaml
jobs:
- job: part
  strategy:
    parallel: 3
  steps:
  - script: >
      python3 tools/ci_checks.py run --part $(System.JobPositionInPhase)
      --of $(System.TotalJobsInPhase) --results $(Agent.TempDirectory)/results
  - publish: $(Agent.TempDirectory)/results
    artifact: results-$(System.JobPositionInPhase)-$(System.JobAttempt)
    condition: always()
- job: gate
  dependsOn: part
  condition: always()
  steps:
  - task: DownloadPipelineArtifact@2
    inputs:
      targetPath: $(Pipeline.Workspace)/results
  - script: python3 tools/ci_checks.py gate --results $(Pipeline.Workspace)/results
```

The `publish` step needs Azure DevOps Services. On your own Azure DevOps Server, use its
build artifact tasks.

Add your own set-up steps, with the language versions that you use today. Pin each action
to a commit, and each image to its digest. Keep the attempt number in the name of each
result, so that a repeat cannot hide a failure. Use a full checkout: one with little
history is fine, but the gate refuses one that leaves files out. The results hold the
first line of each failure, and the gate prints it again, so no test may put a secret
in its message.

If the repository already picks the areas that a change affects, keep that step. Give its
answer to both `run` and `gate`, for example `--suites web,types`. The tool then splits
only those suites, and the gate names the suites that were left out.

A check that compares the change with the target branch gives another answer when that
branch moves. Keep it as a step of its own in the last job.

### When machines differ

A machine that does not have what a suite `needs` says so, and runs its other suites. The
gate then refuses until another machine has run the rest. If only some machines have
Docker, start a second group of parts there. One gate checks both groups:

```sh
python3 tools/ci_checks.py run --suites web,service,scripts,types --part 1 --of 3 --results ../results
python3 tools/ci_checks.py run --suites images --part 1 --of 1 --results ../results/docker
```

A developer without Docker can still run the first group. State the language version in
`needs` too. A test that fails only on a newer version is hard to recognise.

## 3. Keep the parts equal

The times of your own computer are a start. For those of the CI machines, add `--learn` to
`gate` in the last job, upload `ci-times.json` from there and commit that file. You can also
call `gate --learn` yourself on the results of a run, but only from the exact commit that it
tested. For a pull request that is often the merged commit, not your last push.

Do this again when the parts drift apart, or when you change `jobs`. Until then, a new check
gets the median time. Long checks are placed first. Short ones stay beside their
neighbours, because those often load the same code.

If the repository measures coverage, let each part upload its raw coverage data with its
results. In the last job, merge them with the coverage tool's own merge command, and apply
the floor to the whole source.

## 4. What the gate refuses

- a check without a result, or with a result from another commit or other settings;
- a failed test, even if the command ended well, or if a repeat passed later;
- a file of which no test ran, even if another file has the same name;
- a report with tests of another file, or of no known file;
- more skipped tests than the settings allow;
- a result from a machine whose files differ from the commit, or changed while it ran.

A failure stays until a new commit, because a test that passes only when repeated is not
proof. A failure is saved as soon as its suite ends. It then also counts if the run stops
later, as long as its results still reach the gate. A developer can use `run` with
uncommitted changes. The gate does not accept that.

Before you switch, run the new parts beside the old checks, with a new name for the gate.
Compare the tests that the gate counts for each suite with the old run. Then commit a
failure and a skip to a test branch, and leave out one part. Confirm that the gate refuses
each one for the right reason. A fault that is not committed proves nothing, because the
gate refuses it anyway.

When you switch, give the gate the name of the check that the branch rules already require.
A change to the required checks or the branch rules needs the owner's approval. Let the old
command, such as `npm test`, call the tool, so that only one list remains.

## 5. What it cannot know

- That a change removed a suite from the settings. The owner of that file must notice.
- That a test hides behind a flag inside its file, unless the runner counts it as skipped.
- That a Git submodule holds tests. Give them a command of their own.
- That two machines differ, or that a file which Git ignores changed a result. Start each
  machine clean, from the same pinned image.
- That a test depends on time, chance, the network or another test in the same command.
- What failed on a machine that was lost before its results were uploaded, or in the suite
  that was running when it stopped.
- More than the exit code of a command without a report.
