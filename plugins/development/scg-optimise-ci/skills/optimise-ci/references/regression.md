# Keep coverage and useful tests

## Set the floor

1. List the production units (packages or services) before you compare. The default
   floor is 90% of executable production lines in each one, or the stricter local floor. The
   user can choose another. A strong unit cannot hide a weak one. Include files that no test
   loads. Leave out test and integration drivers, and list each exclusion.
2. Use complete reports for the exact code, jobs, platforms and settings. Reject missing,
   stale, empty or mismatched reports. Check that the tests passed first.
3. Merge with the tool's own merge. Count each production line once, covered if any valid
   part hit it. Never average percentages.
4. Compare raw counts: `100 × covered ≥ 90 × executable`. A rounded 90% can fail. Keep
   every stricter gate for branches, functions, platforms or changed lines, and report
   it separately. A run of selected tests cannot certify the whole source.
5. Test the blocking check itself with a pass, a result below the floor, a missing file and
   a stale report. If nothing enforces the floor, propose the smallest check that does.

Below the floor, say so and give the missing lines (`ceil(floor × executable) - covered`).
The change must not lower coverage further. Name the behaviour without a test, and let the user
decide if that gap closes now or later. A lower limit for the meantime does not prove the
floor. For work without executable code, say why the measure does not apply and keep the link,
preview, schema or policy checks.

## Run the checks the way CI runs them

A local result proves something only in the same environment. Copy what CI installs: the
language version, the pinned packages, the services such as a database, the settings and
the language of the system. Then compare test names, passes and skips with a CI run.

Leave nothing unexplained. A test that fails, cannot load, is skipped or did not run is an
open question, not a detail. For each one, find the cause, fix it and run it again. If you
cannot, name it as open and say what it may hide. Common causes are a missing package, a
service that is not running, a missing setting, a time limit and a part that nobody ran.
Write down how many skips each suite may have, so that a new one blocks.

## Combine reports from different places

Show the default hosted result on its own. A combined figure cannot repair a failed hosted
gate. Before you merge, match each group to its build, platform, test version, source and
collector, and confirm that line maps agree. Reject a group with missing, conflicting or
interrupted evidence. Keep a test that adds no lines if it is the only guard for a recovery.

## Add a test

- First replay the fault against the existing tests. Extend the closest one if you can.
- Name the behaviour and the fault. Show that the test fails on the fault and passes on the
  fix. Never plant faults in shared code or a live service.
- Replace only external services with fakes, and keep one real check of each.
- Record the added time and monthly cost in the real group. A useful guard can be worth it.

## Speed up slow tests

Separate the test from start-up, imports, data creation and clean-up. Reported phase times
can add up parallel workers, so compare the whole command. Look for waits near a timeout: a
test may be calling a live service by accident. Make unexpected live calls fail at once.
Keep the checks, failure cases, planned timeouts and real integration tests.

## Find the change that made tests slower

A larger machine hides such a change, and you then pay for it in every run. So if the seconds
for each test rise, find the cause first:

1. Compare a JUnit report from a fast day with one from today, by test name. That separates new
   tests from old tests that became slower. If you have no reports, run both versions on one
   quiet machine. Put the old code in a scratch folder, for example with `git archive`.
2. Pick two or three steps that most of the slower tests repeat, such as loading test data. Time
   only these steps, and halve the range of merges until one merge explains a jump.
3. Run the whole suite just before and just after that merge, to see how much of the growth it
   explains. Several merges can each add a part, so search on if a large part is left.
4. Look for time that depends on the code and not on the data. With a few test rows, a database
   can spend most of its time on planning a query. In PostgreSQL, `EXPLAIN ANALYZE` shows
   planning time and running time.

Give the owner of that code the merges, the steps and both times. Then choose the machine.

## Remove a test

Read the production code first. Name the behaviour each test protects and the strongest test
for it. Remove only duplicates, tests that repeat the code, and unused data. Apply all
removals together and replay every protected fault: two duplicates can each justify removing
the other. Never remove the only guard, or a test because it fails. Show the user each
removal and its reason.

## Handle an unreliable test

A test that fails and then passes on the same inputs has failed. Keep both results, the
inputs and the environment. Find the cause: shared state, order, time, unpinned inputs, a
live service, or a fixed waiting limit on a busy machine. To test for the last one, run the
test alone and compare its time with the limit. Then wait for the event itself, not for a
number of seconds. Do not hide a fault with a longer limit or automatic repeats. If the user
wants to set the test aside, write down who repairs it and by when, and report the gap.

Separate this from lost infrastructure, which needs evidence from the provider. Without it,
a time limit that nobody can explain stays an open failure. Repeat an action on an outside
system only if the provider prevents duplicates or you can prove that the first one had no
effect.
