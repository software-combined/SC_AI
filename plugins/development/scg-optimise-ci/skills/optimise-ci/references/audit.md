# Audit any repository

Aim: a ranked list of fixes, each with its monthly cost, waiting time, evidence
and risk. The audit only reads. It works for any provider and language.

## 1. Collect the history

Use at least two weeks that include a busy one. The scripts are in the installed
plugin root, two folders above this skill's folder. Use the first line for GitHub
Actions or the second for Azure Pipelines, then the third:

```sh
python3 -I <plugin-root>/scripts/ci_collect.py github OWNER/REPO --pipeline ci.yml --days 14 --out ci.json
python3 -I <plugin-root>/scripts/ci_collect.py azure ORGANISATION/PROJECT --pipeline NAME --days 14 --out ci.json
python3 -I <plugin-root>/scripts/ci_audit.py ci.json --cpu-minute-price 0.002
```

The first two use your own read access and make at least one request for each run. The
file and the report hold the names of people and the titles of commits, so do not commit
or publish them. For another provider, export the same facts into this shape. Times are
ISO 8601 in UTC.

```json
{"runs": [{"id": 1, "change": 42, "change_closed": null, "commit": "abc", "tree": "def",
  "event": "pull_request", "actor": "sam", "created": "2026-01-05T01:00:00Z", "conclusion": "success"}],
 "jobs": [{"run": 1, "attempt": 1, "name": "test", "cpu": 4, "started": "2026-01-05T01:00:10Z",
  "completed": "2026-01-05T01:06:10Z", "conclusion": "success",
  "steps": [{"name": "run tests", "started": "...", "completed": "...", "conclusion": "success"}]}],
 "setup_changes": [{"at": "2026-01-04T22:00:00Z", "title": "Split the test job"}]}
```

`tree` is the fingerprint of the change's whole source folder. Leave it empty if
unknown. `setup_changes` lists commits that changed the CI files. An empty `steps` list
on a cancelled job means that no machine took it, so it is free. Omit unknown `steps`.
Conclusions are `success`, `failure`, `timed_out`, `cancelled` or `skipped`. Add
`minute_price` to a job that has its own price, such as Windows or macOS. If the
report says that machine sizes are unknown, fill in `cpu` first. Include every
attempt. Repeat for each workflow that costs money.

Each provider has habits that make a simple count wrong:

| Provider | Know this |
| --- | --- |
| GitHub Actions | A partial repeat lists the earlier passes again. An edit to a title or description can restart every check. A skipped required job counts as a pass. |
| Azure Pipelines | It sells parallel jobs, not minutes, so judge the bill by the number of jobs at once. A job that reaches its time limit is marked as cancelled. Each earlier attempt has a timeline of its own, which also lists the jobs that nobody repeated. |
| Any other | Find out how it records repeats, time limits, cancelled jobs and jobs that never got a machine. Find out what it sells: minutes, CPUs or places. |

If places are sold, use any CPU price to compare shares. A shorter run then saves money
only when you can buy fewer places.

## 2. Check the numbers

Compare the cost with the invoice for the same dates. Explain any gap above 5%:
rounding, free minutes, storage, cancelled jobs, other workflows or other
repositories. Without an invoice, say "at list price". Check the wait of five commits
by hand, from the push to the first pass. Include one that needed a repeat.

Then read today's CI files beside the report. Old runs describe the old setup, so a
fix on the list may already be live. If the report says that the setup changed, run it
again with `--since` and that time, and decide from the later part. For Azure Pipelines
the report cannot see such a change: look at the history of the pipeline files yourself.

## 3. Read the report

| Question | What to look for |
| --- | --- |
| Who starts runs? | Runs after a change closes. Runs that an edit to a title or label cancels and starts again. Runs of a commit that was already checked. A bot that starts a run is not waste by itself: check when it started. |
| Which job sets the wait? | The one that finishes last. A faster job beside it saves money, not time. |
| Which tests does no job start? | List the test files, then the files that each job runs. The first step of the [split](split.md) does this for you. |
| How much of a job is not its longest step? | Set-up, downloads, uploads and clean-up. It is paid again by every extra job. |
| Why do runs fail? | Cheap rules (text, format, generated files) that fail after the expensive jobs have started. |
| How many failures pass when repeated? | Unreliable tests. They often cause the slowest waits. Fix them before you split jobs. |
| Did the tests become slower? | The seconds for each test, by date, from passing runs on one machine type. If they rise, [find the change](regression.md#find-the-change-that-made-tests-slower) before you buy machines. |
| How uneven is demand? | A long idle share makes an always-on machine expensive. Apply the price test in [runners](runners.md). |

## 4. Look inside the slow jobs

Read the logs of at least ten passing runs of the job that sets the wait. Write
down the start and end of each command. Look for:

- the same build, type check, installation or browser download done twice, in one
  job or across jobs;
- loading instead of testing. The bundled `ci_loading.py` measures it for any
  runner that writes a JUnit report. Put your own command behind it:
  `python3 -I <plugin-root>/scripts/ci_loading.py npx vitest run --reporter=junit --outputFile={report}`.
  If most of the work is not testing, [fix that](fixes.md#2-remove-repeated-work)
  before you split the tests or buy machines;
- one processor that does the work of four. The same script shows it: the processor
  time is then no higher than the time on the clock;
- commands that wait for each other but share nothing;
- slow uploads, retries and clean-up after the last test;
- the longest single check that cannot be split. It sets the shortest possible wait.

If you cannot read logs, use the step times in the report. Then look for timing files
that the runs already store: many test tools write them. Say which source you used.

## 5. Find out why the full set runs

If the repository selects affected checks, count how often the full set runs and
which file caused it. A selector that falls back to everything most of the time
saves little. Fix the most frequent cause first.

Then find what makes a small change select everything. For each source file, count the test
files that a change to it selects, and look at the files with the highest count. Two common
causes are import loops and a few files that read the disk, the clock or the network.
[Fix them](fixes.md#5-choose-affected-checks-carefully) one at a time.

## 6. Judge reuse last

The report shows what repeated runs of the same source tree cost. That is a first
estimate: `tree` describes the change alone, but some providers test it merged with the
target branch. Find out who starts those runs, and stop them.

Judge reuse of single checks only on top of the split and the new machines. It then saves
far less than it seems to save today. If it still pays, read [reuse](reuse.md). Replay past
commits in time order, and for each real failure ask if reuse would have hidden it. One
such failure stops the plan.

## 7. Model the combined change

Build one model of the current jobs from the earlier runs. It must predict the cost and
wait of the later runs within 5%, for typical and slow runs. A replay of the same runs
always fits and proves nothing. CI changes often, so absolute figures drift. If the
model misses, state the miss beside each result, and check that the ranking and the
relative saving hold in at least two separate periods.

Common mistakes: one slow lane applied to all lanes, cancelled runs counted in full, a
saving that counts the same minutes twice, builds that every slice must repeat. Then
model the fixes together. Change set-up time and machine speed by 20% and reject a gain
that disappears.

## 8. Write the result

Put the decision first, then one row for each fix. Rank by what the owner asked for. If
that is both time and money, put the fixes that save both first. Then show two lists, and
never hide the cost of a faster option.

| Fix | Evidence | Cost a month | Typical wait | Slowest 5% | Risk | Effort | Check that proves it |
| --- | --- | --- | --- | --- | --- | --- | --- |

Mark each figure as measured, modelled or assumed. List what you did not check. Ask
a fresh reviewer to disprove the first three rows. State the smallest first step and
how to undo it.
