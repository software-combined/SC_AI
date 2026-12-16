# SCG Router menu and tray

Open **SCG Router** from your applications to access its permanent controls.
On Mac, select its menu bar icon. On Windows and Linux, select its tray icon.
Reopening the Mac app opens its existing menu without creating another window.
If a menu update is incomplete, the control window stays available instead.
Windows decides whether the icon sits directly on the taskbar or in its overflow area.
You can change that choice in Windows settings.

## Change a connection

The menu shows a section for each attached desktop assistant.
Choose a destination in that assistant's section:

| Assistant | Connection choices |
| --- | --- |
| Codex | ChatGPT + OpenRouter; OpenRouter |
| Claude | Claude subscription; OpenRouter |

The checkmark identifies the selected connection. OpenRouter normally keeps your
ChatGPT sign-in. Select the checked OpenRouter choice again to change sign-in.
Normal OpenRouter use changes only the model list, so your existing chats and
projects stay visible.
When Send is blocked by a subscription limit, you can use OpenRouter without
ChatGPT sign-in. Projects and setup choices can be hidden until you sign in again.
If SCG Router cannot verify ChatGPT sign-in, it can offer the signed-out
connection. It asks for confirmation before the fallback and before the restart.
The menu status shows whether ChatGPT sign-in is required for OpenRouter.
Connecting Claude leaves it on your Claude subscription, which it is already using.
Choose **OpenRouter** to switch. Setup does not switch Claude; its closing notice points here.
Before a change, SCG Router explains the required assistant restart.
**Continue** is the default button. Choose **Cancel** to leave the connection unchanged.
Finish any work the assistant asks you to save before it closes.

SCG Router waits for the assistant to close safely, then changes its connection.
Claude shares saved Code tasks between its profiles using the existing account binding.
Cowork tasks stay in their original profile.
Managed settings, failed shutdown or incomplete task recovery can stop the change.
SCG Router preserves the previous selection when it cannot finish safely.

Choose models inside the assistant. Claude Code keeps its terminal `/model` flow.
The menu does not switch named human accounts or delete their sign-in credentials.

## Understand the status

**Running** means the router answered its health check.
It does not prove that a model has replied in your selected assistant connection.
Send a new message after switching and check the reply before relying on that connection.
**Key needed** means the router has no usable saved model key.
Choose **Sign in with work account…**, or use your own key in the secure window.
**OpenRouter key: Saved** confirms local access is configured; it does not verify the key online or identify its owner.
**Model access needs attention…** opens the same access window when local key checks fail.
**Switching…**, **Opening…**, **Connecting…**, **Updating…** and **Working…** identify work in progress.
If a status check fails, the menu shows **Needs attention** and keeps the last known
connections, so you can still switch or open an assistant.
Repeated clicks cannot start another menu action while that work runs.

Menu delivery and routing have separate status. A failed menu update keeps the
previous menu available; use **Update or repair** to retry delivery.

## Manage the router

**Manage Router** provides setup checks, repair, assistant attachment, key replacement,
safe restart and removal. These commands use the same owners as the existing setup tools.
**Replace model key…** also remains available for a key that no longer works.
Work-account setup checks a saved key before opening sign-in or requesting another key.
It preserves the saved key when the provider accepts it or its validity is unknown.
Restart lets running replies finish before checking that the service has restarted.
Removal restores owned assistant settings, then closes the menu and removes its
sign-in entry. See [uninstall](../operations/service.md#uninstall) for what stays open and
what stays on the computer. After removal, opening SCG Router shows setup again.

Use **Updates** to check the available version and install it.
If the router still runs an older version after an update, choose
**Restart Router to use version …** to start the installed one.
Use **Help** for troubleshooting and a redacted support bundle.
The support command opens the folder containing the bundle so you can locate it.

New installations enable **Start at sign-in**. Clear its checkmark to opt out.
Repair and updates preserve your choice.
**Quit SCG Router menu** closes the controls while routing continues.
Open **SCG Router** again to restore access.
The existing Mac Switch Codex and Switch Claude shortcuts remain recovery entry points.

## Optional Refuseless access

Skip this for normal setup. With your organisation's approval, choose
**Manage Router → Add Refuseless key…** and enter your own key in the
masked window. Never paste it into a chat. There is no server address,
region, model list or additional sign-in to configure. The window checks
the key and keeps it separately on this computer. Cancel leaves access
unchanged. A saved key is never overwritten by this command.

The initial models are **previews**. They stay out of the picker until
they pass the required client checks and a release lists them. Once
available, allow up to five minutes for refresh, then reopen your
assistant. Only approved models supported by the provider and allowed
by your organisation appear. Check the provider label before choosing
a model. Refuseless processes and bills requests sent to its models.
Adding the key does not switch your current model.

## Control window

On Windows and Linux, opening SCG Router while its menu is running shows a control window.
Linux desktops without a tray host show the same window.
It lists each assistant's current connection, then only the changes you can make,
such as **Claude: switch to OpenRouter**, with the same management actions.
Choose **Run action** to run the selected action once, or **Close** to leave.
The window closes after the action; reopen SCG Router for another action.
Only one control window opens per session. Windows sizes the window and list to
fit their content; unusually long choices can also scroll horizontally.
**Check setup** reports when setup is complete. If setup is unfinished, it offers
**Finish setup** or **Cancel** before starting the wizard or restarting an assistant.

## Linux desktops without a tray

An automatic sign-in start stays quiet when the host is absent.
Open SCG Router when you need the control window.
The tray helper retries registration when the host returns.
SCG Router does not install a desktop extension.

## Acceptance

Build checks and offline tests do not establish desktop acceptance.
See [compatibility](../release/compatibility.md) for the current client versions.
The [native acceptance matrix](../release/native-installers.md#acceptance-matrix) is required
for each intended platform and connection.
