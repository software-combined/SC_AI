# Changelog

## scg-optimise-ci 0.5.3 (2027-01-02)

- Time limits: compare the slowest full run of each test group with its limit, and act before the group
  reaches it. Move a whole suite to the group with the most free time before you raise the limit.

## scg-optimise-ci 0.5.2 (2027-01-01)

- Local runs clean up after themselves. Each run gives its tests a temporary folder of their own and
  removes it at the end. Before, the files and caches that tests left there stayed and could fill the
  disk. The next run also removes the folder of a run that ended by force.
- Leftovers of earlier versions stay. Look in your temporary folder, for example for `ci-local-*` and
  `jest_*`, and delete them yourself when no tests run.
- The guide says what stays, and how to stop the same leak in a local runner of your own.

## scg-review 0.8.1 (2027-01-01)

- Take the required checks from the repository's own CI configuration, and name each CI check that did
  not run. The CI/CD reviewer compares both lists, so that a missed check shows before the push.
- The CI/CD reviewer also asks if later small changes will need more test time.

## scg-optimise-ci 0.5.1 (2027-01-01)

- Checks: start the tests nearest to the change first, and make sure that a stopped run ends as a
  failure. Keep line numbers out of generated files, so that a moved line starts no needless checks.
- Affected checks: find the files that make a small change select everything, cut import loops, and
  prove the choice once against the files that each test really loads.

## scg-optimise-ci 0.5.0 (2027-01-01)

- New script `ci_local.py` and guide: run the tests of a pull request on a Mac or Linux computer you
  own. GitHub blocks the merge until that exact commit has passed. An AI agent can use it from start
  to finish on the command line. The owner keeps an off switch.

## scg-review 0.8.0 and scg-subagents 0.10.2 (2026-12-31)

