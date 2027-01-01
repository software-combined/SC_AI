"""Local application window. The controller owns all actions and their lifetime."""
import os
import subprocess
import tkinter as tk
from tkinter import font, ttk

from native_payload import load

pages = load('desktop_pages')
dialog = load('client_dialog')
ROUTES = dict(zip(('overview', 'access', 'services', 'settings', 'support', 'updates'), pages.PAGES))
ROUTES.update(codex='codex', claude='claude', add='add', models_codex='Codex models', models_claude='Claude models')
theme = load('desktop_theme')
MARK = dialog.ICON.with_name('router-mark.png')


def dark_mode(system):
    if system == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                return not winreg.QueryValueEx(key, 'AppsUseLightTheme')[0]
        except OSError:
            return False
    if 'dark' in os.getenv('GTK_THEME', '').lower():
        return True
    args = (['/usr/bin/defaults', 'read', '-g', 'AppleInterfaceStyle'] if system == 'aqua'
            else ['/usr/bin/gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme'])
    try:
        return b'dark' in subprocess.check_output(args, timeout=1, stderr=subprocess.DEVNULL).lower()
    except (OSError, subprocess.SubprocessError):
        return False


class Window:
    def __init__(self, send, dark=None, preference=None):
        self.send = send
        theme.sharpen()
        self.root = tk.Tk(className='SCGRouter')
        try:
            self._configure(dark, preference)
        except Exception:
            self.root.destroy()
            raise

    def _configure(self, dark, preference):
        root = self.root
        root.withdraw()
        root.title(dialog.TITLE)
        root.protocol('WM_DELETE_WINDOW', root.withdraw)
        root.bind('<Escape>', lambda _: self.show() if self.page not in pages.PAGES else root.withdraw())
        system = root.tk.call('tk', 'windowingsystem')
        artwork = tk.PhotoImage(file=str(dialog.ICON))
        width, height, self.scale, self.density = theme.window_metrics(
            system, root.winfo_screenwidth(), root.winfo_screenheight(), theme.density(root, system))
        self.icon = theme.art.artwork(self, MARK, self.dp(36))
        # Keep 570 px for Dock magnification. Retina Tk doubles each dimension.
        root.iconphoto(True, *([artwork.subsample(3)] if system == 'aqua' else
                               [tk.PhotoImage(master=root, file=str(MARK)), self.icon]))
        self.preference = preference
        self.motion = preference.with_name('desktop-motion') if preference else None
        self.animate = not self.motion or not self.motion.exists()
        self.images, self.radios, self.glyphs, self.corners = [], {}, {}, {}
        self.appearance = 'system'
        if preference:
            try:
                value = preference.read_text().strip()
                if value in ('dark', 'light'):
                    self.appearance = value
            except (OSError, UnicodeError):
                pass
        self.system_dark = dark_mode(system) if dark is None else dark
        self.dark = self.system_dark if self.appearance == 'system' else self.appearance == 'dark'
        root.geometry('%dx%d' % (width, height))
        root.resizable(False, False)
        families = set(font.families(root))
        self.family = 'Inter' if 'Inter' in families else font.nametofont('TkDefaultFont').actual('family')
        self.display = 'Space Grotesk' if 'Space Grotesk' in families else self.family
        theme.setup(self)
        self.auto_check = self.refresh_harnesses = False
        self.shell = self.content = self.picker = None
        self.page, self.previous = 'Harnesses', None
        self.narrow = False
        self.busy = self.installing = False
        self.actions = {}
        root.bind('<MouseWheel>', lambda e: self.scroll(-1 if e.delta > 0 else 1))
        for key, step in [('<Button-4>', -1), ('<Button-5>', 1), ('<Next>', 8), ('<Prior>', -8)]:
            root.bind(key, lambda _, n=step: self.scroll(n))
        root.bind('<FocusIn>', self.reveal)

    def px(self, pixels):
        """Text size."""
        return round(pixels * self.scale)

    def dp(self, pixels):
        """Any other distance: padding, lines, icons and corners."""
        return round(pixels * self.density)

    def scroll(self, step):
        if hasattr(self, 'canvas'):
            self.canvas.yview_scroll(step * self.dp(28), 'units')

    def reveal(self, event):
        if event.widget in self.actions.values() and hasattr(self, 'canvas'):
            y = event.widget.winfo_rooty() - self.canvas.winfo_rooty()
            if y < 0 or y + event.widget.winfo_height() > self.canvas.winfo_height():
                self.canvas.yview_moveto((self.canvas.canvasy(0) + y - 10) / max(1, self.body.winfo_height()))

    def show(self, page='Harnesses'):
        self.navigate(page)
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def navigate(self, page):
        self.auto_check = page == 'About'
        self.refresh_harnesses = page == 'Harnesses'
        if self.page != page:
            self.picker = None
        self.page = page
        if page not in pages.PAGES:
            self.previous = None

    def visit(self, action):
        if action == 'motion.toggle':
            load('desktop_mesh').toggle(self)
        elif action.startswith('app.'):
            self.navigate(ROUTES[action[4:]])
        elif not self.busy:
            self.send(action)

    def group_right(self, parent):
        frame = tk.Frame(parent, bg=parent['bg'])
        frame.pack(side='right', padx=(self.dp(10), 0))
        return frame

    def group(self, parent, gap=6):
        frame = tk.Frame(parent, bg=parent['bg'])
        frame.pack(fill='x', pady=self.dp(gap), padx=self.dp(24) if parent == self.body else 0)
        return frame

    def text(self, parent, value, size=11, *, bold=False, muted=False, gap=2, color=None, wrap=True):
        label = tk.Label(parent, text=value, bd=0, padx=0,
                         font=(self.display if size >= 14 else self.family,
                               -self.px(round(size * 1.34)), 'bold' if bold else 'normal'),
                         bg=parent['bg'], fg=color or (self.muted if muted else self.ink),
                         anchor='w', justify='left', wraplength=self.dp(510 if not self.narrow else 280))
        label.pack(fill='x', pady=tuple(map(self.dp, gap)) if isinstance(gap, tuple) else self.dp(gap),
                   padx=self.dp(24) if parent == getattr(self, 'body', None) else 0)
        if wrap:
            label.bind('<Configure>', lambda e: label.configure(wraplength=max(50, e.width-6)))
        return label

    def caption(self, title):
        self.text(self.body, title.upper(), 10, bold=True, color=self.accent, gap=5)

    def harness_title(self, parent, name, label):
        title = self.text(parent, label, 15, bold=True)
        asset = 'openai.png' if name == 'codex' else 'anthropic.png'
        if asset not in self.glyphs:
            self.glyphs[asset] = theme.art.artwork(self, dialog.ICON.with_name(asset), self.dp(42))
        title.configure(image=self.glyphs[asset], compound='left', text='  ' + label)

    def button(self, parent, label, action, primary=False):
        style = 'Primary' if primary else 'Base'
        if action.endswith('.disconnect') or action == 'worlds.remove':
            style = 'Danger'
        if parent['bg'] == self.bg:
            style += 'Outer'
        button = ttk.Button(parent, text=label, command=lambda: self.visit(action),
                            style=style + '.TButton')
        side = 'right' if style.startswith('Danger') else 'left'
        gap = self.dp(6) if len(parent.winfo_children()) > 1 and not self.narrow else 0
        button.pack(side='top' if self.narrow else side, padx=(gap, 0), pady=self.dp(3), anchor='w')
        if self.busy and not action.startswith('app.'):
            button.state(['disabled'])
        self.actions[action] = button
        return button

    def wrap(self, controls, last):
        """Move the last buttons to a second row when a wide font leaves no room for them."""
        buttons = controls.winfo_children()
        if self.viewport.winfo_width() <= 1:
            self.root.update_idletasks()
        room = self.viewport.winfo_width() - self.dp(24 * 2 + 16 * 2 + 4)
        if self.narrow or room <= 0 or sum(b.winfo_reqwidth() + self.dp(6) for b in buttons) <= room:
            return
        row = tk.Frame(controls, bg=controls['bg'])
        row.pack(side='bottom', fill='x', pady=(self.dp(6), 0), before=buttons[0])
        for button in buttons[-last:]:
            button.pack(in_=row)
            button.lift(row)

    def panel(self):
        return theme.panel(self, self.body, 12 if self.narrow else 16)

    def row(self, title, summary='', button='', action='', primary=False):
        panel = self.panel()
        if button and not self.narrow:
            controls = self.group_right(panel)
            self.button(controls, button, action, primary)
        self.text(panel, title, 12, bold=True)
        if summary:
            self.text(panel, summary, 10, muted=True)
        if button and self.narrow:
            self.button(self.group(panel), button, action, primary)

    def toggle(self, title, value, action):
        self.flag = tk.BooleanVar(self.root, value)
        panel = self.panel()
        control = theme.toggle(self, panel, title, action)
        if self.busy:
            control.configure(state='disabled')
        self.actions[action] = control

    def connection(self, label, choices):
        selected = next(key for key, _, _, active in choices if active)
        self.target = tk.StringVar(self.root, selected)
        self.text(self.body, 'Which connection should ' + label + ' use?', 13, bold=True)
        group = self.panel()
        rows = {}
        style = 'Compact.Connection.TRadiobutton' if self.narrow else 'Connection.TRadiobutton'

        def select():
            for key, (frame, text, caption) in rows.items():
                active = key == self.target.get()
                color = self.selected if active else self.surface
                for widget in (frame, text, caption):
                    widget.configure(bg=color)
            review.state(['disabled' if self.busy or self.target.get() == selected else '!disabled'])

        for action, title, summary, _ in choices:
            if rows:
                tk.Frame(group, bg=self.border, height=self.dp(1)).pack(fill='x')
            frame = tk.Frame(group, bg=self.surface, padx=self.dp(12), pady=self.dp(8))
            frame.pack(fill='x')
            radio = ttk.Radiobutton(frame, text='  ' + title, value=action, variable=self.target, command=select,
                                    image=(self.radio[0], 'selected', self.radio[1]), compound='left',
                                    style=style)
            radio.pack(fill='x', anchor='w')
            if self.busy:
                radio.configure(state='disabled')
            text = tk.Frame(frame, bg=self.surface)
            text.pack(fill='x', padx=(self.dp(32), self.dp(4)))
            caption = self.text(text, summary, 10, muted=True)
            rows[action] = (frame, text, caption)
            for widget in (frame, text, caption):
                widget.bind('<Button-1>', lambda _, r=radio: r.invoke())
            self.actions[action] = radio
            for key, offset in (('<Up>', -1), ('<Down>', 1), ('<Left>', -1), ('<Right>', 1)):
                radio.bind(key, lambda _, k=action, n=offset: move(k, n))
        def move(key, offset):
            keys = list(rows)
            radio = self.actions[keys[(keys.index(key) + offset) % len(keys)]]
            radio.focus_set()
            radio.invoke()
            return 'break'

        controls = self.group(self.body)
        review = self.button(controls, 'Review change', 'review', True)
        review.configure(command=lambda: self.visit(self.target.get()))
        self.button(controls, 'Cancel', 'app.overview')
        select()

    def pump(self, facts, busy=None, checked=None, feedback=''):
        self.root.update()
        if not self.root.winfo_exists():
            return
        if self.root.state() == 'withdrawn':
            return
        channel = facts.get('update', {}).get('channel')
        if self.page == 'About' and channel != getattr(self, 'channel', None):
            self.auto_check = True
        self.channel = channel
        if self.auto_check and not pages.paused(facts) and not busy and facts.get('update'):
            self.auto_check = False
            self.send('updates.review')
        # On macOS a queued Configure event can describe an earlier window size.
        self.narrow = self.root.winfo_width() < 800 * self.density
        if self.picker and self.picker.finish():
            self.previous = None
        status = facts.get('status') if self.picker else repr(facts)
        data = (self.page, self.narrow, status, busy, checked, feedback)
        if self.previous == data:
            if self.picker:
                self.fit_body()
            self.draw_mesh()
            return
        self.previous = data
        self.busy = bool(busy)
        self.installing = feedback or 'Starting the update.' if busy == 'Updating…' else ''
        self.actions.clear()
        if self.page not in ('codex', 'claude'):
            self.target = None
        layout = load('desktop_layout')
        old = layout.prepare(self, facts, busy, feedback)
        if facts.get('version') is not None and facts.get('status') != 'Checking setup…':
            pages.render(self, facts, self.page, checked)
        layout.present(self, old)
        self.draw_mesh()
