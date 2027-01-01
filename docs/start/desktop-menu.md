# Softcom AI desktop app

Earlier versions call this app Softcom Router. An update changes the name and keeps
your connections, keys and settings.

Open **Softcom AI** from your applications. The window opens on Harnesses.
Opening it again brings the same window forward. Closing the window keeps
routing and the menu available. **Quit** closes the window and tray icon.
Quit leaves the background service in its current state. Open Softcom AI again to restore the controls.

The menu bar on Mac and the tray on Windows and Linux provide shortcuts.
On Windows and Linux, click or double-click the icon to open the app. Right-click
for the menu. If your Linux desktop always opens the menu, choose **Open Softcom AI**.
Windows may put this icon in the overflow area. On Windows and Mac the icon
uses the Router colours while the background service runs. Select **Router running**
in the app to see the service controls in Settings.

**About** opens the About tab. When an update is available, **Update to version**
shows the release number and asks for the same confirmation as **Update** in About.
**Restart** warns you if Softcom AI detects an open, connected desktop app or a
request in progress, or if it cannot check for active requests.
Codex and Claude stay open. Let tasks finish first.
After a successful restart, Softcom AI brings Harnesses forward. Wait for
**Router running** before sending a new request.
Opening **Harnesses** checks for installed apps again, including the Windows
Store and standalone versions of Claude. Choose **Check again** to repeat the
scan while the page is open. Choose **Connect Codex** or **Connect Claude** to connect a detected app.
To pause the moving background, turn off **Settings → Animate honeycomb**.

## Stop or start routing

In **Settings → Background service**, choose **Stop** to review the impact.
Wait for active tasks to finish, then choose **Stop service**. **Cancel** leaves everything unchanged.

Codex, Claude and Claude Code stay open. Requests through Router can fail mid-task
and new routed requests will fail while the service is stopped. Direct connections
keep working. Softcom AI keeps your saved keys and harness settings.

The service stays stopped across sign-ins. Automatic updates pause.
Choose **Start** in Settings or the tray. Wait for **Router running** before
retrying a request. Check the last completed step first.
If Softcom AI cannot confirm the service state, try **Start**. If that fails, choose
**Support → Repair**. Repair can start the service again.

## Check a harness

Choose **Check again** to look for installed apps. You can leave Codex closed.
The result shows the check time and which desktop apps Softcom AI found. On Linux,
Softcom AI also checks the ChatGPT launcher and verifies the installed Codex package.
Softcom AI checks the system Claude Desktop package separately from Claude Code.
**Not detected** means Softcom AI could not find a supported installation.
**Couldn’t verify** means Softcom AI could not confirm the desktop app's identity.
**Not connected** means Softcom AI found the app without an active connection.
Choose **Connect Codex** or **Connect Claude** to review the affected apps.
If a saved connection needs attention, choose **Support → Check setup**.

## Choose models for Claude or Codex

1. Open **Harnesses**. Choose **Models** beside Claude or Codex.
2. Keep **Crafted** for the recommended models. Router follows the current version of each supported family.
3. Choose **Custom** to start with those versions ticked. Search by name, provider or model ID.
4. Tick or untick models. Changing the search or page keeps your choices.
5. Select **Save**. Reopen the assistant when you are ready to refresh its menu.

If nothing matches, choose **Clear search** to see the list again.
**Untick all** clears your selection. If some models are unavailable,
**Untick available** keeps the saved choices for those models.

The two lists are independent. Claude Code and Claude desktop share the Claude
list when connected to Router. The Claude desktop subscription keeps its own
menu. Saving does not change a connection, restart a chat or switch its model.
Check the provider beside each model to see who bills the request.
If you untick a model available only through Custom, choose another model
before continuing a chat that used it. Router declines the old selection
until you restore the tick. It never sends that chat to another provider.

Custom keeps exact versions. A model must be available to your key, support
the client's protocol and meet company policy. Preview models can have limited
tool support. If you change a key, allow up to five minutes for a refresh.
Saved choices return when the matching provider offers them again.
Choose **Crafted** and save to restore recommendations. Your Custom ticks remain
available. **Cancel** discards edits.

## Remove a connection

Finish active tasks and quit the affected apps first. If Codex is switched to
external routing, switch back to the subscription connection before removal.
Choose **Harnesses → Remove connection** on the relevant card. Review the app
names before confirming. Claude desktop and Claude Code share one card.
Softcom AI keeps the other harness, the service and your saved keys. Reopen the
affected apps to reload their settings. If removal stops partway through,
check setup in Support, then retry removal before updating.

