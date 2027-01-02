# Changelog

## 1.7.48

- Ship scg-optimise-ci 0.5.3. It explains how to move test suites between
  groups before a group reaches its time limit.

## 1.7.47

- Choose Kimi K3.2 Flash alongside Kimi Pro in Codex and Claude Code.
  Crafted follows compatible Flash releases. Custom keeps the exact version you select.

## 1.7.46

- If the desktop window fails to open, choose **Open Softcom AI** from the
  menu or open the app again. You can retry without restarting Router or
  closing your assistants.

## 1.7.45

- Ship scg-optimise-ci 0.5.2. Local test runs remove their temporary files
  when they finish. The next run cleans up after a forced stop.
- The website explains how to keep recommended models or choose exact
  versions for each assistant.

## 1.7.44

- Choose **Models** in Harnesses to customise Claude and Codex separately.
  Keep the Crafted recommendations or search and tick the exact versions
  available to your keys in Custom. Save without changing your connection.
- Router hides unavailable models and keeps your Custom ticks until access returns.
  Router checks the provider key, region and company policy before switching
  Codex to an external model.

## 1.7.43

- Follow compatible releases for 14 more model families, including Qwen Max,
  Muse and MiMo. The picker shows the selected version. Saved chats with
  an exact model ID keep that version while it remains available.

## 1.7.41

- Follow 17 OpenRouter model families and show the resolved version in the
  picker. Reopen Codex to see a changed label. Saved exact model IDs still
  use their original versions while OpenRouter serves them.
- Add Claude Opus 5.6, Claude Sonnet 5.6 and Gemini Helium. Keep Muse Ember
  1.1, GLM and GLM Flash. Hide the original Muse Ember entry.
- Ship scg-review 0.8.1 and scg-optimise-ci 0.5.1 with updated guidance for
  local checks and continuous integration.

## 1.7.40

- Fix Worlds startup tests on Windows. Each simulated launch releases its lock
  on exit, and the Linux service test uses Linux paths on every platform.

## 1.7.39

