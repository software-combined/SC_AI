# Release on every push

The goal: a push to the release branch goes live by itself, as fast as its slowest needed
step. A person decides only where a mistake is hard to undo. The merge is the approval.

## Measure first

Take the last 15 to 20 releases. For each one, write down four times: the merge into the
main line of work, the merge into the release branch, the start of the write, and live.

- Split the total into waiting for a person, waiting for a queue, and work. Waiting for a
  person is often the largest part, and faster machines do not change it.
- List every reason that stopped a release or needed a second click. Count how often each
  one came up, and what it found. A stop that came up often and never found a fault may go. A
  rare one, such as for deleted data, proves nothing in so few releases.
- Count how often the same files are tested on their way to live: in their own pull request, in
  the promotion and in the release. The run in the promotion can go, as shown below.

## Decide what still needs a person

The user decides this. Ask once and write the answer into the repository. A useful default:

| Change | Who decides |
| --- | --- |
| Ordinary code, other scripts and workflows, dependencies | The merge |
| Access rights, and the code that grants them | A person |
| The list of stops, and the code and workflow steps that read and apply it | A person |
| Deleting, moving or reshaping stored data | A person |
| A changed release setting, a hold, an input that cannot be read | A person |

- Let the branches say the same: who may push to each one, and which check must be green.
- Read the stop list from the version that runs now, not from the change. The workflow and its
  scripts still come from the change, so a change to them needs a person too. Without both, a
  change can remove its own stop. The first release with a new list follows the old one, so
  plan one release by hand.

## A promotion is not a new change

Moving finished work from one branch to the next must not ask for the same review again.
Look for these two causes of a second full test run:

- A check that reads the text of the pull request, while a tool writes that text again. The
  check then fails after it was green.
- A new commit on the source branch while the promotion waits. Hold other merges back, or
  promote a fixed commit.

Let such a check only report when every change on the source branch had to pass it before.
Prove that from the branch rules, and test that every other branch still blocks.

Then let the promotion post the result that its files already have, instead of a new run:

- Compare the files, not the commits. The merge must leave exactly the Git tree that passed.
  Tools, settings and image must be equal too, and only a trusted run counts: see
  [reuse](reuse.md). Check labels and approvals of the promotion itself again.
- The newest result counts. A newer failure, cancel or running check starts the tests.
- An error or a missing answer starts the tests too.
- Running a failed check again must test again, not repeat the kept failure.

The release itself can take that result too, or test the files once more. The user decides, for
each environment. A second run finds a test that passed by luck and a fault in the comparison.
Without it, both can go live. We reuse the result for the test site, and the live site always
runs its own tests beside the build.

- Reuse only a full result. One for the affected parts does not prove a release.
- If the release does not find such a result, it runs all the tests. For one small change, whose own
  checks were only the affected ones, the release took 13 minutes instead of about 5. Count how often
  this happens before you change it.

## Run the slow parts side by side

Build, tests and the preview of the infrastructure change do not depend on each other. Start
them together. Let only the write wait for all of them:

- The write needs a success of the tests and of the preparation. A skipped, cancelled or
  missing test is not a success.
- The preparation changes nothing live, so a failed test only wastes the build.
- Start the build beside the short job that plans the release. A stop then only wastes a build.
  This saved about 40 seconds.
- Pack the files for the next job with a fast compressor, such as `zstd`. One build took 28
  seconds to pack with `gzip` and 3 with `zstd`.
- Look inside the preparation too. Two builds that do not need each other, such as the website and
  the server image, can run at the same time. Wait for both before you write down what goes live.
- Check the hold and the newest commit again right before the write, because time has passed.
- Execute the exact change that was previewed. Never build it again for the write.
- Let one release write at a time, and never cancel a write. If the live state changed after the
  preview, make the preview again.

In GitHub Actions a job is skipped when a job that it needs was skipped. Give each job in the
chain a condition with `!cancelled()`, and name the results that it requires.

## Replace only what changed

A server image that holds the whole code changes with every commit. Each release then swaps the
servers, even for code that they never run.

- Replay the last 20 to 30 releases. Count how many swapped the servers, and how many changed code
  that the servers run. In one application these were 20 and 4 of 25.
- Give each server its own start file that loads only what it serves. Pack that with a bundler, and
  copy only the result into the image. Leave packages with compiled parts outside the bundle, at the
  versions in the lock file.
- Name the image after its content, not after the commit. A name from the commit forces a swap.
- Compare the list of addresses before and after, and test that each one has a home. Start the packed
  server in a test, because a missing file shows only then.
- This also makes the build lighter. Releases that still swapped the servers went from about 10
  minutes to between 8 and 8.6 (three releases). The first one without a swap took 5.3 minutes.

A bundler can drop unused files only if it knows that loading them does nothing. In npm packages
that is `"sideEffects": false`. Check that this is true for each file, or the bundler removes work
that you need. In a local build this cut the code of the first page from 273 to 135 KB.

## Keep the order between parts

When one part must be live before another, such as data before the page that shows it:

1. Find out which part calls which. Read the code, do not trust the folder names.
2. Let the first part leave a small record of its live commit when it is done.
3. Let the second part compare only the files that it depends on, from that commit. Stop only
   if the first part lacks one of them. A first part that is ahead is the normal order.

A stop for "both changed" is easier to write, but it holds releases that are in the right order.

## Prove it

- Replay the old releases against the new rules. Report how many go live alone and why each of
  the others stops.
- Plant one fault for each stop that stays, and show that it still stops.
- If retries or parallel runs can write twice, model the states first.
- Time several real releases, and compare the same kinds of change before and after. One run
  proves nothing.
- Look at the slowest part again after each step. Once the parts run side by side, the tests
  usually set the wait, and a faster build changes nothing.
- Read the times in the log before you remove a step. We wanted to skip the restart of one service
  and found that it did not set the wait.
- Look for time in which nothing works. `aws cloudformation wait` looks only every 30 seconds, so
  each wait can lose that much. Look every 5 seconds, with a limit, and stop at a failed state.
  This helps only if the work ends between two looks. For one content network it saved nothing.
- Find out who sets the pace. We gave a managed server swap a faster health check and a shorter
  drain time. It took 123 seconds before and after, because the provider sets the pace. We put the
  old values back. Compare the event log with the setting before you change it.
- Count the files in the website store. `aws s3 sync` reads the whole list first, even files that
  you exclude, so it gets slower with every release. Upload the new files directly. This saved 8
  seconds. Remove old files beside a later wait, but only those that no live, cached or open page
  still uses. A rule that deletes old versions keeps the list short, but it deletes stored data, so
  the user decides.
- Measure each change before you build the next one. We expected 80 seconds from the server swap and
  the direct upload together, and got 8.
- Write down the way back: which change to revert, and how long that takes.

One large web application went from 28 minutes between merge and live, with a person who started
two steps, to about 12 minutes with none. Its promotions went from nine minutes of checks to one.
A release with a new server image took 14 to 15 minutes at first. It took 13 minutes when it used
the test result it already had (one release), and 11 to 11.5 when the two builds also ran at the
same time (two releases). It took about 10 when the build also started beside the plan (two
releases), and 8 to 8.6 with a server image that holds only the code it runs (three releases).

Report the wait from merge to live, the share that went live with no person, and the stops that
are left. Mark each number as measured or calculated.
