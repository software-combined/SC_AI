# Softcom AI design and product decisions

## Desktop design system

Use the Software Combined website colours for the app, installer, sign-in choices,
provider key entry and confirmations. The shared components in `router/packaging/`
implement this design locally. The app runs without a connection to Hub.

### Colour roles

Use the named roles from `desktop_theme.palette()`. Change the palette and
this table together. Check text against its actual surface in both themes.
Normal text needs at least 4.5 to 1 contrast. Focus indicators need at least
3 to 1 against the surrounding surface. Pair status colours with words.

| Role | Light | Dark | Use |
|---|---|---|---|
| `bg` | `#f8f5ec` | `#000000` | Window canvas |
| `rail` | `#fffdf7` | `#101010` | Navigation background |
| `surface` | `#ffffff` | `#1c1c1c` | Cards, dialogs and fields |
| `ink` | `#141414` | `#f4f1ea` | Headings and body text |
| `muted` | `#5e5b55` | `#cfcac0` | Secondary text and icons |
| `border` | `#d4cfc2` | `#3a3936` | Cards and dividers |
| `input` | `#918b80` | `#736f67` | Field and button outlines |
| `primary` | `#ffe97a` | `#ffe97a` | Main action and progress |
| `on_primary` | `#141414` | `#141414` | Text on the main action |
| `hover` | `#fff1a8` | `#fff1a8` | Main action hover |
| `selected` | `#fff1a8` | `#302b19` | Current page and selected option |
| `accent` | `#705100` | `#ffe97a` | Selected text and attention states |
| `tint` | `#e7d46a` | `#60552a` | Selected outline |
| `ring` | `#775400` | `#ffe97a` | Keyboard focus |
| `secondary` | `#f4f1ea` | `#292824` | Navigation hover and progress track |
| `good` | `#226543` | `#9edbb6` | Positive status text |
| `positive` | `#e2f3e9` | `#143328` | Positive status background |
| `danger` | `#a12622` | `#ffa89e` | Remove connection |
| `mesh` | `#e4dece` | `#292824` | Decorative honeycomb |
| `track` | `#287b55` | `#30835c` | Enabled switch |

### Layout and controls

- Keep the standard window at 860 × 540 pixels on macOS and Windows. On Linux
  use 1024 × 570 pixels and enlarge text by 25% across the app and dialogs.
  Reduce the increase on smaller displays. Switching pages preserves the
  navigation rail and window size. Allow scrolling on smaller displays when
  content needs it. Keep focused controls visible.
- Keep every status fully visible. The version and status sit at the bottom of the
  rail and are placed before the page buttons, so a short window cannot cut them off.
- Windows draws at the display scale chosen by the person. Use `ui.px()` for text
  sizes and `ui.dp()` for every other distance, never a plain number of pixels.
- Tk does not smooth its own shapes. Draw corners, dots, switches, icons and logos
  through `desktop_art.py`, never as canvas polygons or with `subsample`.
- Use Space Grotesk for titles and Inter for body text, with the system font
  as fallback. Use a 25-pixel page title, 19-pixel dialog title, 15-pixel body,
  14-pixel action and 13-pixel supporting text at normal scale.
- Use opaque cards, fine borders and rounded corners. Start with 16 pixels of
  card padding, 20 pixels inside dialogs and 8 pixels between actions.
  Aim for 44-pixel controls. Let longer labels wrap above their actions.
- Use a single pale yellow primary action per decision. Keep related radio choices
  together. Use themed radio buttons and switches so the macOS system
  appearance cannot obscure text in the opposite app theme. Use a switch
  for a persistent on or off preference.
- Preserve the page order **Harnesses**, **Providers**, **Services**, **Settings**,
  **Support**, **About**. Keep both harnesses visible and distinguish missing, disabled
  and enabled installations. Show only configured providers before **Add provider**.
- **Services** holds optional extras. Leave each one uninstalled and switched off
  until the person chooses it, and show only the actions that work in its state.
- Use **System** on first run. Apply the same saved appearance to setup, dialogs
  and the main window. Respect native window frames, menus and permission prompts.

### Where to make a change

| Change | Owner | Review |
|---|---|---|
| Colours, buttons, indicators, cards or icons | `desktop_theme.py`, `desktop_art.py` | Check both themes, keyboard focus, and 100%, 125% and 150% scale |
| Navigation, window geometry or reusable rows | `desktop_layout.py`, `desktop_window.py` | Switch every page and test narrow displays |
| Page content or tray commands | `desktop_pages.py`, `desktop_control.py` | Keep command IDs and availability consistent |
| Optional services | `desktop_pages.py`, `worlds_service.py` | Check every state in both themes, and that a phone reads the pairing code |
| Update steps, delays and failures | `desktop_update.py` | Say what is happening, what it waits for and what comes next |
| Questions, notices, progress and key entry | `desktop_prompt.py`, `client_dialog.py` | Check Cancel, Escape, close, default action and error recovery |
| Native fallback and system integrations | `native_dialog.py`, `native/menu/` | Verify the platform icon, title and safe action |

Use a clear question, a short explanation of the effect and a separate action
area. Offer at most two buttons. Name the affected harnesses. Keep **Quit**
distinct from stopping the service. Mask key fields and use synthetic values
in previews. Never put a key in screenshots, commands, logs or the review gallery.

### Before accepting a visual change

1. Add or update a sample state in `tools/desktop_visual.py` for each affected
   interaction. Exercise both themes, including the relevant empty, busy,
   cancelled and failure states.
2. Run the [design checks](TESTING.md#desktop-design-checks). Fix clipping,
   unexpected scrollbars, missing focus and extra check marks at the shared owner.
3. Review the [visual galleries](UI-UX.md#desktop-visual-checks) for the same
   commit on Windows, macOS and Linux. Compare changed views with the
   previous accepted version and record platform gaps in the review.
4. If a shared rule changes intentionally, update this page and its tests in
   the same change. Keep release approval separate from gallery review.

## Product decisions

Standing product decisions the code keeps. Screen and dialog rules are in
[UI and UX](UI-UX.md).

The router has no request cap (`tools/check_policy_scans.py` keeps one from
returning); request size limits still apply. Compaction runs through a billable
summariser call. The picker combines the release registry with the model list
for the current key. At startup and every five minutes, Router checks which
versions the [OpenRouter family aliases](models/naming.md) select. A request
uses the exact target captured when it starts. A family choice follows later
changes. A saved exact ID stays on that version.

The picker lists every subscription row with its OpenRouter twin beside it.
An exhausted subscription row answers with the refusal message instead of
moving to its twin, because the picker reloads only when the client starts and
a moved row would show an OpenRouter-billed model under the subscription name.