## Change a connection

1. On Harnesses choose **Change connection** beside Codex or Claude.
2. Choose a connection. Review the effect on your projects and billing.
3. Choose **Review change**. Finish active tasks before restarting.
4. Choose **Switch and restart** or **Cancel**. If asked to close an assistant yourself, follow the prompt.

Codex has three connection options.

- **ChatGPT subscription + external models** keeps subscription models available.
  External providers bill only for their models.
- **External models only · stay signed in** keeps chats and projects visible.
  All model requests use external providers. ChatGPT limits can still block sending.
- **External models only · no ChatGPT sign-in** keeps new chats separate.
  Some projects and settings may be hidden until you switch back.

Claude desktop offers your Claude subscription or OpenRouter.
Available choices depend on your installation.

Softcom AI waits for the assistant to close safely, then changes its connection.
Claude shares saved Code tasks between its profiles using the existing account binding.
Cowork tasks stay in their original profile.
Managed settings, failed shutdown or incomplete task recovery can stop the change.
Softcom AI preserves the previous selection when it cannot finish safely.

Choose models inside the assistant. Claude Code keeps its terminal `/model` flow.
The menu does not switch named human accounts or delete their sign-in credentials.

## Understand the status

**Router running** means the local health check passed. **Key saved** means
a local key is available. Neither proves that your provider will answer.
Send a message in your assistant after switching and check the reply.
If setup is unavailable, open Support and choose **Check setup**.

## Manage the router

- **Harnesses** always lists Codex and Claude. Each card shows whether the desktop app is enabled. Terminal tools appear on the same card when detected.
- **Providers** lists configured providers and masks saved keys. Choose **Add provider** to see the remaining options.
- **Services** adds, sets up, turns on, turns off and removes [Worlds](worlds.md).
- **Settings** lets you choose System, Light or Dark appearance. It also controls **Show the menu at sign-in**, Start, Stop, Restart and [removal](../operations/service.md#uninstall).
- **Support** checks setup, repairs the installation, opens troubleshooting and creates a redacted support bundle.
- **About** shows the current version and checks for updates when opened. Select **Main** for stable releases or **Beta** for early access, then confirm. Switching channels keeps your installed version until a newer release is available. Custom update sources lock this choice.

Setup, sign-in choices and key entry use your appearance setting. Key entry masks
the characters as you type. Choose **Cancel** to keep the existing key.

Choose **Update** in About to install an available release now. Automatic
checks run every four hours while the service is enabled.

An update can take a few minutes. About shows each step. The window closes and opens
again on the new version. If a background update is already running, About says so and
waits up to 10 minutes for it. If an update cannot finish, About gives the reason and
the next step. You keep the version you have, and Softcom AI tries again within four hours.

**Repair** restores the service and assistant connections. It can close assistants
and install a newer version on the current channel. Saved keys and choices stay in place.
Use **About** for routine updates.

Removal restores owned assistant
settings. After removal, opening Softcom AI shows setup again.
The Mac Switch Codex and Switch Claude shortcuts remain recovery entry points.

## Optional Worlds service

Worlds is a small 3D office on your phone where you see your Codex and Claude agents and give
them jobs. See [Worlds](worlds.md).

## Optional Refuseless access

Skip this for normal setup. With your organisation's approval, choose
**Providers → Add provider → Refuseless → Set up** and enter your own key in the
masked window. Never paste it into a chat. There is no server address,
region, model list or additional sign-in to configure. The window checks
the key and keeps it separately on this computer. Cancel leaves access
unchanged. A saved key is never overwritten by this command.

Allow up to five minutes for the model list to refresh, then reopen your
assistant. Crafted shows approved models that your provider supports and your organisation allows. Check the provider label before choosing
a model. Refuseless processes and bills requests sent to its models.
Adding the key does not switch your current model.

## Control window

If the desktop window cannot start, the earlier action chooser remains available.
**Check setup** reports when setup is complete. If setup is unfinished, it offers
**Finish setup** or **Cancel** before starting the wizard or restarting an assistant.

## Linux desktops without a tray

An automatic sign-in start stays quiet when the host is absent.
Open Softcom AI when you need the control window.
The tray helper retries registration when the host returns.
Softcom AI does not install a desktop extension.

## Acceptance

Build checks and offline tests do not establish desktop acceptance.
See [compatibility](../release/compatibility.md) for the current client versions.
The [native acceptance matrix](../release/native-installers.md#acceptance-matrix) is required
for each intended platform and connection.
