# Fix CI in order

Each part removes one kind of waste. Start with the largest row of the audit.

## 1. Stop runs nobody needs

- List every event that starts checks: change opened, new push, title or label edit,
  merge, schedule, promotion, release. Name who needs each answer and when. Find out
  first whether a push also deploys.
- Stop runs that start after a change has closed, whether merged or not. Cancel a run
  only when a newer push replaces it. Never cancel deployments or shared evidence.
- Count the runs of a commit that was already checked, or is being checked. Common causes
  are a bot or person who edits the description, a label, and two events for one push.
  Remove the cause. Do not build a store of passes to hide it.
- Stop a run at its first failure if people fix one fault at a time. Look at your last red runs
  first. Count the jobs that failed in each, and the minutes from the first failure to the end.
  In one repository each of 11 red runs had only one failed job. The others ran on for two
  minutes on average and four at most, and told nobody anything new.
- Start the tests nearest to the change first, for example those that reach a changed file in
  the fewest imports. In a replay of one real failure, it came after 2 minutes, not 10. Check
  that the stop works: one test tool's own fail-fast option still loaded every other file for
  about 6 more minutes, and an interrupted run of it ended with exit code 0. A stopped run must
  end as a failure.
- Put cheap rules (text, format, generated files) in a small job of their own, before
  the expensive jobs. An [edit to the text](#when-only-the-text-changes) must not restart the tests.
- Keep line numbers and other moving details out of generated files that you commit. Otherwise
  a moved line makes the file out of date and starts checks of parts that did not change. In one
  project 16 of 58 updates of such a file only moved line numbers. Use a stable name instead,
  such as the function and the target.
- Group local edits before a push. Count how often agents run the full set.
- A schedule needs an owner, a named revision and a failure report someone reads. An
  old pass never proves a newer commit.

Repair unreliable tests before you split jobs. Read the logs of failures that passed when
repeated, and fix the most frequent cause. Automatic retries and longer time limits hide
the fault and make the slowest waits longer.

On some providers a skipped job counts as a pass. Never let an edit, a filter or a
condition create a skipped required check on a commit that failed or never ran.

### When only the text changes

GitHub sends the event `edited` for a new title, a new description and a new target branch.
It counts a required check only from the newest run of each workflow file for a commit. Two
common answers therefore fail:

- Skip the jobs of an edit in the same file. A skipped job with the required name counts as a
  pass, even after a failure. If the newest run does not post that name, the merge waits for ever.
- Post the same check from a second file. A harmless edit hides the second file's failure,
  and the old pass of the first file counts again.

First ask whether the tool that edits the text can stop. Then choose:

1. One protected target branch, a workflow that runs only for that branch (`branches:`), and no
   check that reads the text: do not listen to `edited`. A change that moves to this branch has
   no result yet, so it waits for a push or a reopen.
2. Otherwise post the check in every run of the same file. An edit waits for the busy run:
   `cancel-in-progress: ${{ github.event.action != 'edited' }}`. When the tests ran, the last job
   stores what they tested: change number, commit, target branch, the lines a check reads, and
   the result. It does so after a pass, a failure and a cancel, and only the newest record counts.
   An edit with the same values repeats that pass or failure. If a value differs, the run was
   cancelled or nothing is stored, the tests run. A repeated failure names the failed run and the
   way to test again: a push, or close and reopen.

An edit can also remove a full run. By default GitHub keeps one waiting run in a group and drops
it when a newer run arrives, even with `cancel-in-progress: false`. (`queue: max` keeps more, but
GitHub refuses it together with `cancel-in-progress: true`.) For example, you close and reopen a
change, and a bot edits the text a second later. The run for the edit takes the place of the new
full run. If it repeats the old result, the reopen tested nothing. So mark the runs of an edit in
their name:
`run-name: "${{ github.event.action == 'edited' && format('Edit: {0}', github.event.pull_request.title) || '' }}"`.
List the runs of this workflow for the commit. Repeat a result only if every run after the one
that stored it has the mark. Otherwise the tests run.

Compare the present state, not the last edit: a newer waiting edit replaces an older one. Do not
keep the record in a cache, because a stored key is never overwritten.

Test it on a real change and look at the merge button each time. Edit the text after a pass,
after a failure, after a pass that a reopened run turned into a failure, and while the checks
are busy. Close and reopen the change twice in a few seconds, then edit the text at once.
Change a line that a check reads, change the target, and cancel a run.

## 2. Remove repeated work

- Build once in a run and share the result. Keep the final build with its real target
  settings and any required type check of the tests. Settings for fake services stay in
  the tests and never reach that build.
- Share loading. If start-up is most of a test's time, run many test files in one
  process. Keep apart only the files that change shared state. Prove it: same tests,
  same results, in more than one order. In one mobile app, 150 test files took 68 seconds
  one by one and 17 in groups of ten. But other groups made other files fail, so one good
  run with one grouping proves nothing.
- Load less where files must stay apart. Join a large shared package into one file before
  the tests start, as Vitest does with `deps.optimizer`. Turn that on in CI only, because its
  store does not notice a changed source. Leave out packages whose classes the tests compare.
- Use every processor. Many Python suites run in one process. `pytest-xdist` runs several, and
  the coverage results of all of them still count together.
- Keep the temporary files of database tests in memory. The disk of a container can be very
  slow for programs that force each write. The sign is a long suite with idle processors. On a
  Linux machine, `TMPDIR=/dev/shm` for that suite can be enough. A container often has only 64 MB
  there, so give it a larger memory disk first. One Python suite fell from 227 to 57 seconds and
  took 0.8 GB of the job's memory for it.
- Create expensive test data only when a test first uses it. Share data that never
  changes. Give each test its own copy of data that does, and clean up on failure.
- Fetch less. A blobless clone keeps history for comparison; a shallow one may not.
- Join short jobs when set-up costs more than the work. Check CPU, memory and time
  limits together.
- Do not start a worker that has nothing to do. Plan before machines are allocated.
  Record why the set is empty, and check the plan again at the gate.

Cache downloads and tools with keys made from the lock file, tool version and system.
A miss must give the same result, only slower. Only trusted runs write shared caches.
Check real hit rates and the time to restore: a cache can cost more than it saves.

## 3. Split by measured time

Use the bundled [check runner](split.md). It works with any language and provider, and
its gate proves that every check ran. Keep a build tool or test service that already
splits by measured time, if its gate does the same.

- Compare the wait and the machine time for several numbers of parts. Often about 90
  seconds of checks for each part is the best balance. A small project needs no split.
- First move work from the longest job to a short one, and look for the same check in two
  jobs. That costs nothing. Then find every rule and list that names the old place.
- Do this before a group of tests reaches its time limit. Otherwise a slower machine can stop a run
  in which no test failed. For each group, compare the slowest recent full run with the limit, on the
  machine type of the real release. Act when less than about a quarter of the limit is left. Move a
  whole suite to the group with the most free time before you split a suite, buy a bigger machine or
  raise the limit. A higher limit hides the growth. Prove that each planned test still runs exactly
  once, in full runs and in runs of only the affected checks.
- The longest check that cannot be split sets the shortest wait. Split or speed up that
  one first. One full run fell from 9.5 to about 7.7 minutes when its longest job became two.
- Count the processors that the longest suite really uses. One suite used six of eight. A
  seventh worker took 20 of its 300 seconds off, at no cost. The full run above then took 7.0
  minutes (median of 11 runs). Leave a processor free for a database or service beside the
  tests, and compare the tests that have a time limit before and after.
- Let each machine work out its own part from the commit. A planning job adds its own
  queue and set-up to every run, and so does each closing job.
- Keep tests together when they share a database, account or order. Make them one command.
- Price it first. Add the extra set-up and apply rounding for each job. See
  [runners](runners.md).

## 4. Keep the final gate honest

- The gate lists every planned check, and needs a real result from the same code and
  the same plan for each one. A gate that only rejects failures can accept a skip.
- Look inside the test reports. A green job can hide a test that was skipped because a
  service was missing, a file that the runner left out, or a failure that the command
  swallowed. Set the number of skips that each suite may have.
- Test it with a pass and with a failed, missing, skipped, cancelled, stale and empty
  report. Also test an interrupted child process that exits with success.
- After a partial repeat, use the newest attempt of each job and keep the earlier ones.
  A repeat replaces lost infrastructure, never a failed test.
- A planned hold, such as a release freeze, is its own result with a reason. Do not
  show it as a failure.
- A diagnostic or metadata-only run never counts as acceptance.

## 5. Choose affected checks carefully

First find what a full run costs after the split. If it is fast and cheap enough, run
everything: that needs no selection rules and cannot leave out the wrong test. If the
repository already selects by area or by imports:

- Use the same policy locally and in CI. Print what was selected and why.
- Add up the areas of every change: staged, unstaged, untracked, moved and deleted.
- Run everything for shared foundations, tools, lock files, policy edits, unknown paths
  or missing history. Narrow a dependency change only when the resolved graph proves
  which parts use it, including install scripts and generated files.
- Include readers that no import shows: templates, fixtures, migrations, packaging.
- Cut import loops. If files import each other in a loop, a change to one counts as a change
  to all. Start with the cheapest links: import the small file you need, not a collection
  file. Then add a small check that refuses a new or larger loop. In one app the largest loop
  went from 220 to 109 files. Calculated from its imports, a change to one file then selected
  a median of 565 test files, not 1,072.
- Look for a few files that read the disk, the clock or the network and are connected to
  almost all code. Put them behind a small interface. In a replay of 25 earlier changes to the
  same app, a typical change then selected 624 of 1,351 test files, not 1,157.
- Prove the choice once, before you run it [beside the full set](reuse.md#introduce-it-in-stages).
  In one full run, record which files each test really loads. A change to any of them must
  select that test. Accept no miss. Start from an empty compiler cache, because a cached one
  can report files of other tests. The same app had no miss in 1,351 test files.
- For a content-only change to a plugin or document, keep its format, package, public
  content and link checks.

## 6. Keep release evidence

- Check the final combined code. When the target branch moves, fetch it and check again.
  In a merge queue, test the group that will land. If it fails, test smaller groups.
- For a promotion, check labels, permissions, approvals and target again, even when the
  code is identical. A missing approval stops it.
- For a deployment, compare with the last proven deployment to that environment. A
  skipped rollout or a valid login does not move that point. A repeat of an older run can
  deploy later than a newer one, so go by the order in which deployments finished.
- A failed deployment may have changed something. Keep its report, compare the real
  state, and run everything until a trusted deployment succeeds. Never repeat an
  uncertain write to test speed.
- Leave a file out of a build fingerprint only if you can prove it never reaches the
  running product. Keep unknown fields. Afterwards, confirm the version that is live.

## 7. Judge an outside tool

Treat its speed claims as unproven until you measure your own repository. Ask how it
picks or reuses checks, which inputs it cannot see, what it does when unsure, how it
treats unreliable tests, where code and logs are kept, and if required checks still
apply. Give the user these answers before private code goes there.