- Add a fifth independent reviewer for CI/CD. It uses Optimise CI/CD to
  flag wasted work and missing test or release evidence before a commit.
  [Update your hook](development/scg-review/references/setup.md#upgrade-to-five-lanes)
  with the new `cicd` lane and a model choice for each client.

## scg-optimise-ci 0.4.4 (2026-12-26)

- Releases: pack only the code that a server runs, so that other changes do not replace it. The guide
  shows how to count the needless swaps first, and what this saved in real releases.

## scg-optimise-ci 0.4.3 (2026-12-26)

- Releases: start the build beside the plan, and pack files with a fast compressor. The guide also
  names three changes that saved little or nothing, so that you can measure before you try them.
- Checks: count the processors that the longest suite really uses before you rent a larger machine.

## scg-optimise-ci 0.4.2 (2026-12-25)

- The skill is now called Optimise CI/CD, because it covers releases too. Its technical name stays
  `scg-optimise-ci`, so installed copies and links keep working.
- AWS change log: leave EC2 fleets out instead of recording them once a day. With the daily setting
  each fleet still made an entry, at four times the normal price. Count again after the daily record.
- Releases: the user decides, for each environment, if a release takes over the test result of its
  pull request or tests again. The guide says what each choice costs.
- Releases: build independent parts, such as a website and a server image, at the same time, and look
  for waits in which nothing works. `aws cloudformation wait` looks only every 30 seconds.

## scg-agent-factory 1.3.1, scg-subagents 0.10.1, scg-chat-spend 0.1.5, scg-codebase-readiness 0.1.13, scg-delivery-velocity 0.2.1, scg-n8n 0.1.2, scg-optimise-ci 0.4.1, scg-ponytail 0.1.6, scg-prototypes 0.1.7, scg-review 0.7.13, scg-security-audit 0.4.1, scg-documentation 0.1.6 and scg-finance 0.2.1 (2026-12-24)

- Name the app Softcom AI, formerly SCG Router. "Router" now means only its model-routing service.

## scg-optimise-ci 0.4.0 (2026-12-24)

- New guide for releases: a push to the release branch goes live by itself. The user decides which
  changes still need a person. Tests, build and preview run side by side, and only the write waits
  for all of them.
- The guide shows how to keep the order between two parts, such as data before its page, and how to
  stop a promotion from asking for the same review twice.

## scg-optimise-ci 0.3.2 (2026-12-24)

- The user decides where the checks run, what they may cost and which account they use. The guide
  for AWS and Azure no longer asks for a test account.
- The skill adds no approval steps of its own. It says once what a choice costs or risks.
- A coverage floor of 90% stays the default. The user can choose another. A change still must not
  lower coverage.
- `ci_cloud.py` has the option `--stop-at-failure`: the first failed part stops the others. It is off
  by default, because a red run then shows only one fault. The guide says how to choose.

## scg-optimise-ci 0.3.1 (2026-12-23)

- Before you trust the price of your own AWS machines, count what they write into the change log of
  the account (AWS Config). It can cost more than the machines, and it carries no cost tag. The guide
  shows how to count it, how to lower it, and what that costs in safety.

## scg-optimise-ci 0.3.0 (2026-12-23)

- Run the checks on your own machines in AWS or Azure in eight steps. One small script starts the
  machines, brings the results back and names the parts for the reserve. Ready files create
  everything else. Both clouds ran the same tests.
- Install the plugin in Claude Code with one line, without the Router.
- Build an image in which no test skips itself without notice, and find tests with hidden time limits.

## scg-optimise-ci 0.2.8 (2026-12-23)

- When a cloud account is full, ask again for some minutes. Then use the old provider as the reserve,
  only for parts without a verdict.
- Put the lists of packages in the name of a package store, and keep its write link away from
  pull requests.
- Tag everything, so that the bill shows the price of the checks.
- Report a part without work from the start job. Read how the newest start job ended.

## scg-optimise-ci 0.2.7 (2026-12-23)

- Plan required checks on machines at the normal price. Spare capacity is only an extra. New steps
  for AWS machines of one type at the normal price.
- Time ARM machines before you choose them, and look for missing ARM checksums and less memory.
- Look for days on which the provider refused every job, such as a pause of the account.

## scg-optimise-ci 0.2.6 (2026-12-23)

- Compare the results of a new place with the present lane commit by commit, and read both logs
  for each difference.

## scg-optimise-ci 0.2.5 (2026-12-23)

- Try each present job unchanged on a new cloud before you design a new split for it.
- Plan for mixed processors where a service does not let you choose them, and confirm a
  synthetic benchmark with your own tests.

## scg-optimise-ci 0.2.4 (2026-12-23)

- Find the changes that made tests slower before you buy a larger machine, which would hide them.
- Compare machine sizes on equal work only, because tests can grow within days.

## scg-optimise-ci 0.2.3 (2026-12-23)

- Compare before and after in the same hours. Machine speed can change during the day, and a
  model from one fast run promised a gain that later runs did not show.
- Judge machines by the slowest part of a run, because the gate waits for it.

## scg-optimise-ci 0.2.2 (2026-12-23)

- Keep a text edit from hiding a full run. GitHub drops a run that still waits when a newer
  one arrives, so an edit that took its place now runs the tests itself.
- Set waits inside tests and server starts by the slowest good run, not by a normal one.

## scg-optimise-ci 0.2.1 (2026-12-22)

- Measure how much of a test command is testing. A new script shows loading code and
  set-up beside it, for any runner that writes a JUnit report.
- Connect GitHub or Azure DevOps to AWS or Azure step by step, without stored keys.
- Stop text edits from restarting the checks, without a skipped check that counts as a pass.
- Add lessons from faster checks in four repositories: move work before you add machines, use
  every processor, and expect machines with one name to differ in speed.

## scg-delivery-velocity 0.2.0 (2026-12-22)

- Trace new tickets, completed work, closures, delays and bug shares over time.
- Compare automated tests by product and review stage. Separate builds from
  confirmed production deployments and release days.
- Start with a team report. Include dated charts, printable tables and CSV files.

## scg-optimise-ci 0.2.0 (2026-12-22)

- Start with an audit. A new read-only script ranks fixes by monthly cost and
  waiting time from the run history of any provider.
- Collect that history from GitHub Actions or Azure Pipelines with one command.
- Fix in a set order: stop needless runs, remove repeated work, split long jobs,
  then choose machines by demand. Reuse of passes is an optional last step.
- Add a check runner for any language and provider. It splits tests into equal
  parts, and its gate refuses skipped, missing, failed or outdated results. It
  also names the test files that nothing starts.
- Count a saving only if its model first matches later runs. Test an owner's
  target instead of assuming 99%. Remove old benchmark records.

## scg-security-audit 0.4.0 (2026-12-22)

- Assign one worker to each applicable area across all its targets. Queue
  the work in groups of up to three and keep a single report.
- Finish all accessible checks. Record what the person requested, the targets
  in each step and the evidence for any checks that remain blocked.
- Have a fresh reviewer check coverage separately from findings. Revisit
  missing work and review corrections before handover.
- Always save a report. Label it Draft, Partial audit, Limited review or Full
  audit. Use `--final` to check whether it meets the request. Earlier reports
  open as drafts until the new coverage records are supplied.

## scg-security-audit 0.3.1 (2026-12-22)

- Count the checked areas of each step from its own table. The summary on the
  page no longer repeats a wrong count from `report.md`. The auditor gets a note
  to correct it.

## scg-security-audit 0.3.0 (2026-12-22)

- Always hand back a report. A problem is a finding. Anything that could not be
  checked is a gap, listed with who can help. Neither holds the report back.
- Replace seven rule files with one checklist of common problems in code and
  live systems. Use any read-only access the session already has.
- Keep one lead, a subagent for each step and a fresh fact checker. Show in the
  report when the facts were not checked. The report script no longer refuses.
- Give the report a clean page with issue counts, tables and red, amber and
  green labels. It also reads well on a phone, on paper and in dark mode.
- Rate each issue by who could cause the harm, so that two audits agree. Say
  that AI agents did the audit and what it cannot prove.

## scg-codebase-readiness 0.1.12 (2026-12-21)

- Keep all 22 questions. Count C and C++ headers, managed sources and
  test projects. Show unclassified extensions and project build settings.
- Check boundary enforcement, local size limits, desktop previews, installer
  evidence and dependency restores. Keep the audit read-only.
- Require evidence, review records and linked plans for new reports. Compare
  only like measurements. Read source files one at a time for sizing.

## scg-finance 0.2.0 (2026-12-21)

- Answer simple calculations directly. Check cash timing, payment status,
  journals and control totals before recommending action.
- Find closed months without assuming period IDs. Keep posting locks and
  reported months separate. Check date differences, signs and rounding.
- Use one set of posted NetSuite movements for comparisons. Keep missing
  budgets and unverified results open.

## scg-agent-factory 1.3.0 (2026-12-21)

- Keep the project manager focused on orchestration. Specialists handle
  delivery, testing, progress pages and cleanup, even on small projects.
- Separate older combined roles on resume. If dispatch fails, hold the
  affected task and continue independent work.
- Move occasional procedures into linked guides. Assess delivery using
  time to first verified result, returns for rework and human interventions.

## scg-ponytail 0.1.5 (2026-12-21)

- Reuse tests that catch the specific regression. Strengthen weak checks.
- Check side effects before reusing code, especially when a write times out.
- Explain material limits and verification gaps without fixed comment or
  reply templates. Add seven evaluation cases.

## scg-optimise-ci 0.1.20 (2026-12-20)

- Measure what still costs time and money if tests take zero seconds.
  Check scheduling and reporting delays against representative runs.
- Keep hosted coverage separate from supplemental proof. Match reports
  to the production inventory and preserve unique defect checks.
- Verify faster local test commands and deferred fixture setup. Add ten
  cases covering cost, coverage, evidence reuse and failure handling.

## scg-optimise-ci 0.1.19 (2026-12-20)

- Count real attempts, billable work and time to a required decision.
  Test whether a 99% reduction in both cost and waiting is feasible.
- Require at least 90% production line coverage per measurable unit.
  Keep stricter gates and show that retained tests catch regressions.
- Require discoverable repository rules for coding agents. Include 23
  evaluation cases for selection, cost, coverage and release safety.

## scg-subagents 0.10.0 (2026-12-18)

- Choose models and fallbacks for task quality and reliability before cost.
- Require independent diagnosis review before high-impact fixes. Keep
  incident response and existing pre-commit checks separate.
- Refresh Artificial Analysis and Arena measurements. Show ITBench-AA
  coverage separately and flag missing or retired results.

## scg-security-audit 0.2.1 (2026-12-18)

- Continue authorised checks without read, time, assignment or usage quotas.
  Finish one company before starting the next.
- Try the approved command-line profile first. Distinguish an invitation,
  a sign-in problem, a refused read and a missing record.
- Require plain English from every reviewer. Explain the cause of each
  delay, who can fix it and how to confirm the fix.

## scg-security-audit 0.2.0 (2026-12-17)

- Compare tracked issues with source control and deployed settings for
  each company. Show what needs fixing and where evidence is missing.
- Require Step 1 (application code) and Step 2 (deployed systems) for
  every audit. Give a progress update until both steps are complete.
- Assign specialist subagents where authorised. Require a fresh reviewer
  to verify every claim and account for each planned check.
- Require a short report template and independent checks of evidence,
  ASD-STE100 writing principles and cognitive load. The final `--check`
  now requires the reviewer's reply with `--review`.

## scg-security-audit 0.1.0 (2026-12-16)

- Review source and infrastructure together or separately from one request.
  Check available connections, signed-in browsers and local tools first.
  Follow the team's source hosts, build services and cloud or local deployments.
  Use existing read access, show evidence gaps and prioritise fixes in a
  private report. Require a fresh independent check before final delivery.

## scg-n8n 0.1.1 (2026-12-16)

- Restore practical examples for inspection, expressions, node validation,
  webhooks, attachments, subworkflows, AI tools, retrieval and operations.
- Spell out package checks, signed trials, worker ordering and tag handling.
  Restore the individual checks for the original eleven scenarios and
  extend coverage for the task guides.

## scg-n8n 0.1.0 (2026-12-16)

- Add `n8n-modular-builder` for workflow questions, diagnosis, source changes,
  agents, releases and hosting. Keep the guides separate so a syntax question
  only needs the relevant example.
- Check the published version, concurrent edits, uncertain writes and paid
  calls before a run or retry. Verify the result at its destination.

## scg-review 0.7.12 (2026-12-13)

- Stop when no realistic high or critical finding remains. Fix cheap, minor
  defects or record them. Recheck blocker fixes only in the affected lanes.
- Review prose and documentation conflicts lightly. Record coverage gaps
  separately and check earlier decisions before asking again.

## scg-subagents 0.9.4 (2026-12-13)

- Keep reviewer replacements within the assigned scope and distinguish
  coverage gaps from missing mandatory checks.

## scg-review 0.7.11 (2026-12-12)

- Resume blocked reviews automatically. Retry outstanding lanes and add
  reviewers affected by later changes. Keep valid reports and retry limits.

## scg-optimise-ci 0.1.18 (2026-12-12)

- Trace parallel commands inside a slow job to find which one sets the wait.
  Check the whole job again after changing it.

## scg-codebase-readiness 0.1.11 (2026-12-12)

- Recheck targets after changes to the reason, evidence or map references.
  Show the prior commit and compare scores only for matching scopes and rules.

## scg-review 0.7.10 (2026-12-12)

- Focus correctness on caller results, quality on rules that can drift apart
  and operational review on retries and recovery. Each reviewer cites evidence
  even when there are no findings.

## scg-review 0.7.9 (2026-12-12)

- Check staged changes against documented controls in Codex and Claude Code.
  Keep the security reviewer independent and require evidence for each comparison.
  Missing required evidence still blocks approval.

## scg-codebase-readiness 0.1.10 (2026-12-12)

- Show each question's target, checks met, remaining work and evidence.
  Require an independent reassessment before confirming a target.
- Show the average to two decimal places, the scored question count and
  progress on findings. Compare previous scores on the same questions.
  Existing audit files still open.

## scg-codebase-readiness 0.1.9 (2026-12-11)

- Include all the interface review instructions in the skill's own guide,
  with a checklist, severity rules and evidence requirements.
- Keep generated Dart and native test sources out of production source counts.
- List every confirmed audit finding with its evidence, fix plan and closure check.

## scg-codebase-readiness 0.1.8 (2026-12-09)

- Check an interface flow against the repository's design guides. The readiness
  report shows ranked user experience gaps, evidence, fixes and review coverage.

## scg-chat-spend 0.1.4 (2026-12-08)

- Redesign the Codex desktop Chat spend side panel into a glanceable summary
  card and adaptive keyboard-accessible tabs (**Models**, **Calls**, **Agents**,
  and **Notes**) so narrow side panes stay readable without broken table columns.
- Simplify labels and notices into plain ASD-STE100 wording, surface missing
  price and historical overlap caveats in the top notice banner, preserve open
  subagent sections and tab selection across live refreshes, and align surfaces
  with Codex host theme tokens and Better UI spacing and shadow rules.

## scg-codebase-readiness 0.1.7 (2026-12-08)

- Question 1.2 now samples the first five boundary rules in the architecture
  guide and needs a check behind each one at level 5. An agent can miss a rule
  that only lives in a document, but it cannot merge past a failing check.
- Question 4.2 level 5 now needs a test that CI runs through every entry point
  (web, API, worker, command line), because coverage alone can be met by tests
  that check nothing. Mutation and property-based tests count as strong
  evidence, never as a requirement.
- Question 5.3 says what counts as checked after release: a health check after
  each deploy or an error-reporting tool. A release guide alone does not count.
- The recon map records the boundary rules with the check that enforces each,
  and the entry points that no test uses. Boundary rules come from the
  architecture guide the root `AGENTS.md` links first, and a check that covers
  only part of a rule is `partial`. An entry point is a program that starts on
  its own, counted once per kind in each app or package, and a test counts only
  if pull requests trigger the CI job that runs it.
- The standard adds a pinned runtime version and a testing guide that shows how
  to run one test or one area.
- `measure.py` reports mutation tests, property-based tests, pinned runtime
  versions (`toolchain_pin`) and warnings that fail the build
  (`warnings_as_errors`). It now finds NetArchTest, BannedApiAnalyzers, C#
  nullable types, `dotnet build`, `dotnet test` and `dotnet format`, and reads
  `Directory.Packages.props` and `dotnet-tools.json`.
- Earlier scores of 5 on 1.2 and 4.2 may now be 4. The level descriptions of
  the other questions are unchanged, but the clearer evidence for 5.3 and 7.1
  can move their scores.

## scg-optimise-ci 0.1.17 (2026-12-07)

- Check whether work needs to run before making it faster. Record compute in the
  provider's billing unit, count cancelled and superseded runs, and report cost
  with elapsed time.
- Add guidance for checks that repeat across pull request, push, schedule and
  release events, for reusing a verified tree on promotion, and for cancelling
  superseded runs.
- Note that removing work off the critical path saves compute, not feedback
  time. Count the serial tail of gate jobs, and report deliberate holds apart
  from failures.
- Skip setup only from a proven empty plan bound to the execution fingerprint.
  Fetch only what a job needs.
- Pack small jobs when setup dominates, balance them by measured duration and
  size each runner for its job.
- Seed expensive shared test state once per fixture scope and copy it per test.
- Add rules for pruning tests that give no independent evidence, with owner
  approval and a check that the retained test fails when the behaviour breaks.
- Limit shared cache writes to trusted runs, and run new selectors in shadow
  before they may skip tests.

## scg-review 0.7.8 (2026-12-02)

- When a prepared merge cannot reuse approval, `status` and the blocked hook
  show `merge carry-over refused: <reason>`.
- A `BLOCK` receipt for the merge tree or an incoming commit in any receipt
  folder of the repository now stops merge reuse.
- Add an optional `merge_reuse` block in the hook `config.json`. It is off by
  default. It can accept older receipts for incoming commits, receipt-less
  incoming merges and clean overlaps that are exactly Git's conflict-free
  merge, and a stable repository ID that keeps receipts after a folder move or
  a worktree removal. Merge drivers and non-standard `merge` attributes stop
  this proof.
- The secret scan now refuses a `.gitleaks.toml` or `.gitleaksignore` that is
  already in the staged tree or that is a broken symbolic link in the
  worktree, not only a newly staged file.

## scg-delivery-velocity 0.1.2 (2026-11-29)

- Review by a second person is no longer a rated signal. The share of pull
  requests that no other person approved stays as a fact on the pull request
  card, and the skill does not suggest a second reviewer unless asked.
- The report has a "Benchmarks used" table with each metric's good and bad
  limits and their source. Metrics without limits say "Set your own".
- The skill forbids setting a ticket's kind with a keyword list or a script.
  Each ticket is judged on its own, or its kind is left out.
- To roll back to 0.1.1, first copy the `independent-review` entry from the
  0.1.1 benchmark into your own copy. The 0.1.1 script needs it.

## scg-delivery-velocity 0.1.1 (2026-11-29)

- Two repositories with the same short name no longer share one output file.
  The code lane names each file `code-<owner>-<repo>.json`, and `merge.py`
  stops when two repositories name the same file.
- When a delivery source is read in part, the counts of production runs by
  trigger and of releases by person show as not checked. Before, they came
  from the part that was read.
- A gap that says the platform does not hold a thing, such as the date an
  item entered a board column, now shows under "Not checked" in the report.
- `code_stats.py` takes `--out` and writes UTF-8. A `>` redirect in Windows
  PowerShell 5.1 writes UTF-16, which `merge.py` cannot read.
- The time zone message and the skill say to install `tzdata` for all users.
  A copy in the user's own folder is not seen when Python runs with `-I`.

## scg-optimise-ci 0.1.16 (2026-11-29)

- Add rules for flaky tests: a fail-then-pass counts as a failure, a change
  never lands on a retry, and failure reports name the test, the assertion
  and a reproduce command.
- Prefer recorded test inputs over a hand-kept map when selecting affected
  checks. Checks with untraceable inputs always run, and code coverage alone
  does not count as a record of file reads. Compare selection with an existing
  full run to find missed checks.
- A rerun can replace infrastructure loss, never a test failure on the same
  candidate.
- Verify the combined tree in a merge queue or batch, and re-verify after a
  failing change is removed.
- Add a checklist for assessing outside CI tools before relying on them.
- Reorganise the skill: the "If" sections come together, followed by the two
  sections that apply to every change. Cache setup rules now sit in one
  section; the result-reuse rule still applies to every change. Benchmarking
  has subheadings.

## scg-delivery-velocity 0.1.0 (2026-11-28)

- New plugin with the `delivery-velocity` skill. It assesses how well a
  development team delivers and whether its working method is sound, for a
  period the user picks. It counts deployments, releases, completed tickets
  and code changes for each week, on any code host, tracker or pipeline, and
  never changes them.
- The scripts do every count and every share: `code_stats.py` measures lines
  for each week and author from a full Git clone, `merge.py` counts the
  collected records into weeks, and `build_report.py` rates them and builds
  the report with the trend against earlier runs. A record counts once, a
  rebase or cherry-pick copy of a commit is left out, and a week that a
  source does not reach shows as not checked, never as zero.
- The benchmark file is the owner's to edit. It ships with thresholds for
  deployments to production, releases, lead time and change failure rate.
  They come from the DORA 2024 performance levels, read from a published
  copy of the report's table and not from the report itself, which the
  authoring session could not read. The file says so and gives the date of
  the check. Every other threshold is left for the owner to set.
- A second agent checks the facts again at the source, by a different method
  where the platform allows, before the report is built.
- The report shows an overall band, up to three actions, and one card for
  each metric and signal in four groups: Speed, Delivery, Quality and Ways of
  working. Each card keeps its evidence behind a closed control.
- The report can name people or show them as Developer A, B and so on. An
  anonymised build stops if any text still holds part of a name or an email
  address.

## scg-codebase-readiness 0.1.6 (2026-11-28)

- The standard names the screen design guide `UI-UX.md`, the name that
  `measure.py` recognises. It named `UX-UI.md`, which the measure misses.

## scg-codebase-readiness 0.1.5 (2026-11-28)

- Question 3.2 now checks the core guides. Rules, architecture, patterns and
  testing guides are always needed. API, screen design, data and database
  guides are needed only when the repository has those parts. The standard
  lists each guide and when it is needed. The documentation lane records each
  one as present, missing or not needed. A guide the repository does not need
  is never a gap.
- Question 2.4 no longer counts a document about product decisions, rather
  than how screens look and behave, as screen design rules.

## scg-review 0.7.7 (2026-11-27)

- Reuse current review receipts for a clean prepared merge when every incoming
  commit has approval, the branches changed disjoint paths, and the staged tree
  matches the expected result. Receipts now bind to the Git repository, so a
  reused checkout path cannot transfer approval. The merge workflow still runs
  the pinned secret scan and project checks.

## scg-chat-spend 0.1.3 (2026-11-29)

- Show spend recovered for older Codex chats. Identify charges that may overlap
  with existing records and show where exact values are still unavailable.

## scg-chat-spend 0.1.2 (2026-11-27)

- Cross out known API equivalent subscription amounts and label included usage.

## scg-codebase-readiness 0.1.4 (2026-11-26)

- Ship the measurement and report scripts with Router installations and updates.

## scg-chat-spend 0.1.1 (2026-11-26)

- Show reported charges by requested effort, direct subagent model costs and
  a separate split of request attempts with unknown dollar costs.
- Explain the figures, coverage limits and source links in the panel.

## scg-chat-spend 0.1.0 (2026-11-26)

- Add a native Codex conversation tab with the local Router total and model breakdown.

## scg-subagents 0.9.3 (2026-11-25)

- Match Claude picker compatibility IDs to the requested provider model when
  listing or starting router workers. Existing direct-ID listings still work.

## scg-codebase-readiness 0.1.3 (2026-11-25)

- Add question 2.4, interface consistency: one design rules document that
  `AGENTS.md` routes screen work to, one theme for colours, spacing and type,
  shared components on every screen, and a check against hard-coded colours.
  It is not applicable to a repository with no screens. The audit now has
  22 questions.
- `measure.py` reports screen files, theme files, hard-coded colours outside
  the theme, design rules documents and whether an entry file links to them
  (`ui`).

## scg-codebase-readiness 0.1.2 (2026-11-24)

- Check that the repository root holds only entry, licence, configuration and
  build files (`layout.root`), as part of the domain split question (1.1).
- Check that plans sit under `plans/<domain>/<subdomain>/` with a
  `PLAN_RULES.md` template, an index and a status on every plan
  (`layout.plans`), as part of the documentation structure question (3.2).
- Write the fix plan as plan files in that format, with a `PLAN_RULES.md`
  template to copy into a repository that has none.

## scg-codebase-readiness 0.1.1 (2026-11-24)

- List guides that no other document links to (`unlinked_documents`), so the
  audit sees whether every guide can be reached from an index.
- Find Azure Pipelines kept in `.azure/pipelines/` or `.azuredevops/`, so a
  repository that builds there no longer reads as having no CI.
- Record the second score check in `verification.secondCheck` even when it
  changes nothing, and show it in the report.
- Read branch policies, pipeline runs and pull requests on Azure DevOps with
  read-only `az` commands. If `git fetch` cannot sign in, never pass a token:
  carry on and say the branch may be behind.

## scg-subagents 0.9.2 (2026-11-24)

- Point the router operations link in the tool guide at the Router diagnostics
  page, which holds request identity and failure evidence.

## scg-optimise-ci 0.1.15 (2026-11-24)

- Link the complete source and layout comparison and the Windows suite split
  to a fixed commit, so the links keep working after the Router docs drop
  those evidence pages.

## scg-codebase-readiness 0.1.0 (2026-11-23)

- New plugin. The `codebase-ai-readiness` skill audits one repository against
  the standard for an AI-optimised codebase: 21 questions in seven dimensions
  (structure, consistency, documentation, verification, safe delivery,
  contracts and API, and hygiene). Security is left to the dedicated security
  review. The standard is proportionate: it rewards structure where it earns
  its keep, not layers for their own sake.
- A fresh subagent checks the draft scores against the evidence before the
  report is built. The main agent decides each change and records it.
  A second fresh subagent looks again at questioned, red and top-action
  scores. Each role names a model for Claude Code (Opus, Sonnet, Haiku) and
  Codex (Sol, Terra); other clients ask the user.
- Git runs only in the user's own working copy or a fresh clone, because a
  copied repository folder can carry settings that make Git run programs.
- Recon maps the repository in three lanes (code, documentation, verification
  and delivery) with a fixed return schema, so two runs split and merge the
  same way. Small repositories need no subagents.
- `measure.py` reads tracked files only, disables fsmonitor and optional locks,
  and reports values it cannot measure as null, never zero.
  It also lists lockfiles, the dependency update tool, unpinned CI actions,
  example settings files and API schema files. Settings signals are scoped
  to the audited unit plus files that serve every unit.
- `build_report.py` writes one self-contained HTML report with the Software
  Combined colours, light and dark modes, and a phone layout. The report
  shows the score check: who checked, how many scores held, and each change.

## scg-review 0.7.6 (2026-11-23)

- Launch all four review lanes at once. Wait and launch a lane later only
  when the runtime refuses another child for a concurrency limit.

## scg-agent-factory 1.2.0 (2026-11-23)

- Require the project manager and every owner to read this skill and the roster
  at each start, resume and compaction. Name the acting owner in each
  acknowledgement and route the work to it.
- Pause until work returns a result, question, handover or failure, with one
  long safety timeout to catch a silent hang, instead of polling. Tell the
  human only when something changes. Use default or high effort for coordination turns when
  none is set; the human keeps the model choice.
- Check shared machines, sign-ins, ports and devices before dispatch. Owners
  send access blockers to the project manager, who asks the human once.
- Add a read-only evaluation script that summarises Factory chats from local
  Codex run records and flags waiting, review-heavy, maximum-effort,
  owner-asked-human and skill-not-read patterns.

## scg-review 0.7.5 and scg-subagents 0.9.1 (2026-11-14)

- Explain direct native handoff discovery, expected canonical call records,
  accepted child handles and waiting. Keep valid completed review lanes for an
  unchanged frozen scope and require the full reports before approval.
- Match structured model and effort fields to a complete assignment before
  dispatch. Preserve model policy, lane independence and every review gate.

## scg-review 0.7.4 (2026-11-13)

- Support separately owner-approved non-secret findings bound to the repository,
  exact scanner location and staged-file hash, with visible adjudication counts.
- Keep the pinned full staged scan, override rejection and independent review.
  Invalid approval data, new findings and changed source still block commits.

## scg-subagents 0.9.0 (2026-11-11)

- Refresh model evidence and prices for Artificial Analysis Intelligence Index
  v5.0.1, with current snapshots, workload scores, latency and source dates.
- Add Ember, Wonder, GPT-6.1 Sol/Terra, Gemini 4, Kimi K3.1 Pro and Fable 5.2
  to the task-specific choices. Keep unmatched versions and efforts unranked.
- Refresh workload fallbacks and planning advice. Preserve historical security
  evidence and the separate installed pre-commit reviewer policy.
- Add self-contained roster guidance for all owner roles, with separate design
  taste and implementation checks, role-specific effort, worker scope and qualification.
- Compare measured Sol high/xhigh and Terra high configurations separately;
  keep endpoint pricing, benchmark costs and actual usage distinct.

## scg-agent-factory 1.1.0 (2026-11-11)

- Design the whole team at setup from the whole product vision, in five steps:
  understand the vision, list the work, give each write area one owner, decide
  who works now and record the team plan in the roster.
- Give a clear rule for when the project manager hands work to owners. Work in
  an owned area always goes to its owner, starting a `planned` one. Two or more
  unowned areas with continuing ready work each get an owner. Owners are drawn
  around what they write, each code writer in its own worktree.
- Record later owners as `planned`, start them on their event, split an
  overloaded owner by write area and park a quiet one rather than deleting it.
- Route features across disciplines as backlog cards that owners slice, with
  a video game example.
- Check every roster chat exists on resume and mark missing ones `not created`.
  Save the plan before creating an owner, because it starts from saved state.
- Add team-plan and stale-roster stages to the continuity check.

## scg-agent-factory 1.0.0 (2026-11-10)

- Give the human one trusted contact. The project manager acknowledges and
  records each request, answers status from current records, separates checked
  facts from owner reports, says what is not done and closes each request.
- Add one small team board for requests between owners. It holds open requests
  only, stays within ten short entries and needs no reading by the human.
  Owners use it to reach the project manager, including for human questions.
- Add team-board, status-answer and human-message stages to the continuity
  check. Give owners the board location in their brief and recovery text.

## scg-agent-factory 0.4.1 (2026-11-05)

- Route human questions from Factory owners and helpers through the project
  manager in Codex and Claude Code. Keep required permissions and safety
  escalation intact, and continue independent work while an answer is pending.
- Carry the rule into owner instructions. On resume after compaction, have the
  manager name the current-state source and require a fresh read.

## scg-optimise-ci 0.1.14 (2026-11-04)

- Prove split jobs preserve the complete verification plan and execution counts.
  Check per-job tools and inherited selection variables in nested checks.
- Require valid, matching report fingerprints and actual job results. Validate
  partial reruns without accepting stale success or missing execution evidence.

## scg-agent-factory 0.4.0 (2026-11-03)

- Start from the project's instructions, existing owners and current work.
  Adapt ten optional role templates, combine responsibilities and reuse records.
- Give each owner an explicit role and a recovery instruction in the project's
  loaded rules. Read current facts afresh after compaction, preserve valid human
  reassignment and verify client recovery.
- Add role-setup and compaction cases to the existing continuity check without
  imposing role folders, model choices, new approval rounds or a fixed team.

## scg-agent-factory 0.3.2 (2026-11-02)

- For projects with several active workstreams, the project manager normally
  delegates substantial execution to existing owners and stays available for
  coordination and human decisions. Short tasks can remain with the manager;
  routine updates need no relay, and existing approval gates still apply.

## scg-agent-factory 0.3.1 (2026-11-02)

- Use `{Project name}: Project manager` for the human's single point of contact.
  Rename existing chats in place and preserve their identity and shared state.
- Start with one manager. Add persistent owners only for distinct continuing
  work, with optional role examples for software and other project types.
- Keep direct collaboration, independent review and existing authority gates
  while choosing suitable workers without a fixed management hierarchy.

## scg-optimise-ci 0.1.13 (2026-11-01)

- Screen process, worker and cache candidates on the target platform before
  expanding proof work. Keep local measurements separate from CI claims.
- Check instrumentation precision before enabling compilation or runtime caches;
  preserve exact coverage with the tool's supported opt-out.

## scg-agent-factory 0.3.0 (2026-11-01)

- Bundle the shared project progress template, blank records and offline HTML
  builder. Use one maintained page for continuing projects without another skill.
- Put human questions first. Use plain language, three views, short work cards
  and optional technical details for people with little software knowledge.
- Keep build, availability and human checks separate. Reject sample records for
  real reporting and require a dated, named human check for completion.
- Keep existing owners for tracker-only work. Refresh from the owning records
  at milestones and commits; retain chat for questions and urgent faults.
- Make the orchestrator verify cleanup at milestones. Remove only safe,
  task-owned worktrees, branches, temporary builds, caches and helper processes.

## SC_AI source transition

- Update canonical source links to SC_AI; preserve plugin and marketplace IDs.
- Remove private evaluation paths from Ponytail maintenance guidance.
- Release versions: scg-documentation 0.1.5, scg-review 0.7.3, scg-prototypes 0.1.6, scg-optimise-ci 0.1.12, scg-ponytail 0.1.4, scg-agent-factory 0.3.0, scg-subagents 0.8.1, scg-finance 0.1.4.

## scg-optimise-ci 0.1.11 (2026-11-01)

- Separate test assertions from import, worker and application startup costs.
  Keep aggregate phase time distinct from elapsed time and retain isolation gates.
- Audit observed cache restores, saves, scope and net setup cost before changing
  cache policy or adding recurring warm-up jobs. Account for managed cache services.

## scg-agent-factory 0.2.2 (2026-11-01)

- Remove mandatory allowance ledgers, allocations, usage reconciliation and
  stops caused by internal estimates. Explicit user and host/project limits remain.
- Use the host's subagent tools directly without calling another skill or
  requiring the Subagents plugin.
- Update the handoff check and entry prompts to preserve ownership, authority
  and required reviews without internal budget accounting.
- Organise the method around durable owners and closed feedback loops. Remove
  repeated setup and fixed failure counts; keep evidence-based retry decisions.

## scg-agent-factory 0.2.1 (2026-11-01)

- Keep one current outcome record across handoffs and resumes. Recheck current
  ownership and remaining allowance before work or subagent dispatch.
- Separate human-set hard caps from internal estimates, retain consumed
  allowance, and add a synthetic continuity acceptance check.
- Settle active subagents, pending results and exclusive resources at handoff.
  Test moved-record recovery, contradictory-state holds and stale-result handling.
- Reconcile shared consumption in one project allowance record, serialize record
  updates, define checkpoints, and test refusal after the work-cycle cap.

## scg-review 0.7.2 (2026-11-01)

- Make fresh POSIX setup restore executable hook permissions and validate the
  copied adapter before activation, even when a plugin cache loses file modes.
- Reject a changed scanner before running it. Check receipt scope again after
  chained hooks, including the final commit-message hook.
- Gate automatic merge commits and preserve the repository's merge hook.
- Bind receipts to the reviewed base commit and staged tree. Retain old receipt
  files, require a new review after the adapter refresh, and validate exports
  against Git's recorded commit operation, including the replaced HEAD for amendments.

## scg-agent-factory 0.2.0 (2026-10-31)

- Define a persistent project orchestrator and multiple role owners, each
  responsible for an area end to end. Reuse role chats and saved project state
  across features and sessions; keep temporary helpers bounded.
- Require `{Project name}-Orchestrator` for the main task/chat and
  `{Project name}: {Role}` for other persistent roles. Verify actual renames.
- Share project limits across role agents and helpers. Keep method advisers
  separate from the project's required pre-commit review procedure and models.

## scg-agent-factory 0.1.0 and scg-subagents 0.8.0 (2026-10-31)

- Promote the AI Agent Factory Method to its own top-level `scg-agent-factory`
  plugin. Install it with `codex plugin add scg-agent-factory@scg-agent-plugins`
  or `claude plugin install scg-agent-factory@scg-agent-plugins --scope user`.
- Move the skill out of Subagents so each client discovers one copy. Subagents
  remains a separate helper capability, used only when the factory delegates.

## scg-subagents 0.7.0 (2026-10-31)

- Add `ai-agent-factory-method`. One agent owns a measurable project outcome
  through observe, reproduce, decide, change, verify and recover cycles under
  authority, limits and acceptance set by a human owner. It reuses the
  project's backlog, checks, reviews and release path, and grants no
  production, recurrence or paid-operation permission.
- Resolve routine implementation choices within authority. Answer policy and
  taste questions from recorded precedent as decided, returned or held for the
  human owner. Retry only with a changed hypothesis, and stop at a finite
  no-progress limit.
- Test models on identical tasks before giving more autonomy or switching;
  keep task contracts separate from provider adapters.

## scg-optimise-ci 0.1.10 (2026-10-31)

- Distinguish source-only, layout-only and bundled comparisons. Preserve added
  regressions, declared platform skips and active verification on supported platforms.
- Bind runtime evidence to the executing process and account. Measure complete
  endpoints and report actual results separately from conservative sensitivity models.
- Keep correctness repairs separate from invalid measurements and finite sampling budgets.
- Link the complete Router source and layout comparison with its recorded results
  and limitations; retain the earlier below-threshold and failed comparisons.

## scg-optimise-ci 0.1.9 (2026-10-31)

- Diagnose repeated timeout waits in offline tests. Keep replacement fixtures
  narrow, restore their state and reject unintended live service calls.
- Distinguish a fixture optimisation from an unrelated benchmark correction.
  Preserve assertions, observed case outcomes and real integration coverage.
- Add the bounded Router fixture comparison: 31 cases finished 101.537 seconds
  sooner with matching observed outcomes. The complete comparison failed its
  source-limit check, so no complete-verification or whole-CI saving is claimed.

## scg-optimise-ci 0.1.8 (2026-10-29)

- Choose parallel boundaries from measured duration and required account,
  profile or service isolation, rather than test counts alone.
- Link the bounded Windows suite comparison: 31.5% lower median pipeline
  elapsed with matching executed verification and 6.7% more aggregate runner
  time. Two samples per layout describe that cohort, not typical savings.

## scg-optimise-ci 0.1.7 (2026-10-27)

- Cache downloads and toolchains rather than test outcomes, leaving result
  reuse to the existing equivalence rule. Prefer the platform's own cache
  switch, key it on the files that resolve the downloads, and verify one cold
  and one warm run of the same revision.
  A cache that changes resolved versions, hides a failed install or lets a
  required check skip is a defect.

## scg-subagents 0.6.4 (2026-10-27)

- Distinguish Codex native tools from the exec-only `ALL_TOOLS` catalogue.
  Check current definitions and direct-call evidence before reporting missing
  delegation tools or proposing an app restart or replacement chat.

## Domain organisation (2026-10-24)

- Group plugin source under development, finance, documentation and agents.
  Add domain pages for sales, operations, customer success and support, linked
  to their shared department skills.
- Preserve plugin names, skill names and installed paths. Read both domain
  folders and older flat bundles; keep retired updater scripts out of releases.
- Update source links in scg-review 0.7.1 and scg-subagents 0.6.3.

## scg-optimise-ci 0.1.6 (2026-10-24)

- Apply proportionate verification to small plugin content updates. Derive
  complete plugin checks from ownership and consumers; retain format, manifests,
  public content, package, installation, delivery and applicable platform checks.
- Share conservative selection locally and in CI. Retain full checks for
  executable, mixed, shared, policy or uncertain changes, and preserve required
  checks, secret scans, reviews and release gates.
- Confirm actual selection without treating one run as typical performance proof.

## scg-optimise-ci 0.1.5 (2026-10-24)

- Scale optimisation and benchmark effort to likely absolute savings, run
  frequency, feedback value, risk and ongoing maintenance across repositories.
- Start with existing timing and execution reports. Expand proof only to resolve
  uncertainty that could change the decision; stop when further effort outweighs
  the likely benefit. Preserve tests, checks, reviews and release gates.
- Record this tradeoff beside the Router benchmark without changing its results.

## scg-optimise-ci 0.1.4 (2026-10-24)

- Compare isolated test workers within an existing runner. Preserve fixture
  groups, case order and duplicate executions; account for fixture skips and
  fail on unexplained missing cases or reports.
- Check effective runtime inputs changed by setup tools. Separate the changed
  job's duration from setup and unrelated-job variation when reporting totals.
- Diagnose test failures before replacing samples. Restart both arms after a
  source or fixture correction.
- Add the Router's controlled worker-count benchmark: 9.4% lower median runner
  time and 29.7% lower median elapsed time, with matching execution records.
  Retain all attempts, exclusions, native fixture proof and measurement limits.

## scg-optimise-ci 0.1.3 (2026-10-24)

- Apply the method to existing repository boundaries or full verification.
  Add complete-command cleanup timing, joined concurrency measurements and
  real child-process failure and cancellation checks.
- Preserve standalone preparation, required builds and target configuration.
  Bind provisioning to the execution plan and distinguish verification scope
  from artifact rollout, with actual builder and runtime readback evidence.
- Retain Router as the only benchmark, with its recorded results and limits.

## scg-optimise-ci 0.1.2 (2026-10-23)

- Replace the historical Router comparison with three samples per layout
  against identical source, tests and pinned Python versions.
  Publish each run, discovery digests, test/skip totals, runner use and limits.
- Separate preliminary runs after floating runtime selectors resolved differently.
  Teach finite sampling, actual environment checks and separate comparison cohorts.
- Keep elapsed time distinct from runner use and test inventory distinct from
  line or branch coverage. Preserve the existing verification and release gates.

## scg-optimise-ci 0.1.1 (2026-10-23)

- Apply the measured method across languages, build tools and CI providers.
  Inspect the critical path, actual input dependencies, acceptance results,
  runner capacity and timeout boundaries before changing the job graph.
- Record the actual tested checkout and tree, separate waiting time from
  runner use, and collect Git change states separately for affected checks.
- Retain Router CI as the only benchmark, with one successful sample per
  candidate and explicit limits on savings and reliability claims.

## scg-optimise-ci 0.1.0 (2026-10-23)

- Package the measured CI optimisation skill for Codex and Claude Code.
  Preserve required coverage and release gates, compare equivalent workloads,
  and keep elapsed time separate from aggregate runner use.
- Include the Router acceptance example: one successful before/after sample
  reduced elapsed time from 14m 18s to 9m 27s with all checks retained.
- Use router-managed delivery with no separate updater or schedule.

## scg-review 0.7.0 and scg-subagents 0.6.2 (2026-10-22)

- Add a mandatory, model-agnostic security reviewer for Codex and Claude Code.
  Trace changed trust boundaries, check the strongest defense, and independently
  verify surviving candidates. Keep source reasoning distinct from observed results.
- Require four lane identities and owner-selected security model preferences.
  Three-lane configurations need the documented explicit migration; plugin updates
  preserve local settings. Narrow adversarial review to operational failures.
- Adapt Cloudflare's source-first security method without its full audit fleet,
  target-code execution, coverage ledgers or additional dependencies.

## scg-prototypes 0.1.5 and scg-subagents 0.6.1 (2026-10-19)

- Remove environment-specific cloud and finance account details from the
  public plugins. Prototype publishing now requires a separate private channel
  config and fails closed when the bundled blank template is selected.

## scg-review 0.6.1 (2026-10-17)

- Export a sanitized review record for the current committed tree, including
  lane identities and repository-scoped verification links. Reject dirty,
  missing, expired, blocked or mismatched evidence. The local review gate
  retains its existing authority; an export creates no new approval.

## scg-review 0.6.0 and scg-subagents 0.6.0 (2026-10-15)

- Make pre-commit review model agnostic. Each machine owner sets ordered
  `review_models` preferences in their local Git hook configuration, with no
  shared model, provider or effort defaults. Client profiles keep Codex and
  Claude Code choices separate; read them with `scg-review-state models --client <client>`.
- Preserve simplification, independent lanes, the pinned secret scan, required
  checks, bounded fallbacks, identity records and exact-tree approval. Existing
  adapters need the documented refresh; owners supply their own model choices.

## scg-ponytail 0.1.3 (2026-10-15)

- Make Dietrich Gebert's Ponytail attribution visible in the skill and the
  repository's third-party notices. Preserve the original MIT licence.

## Public source metadata (2026-10-15)

- Point plugin repository links to the clean public source. Versions: scg-documentation 0.1.4, scg-finance 0.1.3, scg-ponytail 0.1.2, scg-prototypes 0.1.4, scg-review 0.5.2, scg-subagents 0.5.22.

## scg-subagents 0.5.21 (2026-10-14)

- Select truthful gateway model IDs; retire hashed Claude aliases.

## scg-ponytail 0.1.1 (2026-10-08)

- Include affected callers, tests, fixtures, configuration and exports when
  defining a change's scope, so a small edit still completes the task.
- Preserve existing architectural boundaries, interfaces and conventions
  during simplification. State material checks not completed and remaining
  risks in the final response.
- Retain the conditional shared-function fix, total-complexity guidance and
  risk-based verification requirements.

## scg-review 0.5.1 and scg-subagents 0.5.20 (2026-10-07)

- Resolve Codex child model reports from the installed router's bounded
  request evidence, using exact child and parent IDs and assignment times.
  Keep provider-reported identity separate from requested effort and from
  independent attestation. Missing evidence stays unverified; a known mismatch
  still invalidates a review. Older routers and other clients keep the existing
  unverified fallback. Review order, model selection and approval gates stay put.
- Document the current V1 tool schema without assuming V2 task names or
  fork arguments exist. A zero-paid real-client probe checks the ID mapping.

## scg-ponytail 0.1.0 and scg-review 0.5.0 (2026-10-01)

- Add the dedicated Ponytail plugin for Codex and Claude Code, with one
  shared skill adapted from Ponytail 4.10.0. Preserve the supplied simplicity,
  correctness and safety guidance, MIT licence and maintenance evaluation.
- Remove the older Ponytail copy from SCG Review. The simplifier and every
  review lane now read the installed `scg-ponytail:ponytail` skill at the path
  resolved by the active client. A missing, disabled or unreadable dependency
  blocks review; model routing, secret scanning and exact-tree approval remain.
- Deliver the new plugin through the existing SCG marketplace and router
  update path. Install Ponytail before updating Review when migrating a host.

## scg-review 0.4.20 and scg-subagents 0.5.19 - 2026-10-01

- Codex agents no longer pick handoff tools by the recipient's provider. When
  `collaboration_plaintext` handoff tools are offered, use them for every
  subagent assignment, message and follow-up, whatever the recipient;
  otherwise use the `collaboration` tools. Keep passing model and effort
  explicitly; external children need `fork_turns="none"`. The same wording
  works on routers before and after the change that shows native GPT parents
  only the plaintext tools. Reviewer selection and approval still follow
  the bundled policy.
- Drop the advice to correct a refused handoff on the next turn: the refusal
  ends the parent turn and never reaches the model. Report the delivery
  blocker instead.
- Claude Code parents now read their own tool-guide section instead of the
  Codex collaboration tools. It covers Claude and router models, follow-ups
  with SendMessage and foreground runs. `router_worker.py --list` now prints
  each model's router listing id for agent definitions, and a `fable`
  subagent inside a worker stays on the worker's model.

## scg-review 0.4.19 and scg-subagents 0.5.18 (2026-10-01)

- Every Codex review pass now has automatic availability fallbacks. OpenRouter
  Sol remains preferred at high; Flash and GLM provide the lane-specific cheaper
  alternatives at max, followed by native Sol at high. Astra is excluded.
- Check key-scoped availability and supported effort before spending a call.
  Skip remaining OpenRouter candidates after a shared provider failure; a shared
  Codex handoff failure stops dispatch. Limit each pass to two fallback dispatches
  and retain blocking findings through substitutions and adjudication.
- Qualify the cheaper models on role-specific synthetic defects and clean controls:
  six completed paired-case calls plus one incomplete call, US$0.012934 total,
  within the 12-call, 4,096-output-token and US$5 pilot caps. Full staged-file
  coverage, independent lanes, secret scanning, tests and exact-tree approval
  remain required. The Windows hook and receipt format are unchanged.

## scg-review 0.4.18 and scg-subagents 0.5.17 - 2026-10-01

- The parent now explicitly selects each fresh or partial-history child's model
  and effort. Full native history inheritance is a deliberate choice, and a
  model label in a brief never selects a serving model.
- Codex pre-commit guidance gives the complete plaintext dispatch for
  `openai/gpt-6.1-sol` at `high` with `fork_turns="none"`, including later
  assignments. GPT through OpenRouter is an external recipient even when the
  parent uses GPT. Native subscription GPT is a different provider route.
- An unsafe handoff refusal can end the parent turn. Correct it once on the
  next user turn through plaintext with the same model and effort; it does not
  show an OpenRouter outage or justify requesting native reviewers. An encrypted
  file path cannot repair delivery. Review lanes and approval gates stay unchanged.
- Run the SCG pre-commit review gate on native Windows. `setup.py check` and
  `install` no longer refuse the platform, so Windows gets the same
  staged-tree receipt gate, commit-msg check and hook provisioning as macOS
  and Linux, through the one shared adapter.
- The hook helper runs on an interpreter recorded in `config.json` as an
  absolute path. Windows defaults to the Python runtime shipped by the router
  (`%USERPROFILE%\.codex\mixed-model-router\runtime\python\python.exe`, or
  `ROUTER_HOME` when set) and never searches PATH: a missing runtime blocks
  setup rather than falling back. macOS and Linux keep the historical
  `python3` when the setting is absent, so an existing installation and its
  config bytes are unchanged. An explicit `interpreter` must be absolute and
  is probed before anything is written. Configurations record absolute
  interpreter paths as UTF-8, so paths containing non-ASCII characters work
  through the Bash shims.
- The Git-for-Windows Bash shims read that interpreter, so `pre-commit`,
  `commit-msg` and `bin/scg-review-state` work on Windows. A repository hook
  is chained through Git's hook runner on Windows, preserving its declared
  interpreter and its ability to reject a commit.
- The adapter's end-to-end tests now run on `windows-latest` as well as Linux.
  Tests that need a POSIX scanner stub stay POSIX-only; the portability
  module covers the scanner on both.
- Refresh the installed adapter before the next review. `setup.py check`
  compares every installed file with the bundled bytes, so copy the files it
  names (`pre-commit`, `commit-msg`, `bin/scg-review-state` and
  `lib/scg_agent_git_hooks.py`) and re-run the check. Keep `config.json`, the
  repository's `core.hooksPath` and the review receipts as they are.

## scg-review 0.4.17 and scg-subagents 0.5.16 - 2026-09-30

- At the owner's request, every pre-commit review pass in Codex now requires
  GPT-6.1 Sol through OpenRouter, `openai/gpt-6.1-sol`, at `high`, replacing
  `xiaomi/mimo-v2.6-pro` at `xhigh`. The requirement stays exact: there is no
  fallback model, and an unavailable route blocks the pass. Claude Code keeps
  its installed adapter agents and their configured Claude models.
- Drop GPT-5.6 Terra (`openai/gpt-5.6-terra`) from the model-selection
  catalogue, its benchmark and evidence rows, and the security selection table,
  to match the router dropping that OpenRouter model. The guide no longer
  steers subagents to Terra; the Codex subscription `gpt-5.6-terra` itself is
  unaffected.

## scg-review 0.4.16, scg-subagents 0.5.15, scg-prototypes 0.1.3, scg-finance 0.1.2 and scg-documentation 0.1.3 - 2026-09-30

- Align the shared update guide and every skill with the router-managed
  delivery model (Plan 179). The router carries the plugin trees, materialises
  a router-owned local marketplace and registers it with the attached clients,
  so the skills arrive and refresh with the router; there is no per-plugin
  updater and no native schedule to configure. The obsolete
  `scripts/updater.py`/`scripts/scheduling.py` setup steps are removed, since a
  shipped plugin no longer carries them. Wording only; delivery behaviour is
  unchanged.

## scg-review 0.4.15 - 2026-09-26

- Rewrite the pre-commit-review skill as a ten-step checklist that less
  capable models can follow in order. Each step names its exact commands and
  when to stop with `❌ Block`, and the severity and re-review decisions are
  tables.
- Give all three lanes one copy-ready reviewer brief, and move the lane
  definitions, reportability rules, severity scale and report format into
  `references/lanes.md`. Each lane reads it, and the main agent adjudicates
  against the same severity scale.
- State the runtime split: in Codex every pass uses the routing policy's
  required model; in Claude Code the passes run on the installed adapter
  agents with their configured Claude models, never router models.
- Add a worked example of the approval receipt's `--pass` encoding.
- No gate is removed or loosened. The secret scan, the single verification
  run, exact-tree approval, the re-review rules and the reportability
  thresholds keep their meaning.

## scg-subagents 0.5.14 - 2026-09-26

- Router workers reject empty, interrupted, narration-only and recognized
  missing-tool-result final replies instead of reporting them as successful
  results. The transcript is still saved for diagnosis.

## scg-review 0.4.14 and scg-subagents 0.5.13 - 2026-09-25

- Require `xiaomi/mimo-v2.6-pro` at `xhigh` for every pre-commit review pass,
  including simplification, correctness, quality and adversarial review. The
  exact model and effort have no fallback; an unavailable route blocks that
  pass instead of substituting a reviewer.

## scg-subagents 0.5.12 - 2026-09-25

- State that `router-workers` serves only a Claude desktop Code session in
  the subscription profile, the first-party profile that talks to Anthropic
  directly. Sessions that can already spawn router models natively, such as
  Codex, an attached terminal Claude Code session, or a desktop session in
  the gateway profile, keep native spawning through the optimal-subagents
  tool guide. Wording only; the runner is unchanged.

## scg-subagents 0.5.11 - 2026-09-23

- Stop a router worker when its runner is interrupted. The worker runs in a
  session of its own, so Ctrl-C, or SIGTERM or SIGHUP sent to the runner,
  reached only the runner. It exited at once and left the worker and its
  shell commands running with their pre-approved tools and no deadline; after
  Ctrl-C it had also deleted the worker's temporary configuration. The runner
  now catches those signals while the worker runs and stops it the way it
  already did at a timeout: SIGTERM, ten seconds, then a kill of its process
  group. It still saves the transcript and prints its JSON result, with
  `error` naming the signal. After Ctrl-C it then ends by SIGINT, so a shell
  loop of workers stops instead of starting the next worker; SIGTERM and
  SIGHUP exit 1. A signal the caller already ignores, such as SIGHUP under
  `nohup`, stays ignored, and SIGKILL still cannot be caught.
- Reproduced and verified on macOS with Claude Code 2.1.280, router
  0.6.119.113 and DeepSeek V4.1 Flash (`max`), on a synthetic brief that ran
  `sleep 295` in a scratch folder outside the home folder, one model turn per
  run. Before the fix, SIGINT and SIGTERM each left the worker and its `sleep`
  running after the runner exited without a result. After it, SIGINT, SIGTERM
  and SIGHUP each left nothing running, and the runner reported
  `interrupted by <signal>` with the served model. Stopping the runner's
  background task in Claude Code already ended the whole process tree; the
  task's output now also carries the JSON result. A new offline test sends the
  three signals to the runner with a fake worker and fails without the fix.
  Linux runs only that offline test, in CI, and Windows is not yet verified.

## scg-subagents 0.5.10 - 2026-09-23

- Add `router-workers`, which runs a bounded task on a router model as an
  isolated headless Claude Code worker. It serves clients whose own subagents
  cannot reach the SCG Router, such as the Claude desktop app, which talks to
  Anthropic directly. The runner resolves the model against the router's live
  list, gives the worker shell and file tools in its folder but none of the
  caller's settings, connectors, tokens or `~/.claude` instructions, stops it
  and its shell commands at a deadline and prints one JSON result with the
  served model. optimal-subagents still chooses the model and effort, and now
  points to the skill.
- Verified on macOS with Claude Code 2.1.280 and router 0.6.114.107 on a
  synthetic failing-test fix, four workers in parallel: DeepSeek V4.1 Flash
  (`max`), GLM 5.3 Flash (`max`), MiMo V2.6 Flash (`xhigh`) and Muse Spark
  1.3 Contributor (`xhigh`) each ran the tests in the shell, fixed the bug,
  left the tests unchanged and were served by the requested model, in 10 to
  44 seconds and about 26,000 input tokens each. Live checks also confirmed
  that a timed-out worker leaves no shell command running, that the caller's
  `~/.claude/CLAUDE.md` stays out of a worker whose folder is under the home
  folder, and that the folder's own `CLAUDE.md` still loads. Claude Code's
  `--bare` mode was rejected because it dropped the worker's Grep and Glob
  tools. Linux and Windows are not yet verified.

## scg-review 0.4.13, scg-subagents 0.5.9 and scg-documentation 0.1.2 - 2026-09-23

- Resolve the finance role's required analyst skill through the current
  `scg-finance` capability instead of its retired NetSuite-specific name.
- Keep Ponytail's minimal implementation guidance while removing its fixed
  code-first, three-line response rule. Preserve requested scope, review
  evidence, safety boundaries and acceptance gates.
- Treat article outlines and writer-brief examples as optional documentation
  aids. Follow the user's format, length, tone and punctuation preferences;
  do not prescribe em dashes or an article structure for every task.

## scg-subagents 0.5.8 — 2026-09-22

- Move the Grok recommendation to `x-ai/grok-4.7`, the id the router roster
  now pins. The entry, its prescribed effort and the catalogue row all moved
  together, and the price was re-read from the live OpenRouter listing
  (1.6 / 4.8 per million, 0.4 cache read).
- Refresh the benchmark fields from a 4.7 source instead of carrying 4.6's
  numbers across: the Artificial Analysis row is measured at the prescribed
  `xhigh`, so Grok is now compared on the AA frontier instead of being
  excluded from it, while its Arena WebDev row has no 4.7 measurement yet and
  stays empty. The `grok-4.6 / high` row is kept in the catalogue as the
  superseded version's measurement.
- Record in `cybersecurity.md` that the repeatability and pooled-finding
  numbers were measured on Grok 4.6 and are unmeasured for 4.7. No local paid
  evaluation was run for this refresh.

## scg-review 0.4.12 — 2026-09-22

- Run the configured Gitleaks scanner on native Windows. `load_gitleaks_pin`
  accepts a platform-native absolute binary path instead of requiring a leading
  `/`, and the scan passes `os.devnull` rather than the literal `/dev/null`.
  Verified against the official `gitleaks_8.30.1_windows_x64.zip` release asset
  (ZIP SHA-256
  `d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e`; extracted
  `gitleaks.exe` SHA-256
  `17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c`;
  `gitleaks version` reports `8.30.1`). On native Windows,
  `--gitleaks-ignore-path nul` loaded no ignore entries, raised no null-device
  error, and left findings controlling the exit code; the repository's own
  `.gitleaksignore` is still refused, so the override stays load-bearing.
- The hook adapter's tests now execute in CI on `windows-latest` as well as
  Linux. They ran in no job before. The Windows leg runs the new portability
  module, because the pre-existing end-to-end tests drive a `/bin/sh` scanner
  stub and override `HOME`, which `Path.home()` ignores on Windows.
- Refresh the installed hook adapter on macOS/Linux before the next review.
  `setup.py check` compares the installed helper with the bundled bytes and
  refuses a mismatch, so replace only
  `~/.config/scg-agent-git-hooks/lib/scg_agent_git_hooks.py` with the bundled
  `support/git-hooks/lib/scg_agent_git_hooks.py`, keep `config.json`, the hooks
  and the review receipts as they are, then re-run `setup.py check` and confirm
  it passes. See `references/setup.md`.
- Scanner support only. `setup.py` provisioning, Git hook installation,
  approval-receipt enforcement and the static `required_lanes` lane set remain
  unimplemented on Windows, and `bin/scg-review-state` stays a Bash shim.

## scg-review 0.4.11 — 2026-09-18

- Run the required verification commands once, in the main agent, on the
  frozen staged tree after the simplification pass and before any reviewer is
  spawned, so the run describes the tree the lanes actually review. Record the
  commands, outcomes and reviewed tree id, and pass that record to every lane
  as the shared evidence. A failed required command blocks before reviewer
  calls.
- Stop the review lanes repeating the required verification set. A lane may run
  one narrowly targeted, non-destructive check to prove or disprove a specific
  finding, and must report what it ran and what it showed.
- After an accepted fix, re-run only the verification commands that fix
  affects; re-run the full set when the affected scope is unclear.

## scg-review 0.4.10, scg-subagents 0.5.7, scg-prototypes 0.1.2, scg-finance 0.1.1 and scg-documentation 0.1.1 — 2026-09-18

- Accept the pre-rename plugin runner `bd06fc55` in the shared updater's
  `LEGACY` list. It is the runner actually deployed before the repository
  rename, and without an entry `install --migrate` refuses it as an
  unrecognised file, which leaves automatic updates dead on every machine that
  installed it. Content-verified by SHA-256; no other runner is accepted and
  the existing entries are unchanged.

## scg-documentation 0.1.0 — 2026-09-18

- Add the `documentation` skill as a new `scg-documentation` plugin:
  structure, voice, punctuation and reader-level clarity for READMEs, folder
  and module docs, technical articles and explanatory prose.
- Lead with writing for readers at any technical skill level: expand jargon on
  first use, never assume history, lead with the common case, prefer the short
  common word, one idea per sentence, show rather than describe, and test the
  document against a reader who lacks your context.
- Ship both `.codex-plugin` and `.claude-plugin` manifests at the same
  version, the shared marketplace updater, and the shared update guide.

## scg-review 0.4.9 — 2026-09-16

- Keep lane verdicts legible in every relay: `✅ All Clear`, `📝 Proceed With Notes` and
  `❌ Block` stay verbatim with their emoji in the reviewer's own summary, in the main
  agent's interim update while other lanes still run, and in the final recap. Never
  paraphrase the verdict, drop its emoji, or substitute another symbol.

## scg-review 0.4.8 and scg-subagents 0.5.6 - 2026-09-16

- Route the Pass 1 simplification review to DeepSeek V4.1 Flash at `max`,
  keeping the bounded fallback order and the other review lanes unchanged.

## scg-review 0.4.7 and scg-subagents 0.5.5 — 2026-09-15

- Clarify that Pass 1 simplification can be the slowest review phase and may
  stay quiet while the executor reads and reasons. Tell parent agents to wait
  for the active child, avoid duplicate retries, and retry only after a
  diagnosed runtime or transport failure.

## scg-review 0.4.6 and scg-subagents 0.5.4 — 2026-09-15

- Route all four pre-commit review passes to Muse Spark Contributor 1.3 at
  `xhigh`, keeping the existing bounded fallback policy and review gates.

## scg-review 0.4.5 — 2026-09-15

- Pin the reviewer inspect commands in the brief: `git write-tree`, `git diff --cached --stat`, `git diff --cached`, and `git show :path` for listed staged files. Do not reconstruct trees, extract the repository, or rerun the same model with the same brief.

## scg-review 0.4.4 — 2026-09-15

- Remove the one-cycle cap on material remediations and targeted re-reviews. Keep cycling until the commit is All Clear or Proceed With Notes, or an accepted blocker needs owner or product input.

## scg-review 0.4.3 — 2026-09-14

- Write review verdicts for people: `✅ All Clear`, `📝 Proceed With Notes`, `❌ Block`. Keep `ALL_CLEAR` and `PROCEED_WITH_NOTES` only as Git-hook `--decision` tokens.
- Each lane names the model that ran it. The main agent recaps lane verdicts, models, and accepted notes as short bullets.

## scg-subagents 0.5.3 — 2026-09-14

- Keep the local-first delegation default in `optimal-subagents` and state the delegation test in outcome terms: delegate a bounded part when a better-fit model or an independent check raises quality, the parent cannot meet the capability floor, or the part runs independently and overlaps parent work, keeps bulky output out of the parent context, or needs a separate tool or write boundary. The brief, fresh-context child, result read and parent verification must return more in quality, time or context than they consume; cost is one factor. When the parent is the wrong fit for most of the task, ask the user to change the session model. Rename the workload table header from "Cost-first starting point" to "Starting point". No change to model choice, review lanes or the mandatory tool-guide read.

## scg-subagents 0.5.2 — 2026-09-14

- Port the plaintext handoff guide from the retired `SC_Agent_plugins` branch
  work: use `collaboration_plaintext` handoff tools for external recipients
  on the mixed-provider Codex route, including later messages and follow-ups.
  Keep native OpenAI encryption and require fresh external children without
  encrypted history. Recover from rejected handoffs without repeating the
  failing call or treating an empty completed turn as success.

## scg-subagents 0.5.1 — 2026-09-13

- Make reading `references/tool-guide.md` mandatory before the first spawn in
  a session: the entrypoint alone no longer authorizes a delegation.

## scg-finance 0.1.0 — 2026-09-13

- Add the `finance-analyst` skill as a new `scg-finance` plugin: controller
  and finance-director grade analysis across NetSuite, Xero, Airwallex,
  exported reports and pasted figures. Works in Codex and Claude Code through
  the client's own MCP or connector tools; read-only by default, with an
  explicit per-mutation write guard.
- Ship both `.codex-plugin` and `.claude-plugin` manifests at the same
  version, the shared marketplace updater, and the shared update guide.

## scg-subagents 0.5.0 — 2026-09-13

- Add the department delegation briefs: `sales-subagent`, `csm-subagent`,
  `support-subagent`, `finance-subagent` and `operations-subagent`. Each brief
  sets role, inputs, authority and acceptance for one department; model choice
  stays with `optimal-subagents`. Starting models follow the researched
  evidence (2026-09-12 snapshot, live-checked 2026-09-13).

## scg-review 0.4.2 and scg-subagents 0.4.0 — 2026-09-13

- Refresh the `scg-review` bundled routing copy for the rename; the review
  procedure itself is unchanged.

## scg-subagents 0.4.0 — 2026-09-13

- Rename the `cost-first-subagents` skill to `optimal-subagents`: it is the
  global subagent skill (delegation, model choice, coordination), with cost
  as one criterion rather than its identity. Update host instructions to the
  new name.

## scg-review 0.4.1, scg-subagents 0.3.1 and scg-prototypes 0.1.1 — 2026-09-13

- Move the `scg-agent-plugins` marketplace from `SC_Agent_plugins` into this
  repository: `plugins/scg-review`, `plugins/scg-subagents` and
  `plugins/scg-prototypes` with the marketplace manifest at
  `.agents/plugins/marketplace.json`. Marketplace and plugin names are
  unchanged; only the Git source URL changes.
- Rewire updater sources, repository fields, update guides and test fixtures
  to `software-combined/SC_OpenRouter_adapter`. Accept the pre-move released
  updater runner by hash so `install --migrate` retires it cleanly.
- Reinstall from the new source after this lands: remove the marketplace,
  re-add it from this repository, reinstall the wanted plugins, then run the
  updater installer with `--migrate` once.

## scg-prototypes 0.1.0 — 2026-09-12

- Add the `publish-prototype` skill: publish a built static prototype to
  `https://prototypes.softwarecombined.com/<slug>/`, archive it in
  `example/prototype-archive`, sync it to the private channel bucket,
  invalidate the CloudFront path and verify the live URL before printing it.
- Fail closed before writing when the slug, the asset base path or the
  SHA-256-verified gitleaks scan reports a problem; refuse slug collisions
  unless `--update`, refuse a scanner configured through `GITLEAKS_CONFIG`,
  and re-check the copied artifact and any `--source` snapshot before they are
  committed or uploaded.
- Ship `list` and `unpublish` alongside `publish`, keep the archived source when
  a prototype is unpublished, and require the same shared updater setup as the
  other SCG plugins.
- The channel foundation lives in `example-infrastructure`
  (`web-edge/static-site-cloudfront-s3`). Until its owner-gated deploy lands,
  `channel.json` has no distribution id and every publish stops with a clear
  "not deployed yet" message.

## scg-review 0.4.0 and scg-subagents 0.3.0 — 2026-09-13

- Add an independent planning advisor role with researched model choices,
  a reusable read-only plan review brief and qualification criteria.
- Label every subagent assignment with its requested model, effort, role/pass
  and task context, including the shared pre-commit reviewer routing.
- Reconcile the marketplace-wide updater with native macOS, Linux and Windows
  scheduling. Either plugin configures one shared updater for all enabled SCG
  plugins, including future skills delivered in those plugins.
- Preserve the reviewed migration safeguards and Windows windowless execution.
- Require agents installing or pulling skills for use to configure and verify
  automatic updates; require all new skills to support all three platforms.

## scg-review 0.3.0 and scg-subagents 0.2.0 — 2026-09-12

- Extend both updater installers to Linux systemd user timers and Windows
  Task Scheduler, using the same daily approach as macOS.
- Preserve known existing Mac runners and user-owned schedules; verify native
  registration and keep disabled/uninstalled plugins disabled.
- Add native Linux and Windows CI execution using a local test CLI, alongside
  macOS/Linux regression checks. Keep the existing Git marketplace source.

## scg-subagents 0.1.1 — 2026-09-12

- Add security-first model selection for defensive analysis and authorised
  pentesting, with full catalogue coverage and task-specific evidence limits.
- Distinguish production safeguards and approved access from benchmark capability;
  add cyber qualification criteria and preserve the separate pre-commit policy.

## scg-review 0.2.0 — 2026-09-12

- Use the shared cost-first reviewer policy: GLM Flash for simplification/quality,
  DeepSeek Flash for correctness/adversarial, fixed max effort and bounded
  availability fallbacks. Keep explicit model requirements and all review gates.
- Bundle a synchronized policy copy so review-only installations remain usable.
- Correct marketplace refresh scope: other configured plugin caches may update.

## scg-subagents 0.1.0 — 2026-09-12

- Add cost-first model selection with full catalogue evidence and reproducible
  workload-specific Pareto comparisons.
- Document parent/child tools, messaging, exact model identity, cost accounting
  and a repeatable methodology for researching and qualifying new models.
- Add an independent daily macOS updater and document marketplace-wide cache refresh.
- Assign one effort per model, add workload fallbacks, and own shared reviewer routing.

## 0.1.4 — 2026-09-11

- Route every Codex and OpenCode review pass to DeepSeek V4.1 Flash at max
  effort, replacing the GLM and Muse rows.
- Collapse the runtime mapping to one reviewer row per runtime after each
  runtime's four passes agreed.

## 0.1.3 — 2026-09-11

- Route the Codex review passes across GLM 5.3 Flash (simplification,
  adversarial), Muse Spark 1.3 (correctness) and DeepSeek V4.1 Flash (quality),
  all at max effort. The OpenCode placeholder row mirrors the same mapping.

## 0.1.2 — 2026-09-08

- Show the existing Muse Contributor/xhigh defaults directly in the review
  skill and remove the obsolete Kimi/Luna fallback table.
- Preserve the latest review procedure, Ponytail, simplification and exact-tree gates.

## 0.1.1 — 2026-09-08

- Add an explicit daily macOS updater for separate Codex accounts.
- Refresh only the approved SCG Git marketplace and enabled review plugin.
- Preserve disabled/uninstalled state and keep machine hooks and pins unchanged.

## 0.1.0 — 2026-09-08

- First Codex marketplace release of SCG Pre-Commit Review.
- Bundle the current review skill, Code Simplifier and Ponytail with portable
  references and an explicit reviewer model policy.
- Include the unchanged SCG hook adapter and regression tests, with explicit
  provisioning that preserves existing configuration and validates scanner pins.
- Document workspace sync, direct Git refresh and future Claude Code packaging.
