# Reuse a pass: optional, and last

Reuse looks like the largest saving while checks are slow. Judge it again after the split
and the change of machines. On one large repository it then saved less than half a minute
of waiting, for a small part of the bill and a new way to pass a real fault. Most
repositories should stop before this step.

## What can be computed instead of run

| Question | Can a tool compute it? |
| --- | --- |
| Did anything change since this passed? | Yes, if every input is known. |
| Which machine runs what, and is each check proven? | Yes. See [split](split.md). |
| Do types, formats and other fixed rules hold? | Yes, for those rules only. |
| Is the design of a process free of a bad order of events? | Yes, with a model checker such as TLA+. It checks the design, not the code. |
| Does changed code still do the right thing? | No. Its tests must run. |

## The safe kind: exactly the same code

The same files, tools, settings and image give the same result. `git rev-parse
'HEAD^{tree}'` names all files of a commit in one value. A run with equal values for all
of these repeats an earlier one. First stop the event that starts it: see
[fixes](fixes.md). Never reuse a pass of checks that depend on time, the network, live
services or unseeded chance.

## Why one check at a time is hard

A check depends on more than the files it opens:

- a file that it looks for and does not find. Creating that file changes the result, but
  file access times and import lists do not show it;
- a folder that it lists, where a new file changes the result;
- files that its child processes read, and installed packages;
- settings, the language of the system, time, the network and chance.

An import list missed an input in 10 of 90 Python test files of one large repository. A
recorder that used access times wrongly accepted most of the faults planted to test it.

If the build tool hides undeclared files from each check, as Bazel's sandbox does, use
that. Otherwise declare whole folders for each suite, and check out only those files with
`git sparse-checkout` before it runs. A missed input is then absent, so the check fails
instead of passing wrongly. On Linux, `strace -f -e trace=%file` helps to find the
folders, because it also shows files that were looked for and not found.

## Five rules

1. The fingerprint covers every input: the command, the files, the tools and the settings.
2. A pass belongs to the code that was tested, not to the newest commit.
3. Only trusted runs store passes. Their workflow and tools come from the protected
   branch. A fork, or a change that edits them, may read passes but never store them.
4. The gate checks the final combined code at merge.
5. No evidence means no pass. Each planned check needs its own result or its own valid
   stored pass.

Never store failures. If a check fails with a fingerprint that passed before, it is
unreliable or an input is missing. Run it always until the cause is fixed.

Before you build this, write the rules as a small TLA+ model and let its checker try every
order of events. Remove one rule at a time. If the checker finds no fault without a rule,
the model is too weak or the rule is not needed.

## Keep coverage true

Store each check's covered lines with its pass. Every covered file is an input, so an
edited file voids the pass. Merge stored and new lines, then apply the floor to the whole
production source. A skipped check without stored lines counts as zero.

## Introduce it in stages

1. **Shadow.** Run everything, and record what would have been reused. Any such check that
   fails is a miss: find the missing input and start the count again.
2. **Trial.** With the owner's approval, reuse passes on changes only. Keep a full run
   each night, run a random sample of reused checks again, and keep one off switch.
3. **Keep.** A miss in the nightly run or the sample turns reuse off for that check.

Count only independent, real faulty changes as evidence. With no miss in N of them, the
95% upper limit for the miss rate is `1 - 0.05 ** (1/N)`: about 3% for 100. Clean runs and
repeats of one fault add nothing. The same stages apply to any selector or model that
skips tests. Its history alone gives it no authority to waive a required check.