- Ship scg-review 0.8.0 and scg-subagents 0.10.2. The new CI/CD reviewer
  checks for repeated work and missing test or release results. Existing
  review hooks need the [five-lane update](../plugins/development/scg-review/references/setup.md#upgrade-to-five-lanes).

## 1.7.38

- Say in the Worlds set-up window and the guides that each computer needs its own Worlds server for now.
- Draw the app at the full sharpness of Windows displays with scaling, with smooth borders, icons and logos.
- Show the whole **Router running** status in the sidebar.
- Say what an update is doing, what it waits for and what comes next. Wait for a background update
  instead of refusing, then open About on the new version.
- Explain in Services what Worlds does, which folder to choose, how to give an agent its first job,
  and which command-line program is missing.
- Say in Worlds why an agent stopped, such as a missing Codex or a sign-in that is needed, and how to fix it.

## 1.7.37

- Ship scg-optimise-ci 0.4.4. It shows how to keep a release from replacing servers whose code did not
  change.

## 1.7.36

- Ship scg-optimise-ci 0.4.3. It adds what we measured in real releases: which changes made them
  faster, and which saved little or nothing.

## 1.7.35

- Add a Services page with Worlds, an optional service that lets you see and direct Codex and Claude
  agents from your phone. Install, set up, turn on, turn off, update or remove it there. The installer
  offers it unticked, and it stays off until you turn it on.

## 1.7.34

- Ship scg-optimise-ci 0.4.2, now called Optimise CI/CD. It corrects the advice about the AWS change
  log and shows how to make a release faster: use a test result that already exists, and build
  independent parts together.

## 1.7.33

- Rename the desktop app to Softcom AI. An update also renames the Start menu shortcuts and the Mac
  app, and keeps connections, keys and settings. "Router" remains the name of the model-routing service.
- Ship the new name in scg-agent-factory 1.3.1, scg-subagents 0.10.1, scg-chat-spend 0.1.5,
  scg-codebase-readiness 0.1.13, scg-delivery-velocity 0.2.1, scg-n8n 0.1.2, scg-optimise-ci
  0.4.1, scg-ponytail 0.1.6, scg-prototypes 0.1.7, scg-review 0.7.13, scg-security-audit 0.4.1,
  scg-documentation 0.1.6 and scg-finance 0.2.1.

## 1.7.32

- Ship scg-optimise-ci 0.4.0. It also makes releases automatic and faster: a push to the release
  branch goes live by itself, and the user decides which changes still need a person.

## 1.7.31

- Ship scg-optimise-ci 0.3.2. The user decides where the checks run and what they may cost. A CI run
  on AWS or Azure can stop at its first failed part.

## 1.7.30

- Keep desktop controls responsive during slow honeycomb redraws and avoid
  drawing overlapping symbols at shared corners.

## 1.7.29

- Smooth the desktop honeycomb animation. Show moving highlights and code symbols
  along the edges and near the pointer.

## 1.7.28

- Connect or remove one harness from the desktop app. Keep the other harness and saved keys.
- Use the system pointer, plain action labels, new light and dark colours, app icons
  and a honeycomb background. Pause the animation in Settings.

- Package Python 3.14.11 for all six installer targets. The setup scripts
  still reuse a working, compatible Python on an existing installation.
- Start manual updates immediately. Avoid repeated setup copies and read Windows
  task snapshots in parallel. Refresh the Chat Spend runtime path without
  reinstalling an unchanged plugin while its server is running.

## 1.7.25

- Ship scg-optimise-ci 0.3.1, which warns about the price of the AWS change log before you run the
  checks on your own machines.

## 1.7.24

- Ship scg-optimise-ci 0.3.0 to run the checks on your own machines in AWS or Azure with
  ready files, and to install the plugins in Claude Code without the Router.

## 1.7.23

- Ship scg-optimise-ci 0.2.8 to run the checks on your own AWS machines at the normal
  price, with a tested reserve and a cost tag, to compare CI runs fairly, and to find
  the change that made tests slower.

## 1.7.22

- Ship scg-optimise-ci 0.2.1 to show how much of a test run is only loading code, and to
  connect GitHub or Azure DevOps to AWS or Azure without stored keys.

## 1.7.21

- Ship scg-delivery-velocity 0.2.0 to chart ticket flow, bug rates, tests by
  product and confirmed production deployments in a dated team report.
- Ship scg-optimise-ci 0.2.0 to audit the CI of any repository, rank its fixes by
  cost and waiting time, and split its tests across machines with proof that each
  one ran.

## 1.7.20

- Ship scg-security-audit 0.4.0 to finish accessible work, review coverage
  independently and keep unfinished reports in draft.

## 1.7.19

- Ship scg-security-audit 0.3.1 to count the checked areas from the report's
  own tables, so the summary always matches them.

## 1.7.18

- Ship scg-security-audit 0.3.0 to always hand back a report, flag what it
  could not check and show the results in clear tables.

## 1.7.17

- Allow more time on Windows ARM to check which files are in use before
  removing obsolete installations. Keep all copies if the check times out.

## 1.7.16

- Automatically remove old Router installations after a successful install.
  Keep the current version, two previous versions and copies still in use.
- Save disk space on Linux by keeping bundled Python links during setup.
- Keep packages with modified Router code, unrecognised files or references
  from desktop shortcuts and cached plugins.
- Open the app from the Linux tray icon with a click or double-click.
- Clarify when to restart an open harness to see new models on Linux.

## 1.7.13

- Ship scg-agent-factory 1.3.0 to separate project coordination from
  delivery and testing.
- Ship scg-finance 0.2.0 to distinguish closed and reported months and
  reconcile posted movements.
- Ship scg-ponytail 0.1.5 to check regression coverage and avoid duplicate
  writes after timeouts.
- Ship scg-codebase-readiness 0.1.12 to assess C++ and .NET projects and
  require supporting evidence for new reports.

## 1.7.12

- Ship scg-optimise-ci 0.1.20 to measure CI cost and wait, protect regression
  checks and coverage, and give coding agents verified local test commands.

## 1.7.11

- Release the desktop app, setup changes and sharper Mac Dock logo from the
  two betas. Fix the Ubuntu restart test and allow for slow PowerShell startup
  in the Windows identity test.
- Add Mistral 5 Flash and Nano to the Codex and Claude Code pickers
  where OpenRouter permits access. Both accept text and images.

## 1.7.10 (beta only)

- Keep the app logo sharp when you magnify it in the Mac Dock.
- Update the Windows and Linux test fixtures used to verify the release.

## 1.7.9 (beta only)

- Show the installed and target versions during upgrades. Skip current Codex
  plugins and bound waits when the plugin list is unavailable.
- Speed up desktop navigation, refresh Harnesses on entry and recognise
  standalone Claude installations on Windows.
- Use the colour icon on Windows and Mac while the service runs. Select
  Router running to see how the service, desktop app and tray work together.

- Shorten the setup confirmation to a single restart instruction and a separate
  optional step for Claude Desktop.
- Restart the running Linux Codex edition from the new models notice. Show
  manual steps if Router cannot confirm that Codex reopened.

- Recognise the Linux Claude Desktop system launcher and its running app
  separately from Claude Code.

- Detect the Linux Codex app registered as ChatGPT and recognise an open
  ChatGPT Extra build. Show the time and result of each harness check.

- Increase Linux text size by up to 25% across the app, setup and dialogs.

- Detect Windows Store Codex when two app entries share the same executable.
  Choose Check again in Harnesses to repeat detection without launching an app.
- Confirm installation before Microsoft work sign-in. If Softcom Hub cannot
  provide a key, enter an OpenRouter API key now or later. Right-click to paste.
- Open the desktop app after installation and successful restarts. Warn before
  restarting when a connected desktop app is open, a request is in progress
  or Router cannot check for active requests.

- Explain why work key setup can pause and how to resume it. On Windows, keep
  restart notices out of setup and offer a restart only for an open Codex window.
- Skip extra checks for installed plugins when showing the setup completion message.

- Keep connection and setup choices readable in dark mode on macOS.

- Keep the navigation rail and full layout on standard macOS windows.

- Stop and start the background service in Settings. Explain the impact on connected
  apps before stopping. Pause automatic updates until the service starts again.
- Match the Softcom Hub light and dark themes across the desktop app, installer
  progress, sign-in choices, masked provider keys and confirmations.

- Simplify the tray menu with About, Restart and Quit. Show the version when an update is available.
  Explain possible interruptions before a restart and confirm that Quit closes the desktop controls only.

- Open on Harnesses with Codex and Claude status in a smaller fixed window.
  Keep key management in Providers.
- Keep navigation visible between pages. Choose a light or dark appearance in Settings and switch between Main and Beta in About.

- Rename the desktop app to Softcom Router. Add Providers and About, including automatic update checks.
- Open a desktop window to manage connections, access, updates and support.
  Keep quick actions in the tray. Linux commands no longer show checkboxes.
- Name the affected app and action in restart, key and removal dialogs.
