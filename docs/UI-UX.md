# UI and UX

How every screen the router shows a person stays clear, consistent and simple.
Most people who see these screens are not technical. Paths are relative to
`router/`.

## The screens

| Screen | Owner | Notes |
|---|---|---|
| Desktop window | `packaging/desktop_window.py` | [Desktop controls](start/desktop-menu.md) |
| Desktop and setup dialogs | `packaging/desktop_prompt.py` | Shared confirmations, notices, choices, progress and masked key fields |
| Native dialog fallback and update notices | `packaging/client_dialog.py` | [Installation ownership](architecture/installation.md) |
| Local setup and model access pages | `ai_router/setup_page.py`, `ai_router/model_prompt_page.py` | Inline styles only; a loopback page fetches nothing |
| Sign-in page | `packaging/assets/signin.html` | Embeds its fonts as data |
| Public download page | `packaging/download-page/` | Colours are variables in `style.css` |
| Menu bar and tray menu | `packaging/native/menu/` | [Desktop menu and tray](start/desktop-menu.md) |

## Rules for every screen

- **One name and icon.** Use the title `Softcom AI` and the bundled icon
  `packaging/assets/router-icon.png`. Never use a platform default icon.
  "Router" names only the model-routing service that the app manages.
- **Plain words.** Say "key", "ChatGPT subscription" and "restart". Never name
  router internals such as `nonce`, `loopback`, `catalogue`, `owner-only file`,
  a process or a port.
- **Name the right apps.** Name only the clients this install serves (Codex,
  Claude Code or both), in the wording and in the action. Never tell a
  Claude-only user to reopen Codex. Never offer a restart the machine cannot do.
- **Two actions at most.** The safe action ("Later" or "Cancel") is always
  there when a screen asks a question. The offered action is the default
  button. A notice with nothing to decide has one "OK" button.
- **Dialogs only.** If no dialog tool is available, the notice stays pending.
  It never opens a browser or sends a separate notification instead.
- **Never block an install.** No popup blocks or fails an install.
- **Nothing from outside.** Local pages load no external file, font or script.

## Look and feel

Follow the [desktop design system](DESIGN.md#desktop-design-system) for colour roles,
layout, typography and component ownership.

Use the Inter typeface for text and Space Grotesk for headings. Both are bundled
under `packaging/assets/` with their licences.

The setup and model access pages use one
set of `hsl()` colours inline. The sign-in and download pages use another set,
held as CSS variables. A new page reuses the variables from the page nearest
to it. Do not add a third palette.

The desktop and setup windows share the website palette, typography,
rounded cards, 44-pixel actions and contrasting focus indicators. The sidebar uses
an opaque tint. The operating system draws window frames, permission prompts,
licence screens and tray menus. Setup follows the saved appearance or uses the
system theme on first run.

The desktop window uses installed Inter and Space Grotesk when available,
with the system font as fallback. Linux packaging builds the pinned Tk
source with Xft for scalable fonts. Install libxft-dev and libxss-dev
alongside the existing Linux build dependencies.

## Desktop visual checks

From `router/`, run `python3.14 tools/desktop_preview.py` with a graphical
Python that includes Tk. This uses sample data. An optional `--helper`
accepts the compiled native menu binary for the current operating system.
Choose **Providers → Manage key → Enter my own OpenRouter API key** to review the read-only sample.
Choose **Support → Repair** to preview setup progress. Close the standalone
window or select **Quit** to exit the tray preview.

The desktop visual workflow runs the shipped window code with pinned runtimes
on Linux, Windows and macOS. Use a clean graphical runner for screenshots.
Both themes include setup, progress, sign-in choices and masked keys for each
provider. The `--dialogs` option also captures native fallback windows. The workflow compiles the native menu and opens it on Windows,
macOS or a private Linux GTK host. The Linux check also reads the published
menu properties to catch unwanted check boxes. Use these checks only on a
disposable desktop with no personal data. Review the captured windows and
compare them with the previous accepted version. Missing displays, clipped
buttons and failed interactions fail the check. Native tray presentation,
assistant restarts, installer upgrade and OS permissions still need manual
acceptance. Never distribute a build on the strength of screenshots alone.

## Checks

`tests/test_popup_style.py` pins the shared title, the icon and the plain
vocabulary on every platform. It fails when a module restates the title or
icon, or starts a dialog tool of its own.
