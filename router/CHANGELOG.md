# Changelog

## Unreleased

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

## 1.6.21

- Add paid Muse Ember 1.1. Remove the withdrawn free Ember 1.1 and Spark
  1.3 Contributor routes. Saved free selections do not switch to paid.
- Replace GLM 5.3 with GLM 5.4 (text only) and MiniMax M3.1 Flash with M4
  in the OpenRouter picker. Saved chats keep their previous model IDs.
- Add Mistral 5 Flash and Nano as hidden previews pending client checks.

## 1.6.20

- Read the subagent guidance as UTF-8 in Windows release checks. This release
  ships scg-subagents 0.10.0 from the 1.6.19 beta.

## 1.6.19 (beta only)

- Ship scg-subagents 0.10.0 with quality-first model selection and fallbacks.
  An independent reviewer now challenges the diagnosis before high-impact fixes.

## 1.6.18

- Ship scg-security-audit 0.2.1 with command-line access checks, plain
  progress updates and no audit quotas.

## 1.6.17

- Ship scg-security-audit 0.2.0 with issue tracking, specialist reviews,
  two required steps and a short, independently checked report.

## 1.6.16

- Check documentation as UTF-8 on Windows. This release includes the
  audit plugin and optional Refuseless models from the 1.6.15 beta.

## 1.6.15 (beta only)

- Ship scg-security-audit 0.1.0 for read-only reviews of code and infrastructure.
- Add an optional Refuseless key window under Manage Router. Six models
  passed checks in Codex and Claude Code. The other three stay hidden.

## 1.6.14

- Offer DeepSeek V4.1 Flash 1214 in Codex and Claude Code. New Codex installs,
  the undated Flash route and the backup summariser use 1214.
  Saved Flash 1017 chats keep their pinned model.
- Ship scg-optimise-ci 0.1.18 to help identify slow parallel commands.

## 1.6.13

- Offer GPT-6.3 Astra through OpenRouter in Codex and Claude Code.
  Saved chats can still use GPT-6.2 Astra.

## 1.6.12

- Ship scg-review 0.7.12 and scg-subagents 0.9.4. Recheck only the affected
  parts of a blocker fix and finish reviews when only minor findings remain.

## 1.6.11

- Ship scg-review 0.7.11. Resume blocked reviews without a new permission
  prompt and rerun outstanding lanes plus those affected by later changes.

## 1.6.10

- Ship scg-review 0.7.10 with distinct checks for caller behaviour, conflicting
  rules and recovery. Security checks documented controls.
- Ship scg-codebase-readiness 0.1.11 with built-in interface review, native
  file classification and progress against independently verified targets.

## 1.6.9

- Ship scg-review 0.7.9. The security reviewer checks documented controls
  against staged changes and recorded test results.

## 1.6.8

- Ship scg-codebase-readiness 0.1.8 with an interface review against repository
  design guides and ranked user experience findings.

## 1.6.7

- Select StepFun Step 5 through OpenRouter in Codex and Claude Code.

## 1.6.6

- Select Meta Muse Ember 1.1 (free) through OpenRouter in Codex and Claude Code.
- Remove Step 5 Preview after OpenRouter stopped serving it.

## 1.6.5

- Ship scg-chat-spend 0.1.4. Redesign the Codex Chat spend panel with a top
  summary card, adaptive tabs (Models, Calls, Agents, Notes), plain ASD-STE100
  wording and narrow-pane layout polish.

## 1.6.4

- Ship scg-codebase-readiness 0.1.7. Readiness audits now check that
  boundary rules are enforced and that each entry point has a real-caller
  test, and they detect .NET tooling.

## 1.6.3

- Ship scg-optimise-ci 0.1.17. It adds guidance on repeated work across
  events, setup skips, job packing, test pruning and gate tails.

## 1.6.2

- Select Amazon Ergo 1.0 in Codex and Claude Code through OpenRouter.

## 1.6.1

- Ship scg-review 0.7.8. It adds opt-in reuse of review receipts for prepared
  merges and accepts staged removal of legacy scanner overrides.

## 1.6.0

- Open **Chat spend** from a local Codex chat's right pane. It adds up the
  OpenRouter charges that SCG Router observes and shows each model's share.
- Show the requested-effort spend and direct subagent totals alongside a split
  of OpenRouter, ChatGPT plan and unknown-cost request attempts. Keep human
  prompt counts unavailable until Codex supplies a reliable input event.
- Backfill retained Codex usage for active and archived chats. Recover exact
  OpenRouter amounts by generation ID and keep possible duplicate charges
  separate from the reported total.
- Calculate an API equivalent for observed ChatGPT subscription token usage
  using known base rates. Keep it out of provider-reported spend.
- Retry temporary Windows file locks while retaining verified setup files.
- Ship scg-chat-spend 0.1.3, scg-codebase-readiness 0.1.6,
  scg-delivery-velocity 0.1.2 and scg-optimise-ci 0.1.16.
