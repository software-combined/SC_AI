# Measure cost and waiting time

## Count the work

- Fix the period, repositories and events first. Keep one row for each candidate and
  link its runs, attempts and jobs. Give a reason for each exclusion.
- Count each real execution once. A partial repeat can list earlier passes again: check
  the attempt, runner and times. Count every real repeat.
- Count first passes over first attempts that gave an answer. Include failed assertions
  and timeouts. Show pending, blocked, replaced and interrupted runs separately.
- Measure the wait from the push to the last required result. Include the queue, set-up,
  repeats and closing jobs. Count overlap once. Measure the time to the first useful
  failure separately.
- Report the count, the middle value (median) and the slowest 5% (p95: sorted position
  `ceil(0.95 × n)`, counting from 1). With few samples, show them all and claim no trend.

## Price it

- Apply the provider's minimum charge, rounding and rate to each job, then add. Nine
  ten-second jobs cost nine minutes if each job is rounded up to a minute.
- Keep list-price estimates apart from invoice amounts after credits and allowances.
  State the currency and price date. If a price is missing, the invoice effect is unknown.
- For cost per accepted change, include failed, abandoned and scheduled work, monitoring,
  storage, upkeep and work moved to developers. Charge a group of changes once and count
  each change in it. Spread one-time costs over a stated life. If nothing was accepted,
  give totals only.
- For the cost of one test, compare the real group with and without it. Do not multiply
  runs of the test alone, because they repeat the shared set-up.
- Never average percentages or percentiles across repositories. Compare each repository
  with its own past.

## Find what sets the wait

Follow one normal run and one slow run from push to answer. Mark which job finished last,
which command inside it finished last, and how much earlier the next one finished. If two
commands start together and take 16 and 4 minutes, a faster short one saves no time. A
small report can still wait on a slow service: check request and retry times first.

## Test a target before you chase it

If the owner sets a target, such as 99% less, first set every test time to zero. Keep the
queue, set-up, planning, transfers, required waits and rounding. If that floor is above
the target, say so, name the limit and offer the largest gain that is possible. Look for
equivalent runs to remove or jobs to join. Compare exact values: 98.9% is not 99%.

## Compare fairly

- Write down the comparison, sample size and stop rule before the first run. Do not
  repeat runs to get a better number.
- Use the same commit, tests, lock files, machine type and cache state. Alternate the two
  versions. List every difference that remains.
- Tests can grow within days. Before you use old runs, check that they ran the same tests and that
  each test took as long then. We nearly moved a job back to a small machine because its old
  runs came from before its tests had grown.
- Run both versions in the same hours. Machine speed can change during the day, so other hours
  can show a false gain or hide a real one. If you have only old runs, compare those in which a
  fixed step, such as the installation, took the same time. That shows the gain at equal speed,
  not the real wait, because more machines also bring more slow ones. So report the middle and
  the slowest of all runs too.
- Compare test names, results and skips, not only counts. A missing result is not a skip.
- Report waiting time and machine time separately. More parallel jobs can cut one and
  raise the other.
- Choose a layout on earlier runs and test it on later ones. Reject a gain that vanishes
  with a few seconds of extra set-up.
- One good pair is an observation, not a typical saving. A local gain is not a CI gain. A
  model is not proof that the hosted path works: confirm it there.
- Build a model on several runs, and check first that it gives back their real waits. One that we
  built on a single fast run promised 6.5 minutes. The middle of six real runs was 9.9.

## Keep the effort in proportion

Before a trial, estimate seconds saved × runs × useful life, less building and upkeep. A
large percentage of a small job is worth little. Stop when more proof costs more than the
likely gain, and keep the proven path. This limits optional tuning only. It never removes a
required test, review or gate.
