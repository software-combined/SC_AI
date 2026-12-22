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
- Stop a run at its first failure if people fix one fault at a time.
- Put cheap rules (text, format, generated files) in a small job of their own, before
  the expensive jobs. Keep rules about the title or description in a separate small
  workflow, so that an edit to the text never cancels or restarts the tests.
- Group local edits before a push. Count how often agents run the full set.
- A schedule needs an owner, a named revision and a failure report someone reads. An
  old pass never proves a newer commit.

Repair unreliable tests before you split jobs. Read the logs of failures that passed when
repeated, and fix the most frequent cause. Automatic retries and longer time limits hide
the fault and make the slowest waits longer.

On some providers a skipped job counts as a pass. Never let an edit, a filter or a
condition create a skipped required check on a commit that failed or never ran.

## 2. Remove repeated work

- Build once in a run and share the result. Keep the final build with its real target
  settings and any required type check of the tests. Settings for fake services stay in
  the tests and never reach that build.
- Share loading. If start-up is most of a test's time, run many test files in one
  process. Keep apart only the files that change shared state. Prove it: same tests,
  same results, in more than one order.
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
- The longest check that cannot be split sets the shortest wait. Split or speed up that
  one first.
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
repository already selects by area:

- Use the same policy locally and in CI. Print what was selected and why.
- Add up the areas of every change: staged, unstaged, untracked, moved and deleted.
- Run everything for shared foundations, tools, lock files, policy edits, unknown paths
  or missing history. Narrow a dependency change only when the resolved graph proves
  which parts use it, including install scripts and generated files.
- Include readers that no import shows: templates, fixtures, migrations, packaging.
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
apply. The owner must approve before private code goes to a new service.
