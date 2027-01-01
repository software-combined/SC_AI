"""Persistent navigation and staged page rendering for the Router window."""
import tkinter as tk
from tkinter import font, ttk
from native_payload import load


def sidebar(ui, facts):
    ui.nav_buttons = {}
    pages, theme = load('desktop_pages'), load('desktop_theme')
    rail = tk.Frame(ui.shell, bg=ui.rail, padx=ui.dp(12), pady=ui.dp(16))
    rail.pack(side='top' if ui.narrow else 'left', fill='x' if ui.narrow else 'y')
    brand = tk.Label(rail, image=ui.icon, text='  ' + load('client_dialog').TITLE, compound='left',
                     font=(ui.display, -ui.px(17), 'bold'), anchor='w', bg=ui.rail, fg=ui.ink)
    brand.pack(fill='x', pady=(0, ui.dp(8 if ui.narrow else 18)))
    current = 'Providers' if ui.page == 'add' else ui.page if ui.page in pages.PAGES else 'Harnesses'
    if ui.narrow:
        nav = ttk.Combobox(rail, values=pages.PAGES, state='readonly')
        nav.set(current)
        nav.pack(fill='x')
        ui.nav = nav
        nav.bind('<<ComboboxSelected>>', lambda _: ui.navigate(nav.get()))
    else:
        # One width for every status, so the page does not shift when an action starts.
        status = font.Font(ui.root, font=(ui.family, -ui.px(14), 'bold'))
        widest = max(map(status.measure, (
            '●  Checking for updates', '●  Removing connection', '●  Checking harnesses')))
        rail.configure(width=widest + ui.dp(56))
        rail.pack_propagate(False)
        # These come first, so a short window never cuts off the version or the status.
        ui.text_at_bottom = tk.Label(rail, text='Version ' + facts.get('version', 'Unknown'),
                                     bg=ui.rail, fg=ui.muted, anchor='w', font=(ui.family, -ui.px(13)))
        ui.text_at_bottom.pack(side='bottom', fill='x', padx=ui.dp(10))
        if facts.get('preview'):
            sample = tk.Label(rail, text='Preview  ·  Sample data', bg=ui.rail, fg=ui.accent, anchor='w',
                              font=(ui.family, -ui.px(13), 'bold'))
            sample.pack(side='bottom', fill='x', padx=ui.dp(10), pady=ui.dp(4))
        status_button(ui, rail)
        for page in pages.PAGES:
            active = page == current
            button = ttk.Button(rail, text=page, command=lambda p=page: ui.navigate(p),
                                padding=tuple(map(ui.dp, (38, 5, 12, 5))),
                                style='Selected.TButton' if active else 'Nav.TButton')
            button.pack(fill='x', pady=ui.dp(2))
            ui.nav_buttons[page] = button
            glyph = tk.Label(button, image=theme.icon(ui, page, ui.accent if active else ui.muted),
                             bg=ui.selected if active else ui.rail, bd=0)
            glyph.place(x=ui.dp(13), rely=.5, anchor='w')
            glyph.bind('<Button-1>', lambda _, b=button: b.invoke())
            if page == 'Services':
                # Separate configuration from the harness, provider and service lists.
                tk.Frame(rail, height=ui.dp(1), bg=ui.border).pack(fill='x', pady=ui.dp(7), padx=ui.dp(10))
        tk.Frame(ui.shell, bg=ui.border, width=ui.dp(1)).pack(side='left', fill='y')
    heading = tk.Frame(ui.shell, bg=ui.bg, padx=ui.dp(14 if ui.narrow else 24))
    heading.pack(fill='x', pady=(ui.dp(12 if ui.narrow else 18), ui.dp(6)))
    if ui.narrow:
        status_button(ui, heading)
    ui.title = ui.text(heading, '', 19, bold=True)
    ui.scan = ttk.Button(heading, text='Check again', style='BaseOuter.TButton',
                         command=lambda: ui.visit('harnesses.detect'))
    ui.viewport = tk.Frame(ui.shell, bg=ui.bg)
    ui.viewport.pack(fill='both', expand=True)


def status_button(ui, parent):
    ui.status = ttk.Button(parent, command=lambda: ui.navigate('Settings'))
    ui.status.pack(side='bottom', fill='none' if ui.narrow else 'x', anchor='w', pady=ui.dp(5))


def prepare(ui, facts, busy, feedback):
    # Keep the old view mapped until its replacement has finished geometry and painting.
    key = (ui.dark, ui.narrow, bool(facts.get('preview')))
    old = ui.content
    if ui.shell is None or ui.shell_key != key:
        old = ui.shell
        ui.shell_key = key
        ui.shell = tk.Frame(ui.root, bg=ui.bg)
        ui.shell.place(relwidth=1, relheight=1)
        if old:
            ui.shell.lower(old)
        sidebar(ui, facts)
    else:
        current = 'Providers' if ui.page == 'add' else ui.page if ui.page in ui.nav_buttons else 'Harnesses'
        if ui.narrow:
            ui.nav.set(ui.page if ui.page in load('desktop_pages').PAGES else current)
        else:
            ui.text_at_bottom.configure(text='Version ' + facts.get('version', 'Unknown'))
            for page, button in ui.nav_buttons.items():
                active = page == current
                style = 'Selected.TButton' if active else 'Nav.TButton'
                if str(button['style']) != style:
                    button.configure(style=style)
                    glyph = button.winfo_children()[0]
                    bg, fg = (ui.selected, ui.accent) if active else (ui.rail, ui.muted)
                    glyph.configure(bg=bg, image=load('desktop_theme').icon(ui, page, fg))
    ui.content = tk.Frame(ui.viewport, bg=ui.bg)
    ui.content.place(relwidth=1, relheight=1)
    if old and old.master == ui.viewport:
        ui.content.lower(old)
    ui.canvas = canvas = tk.Canvas(ui.content, bg=ui.bg, highlightthickness=0, yscrollincrement=1)
    canvas.pack(fill='both', expand=True)
    ui.bar = ttk.Scrollbar(ui.content, command=canvas.yview)
    canvas.configure(yscrollcommand=ui.bar.set)
    ui.body = tk.Canvas(canvas, bg=ui.bg, height=1, width=1, highlightthickness=0)
    win = canvas.create_window(0, 0, anchor='nw', window=ui.body)
    # Content can request a different height without a Configure on the fixed canvas item.
    height = None

    def fit(event=None):
        nonlocal height
        if ui.canvas != canvas:
            return
        if event and event.widget == canvas:
            canvas.itemconfigure(win, width=event.width)
        requested = ui.body.winfo_reqheight()
        if event is None and requested == height:
            return
        height = requested
        body_height = max(height, canvas.winfo_height())
        canvas.itemconfigure(win, height=body_height)
        canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), body_height))
        if height > canvas.winfo_height()+2 and canvas.winfo_height() > 1:
            if not ui.bar.winfo_manager():
                ui.bar.pack(side='right', fill='y', before=canvas)
        elif ui.bar.winfo_manager():
            ui.bar.pack_forget()

    ui.fit_body = fit
    canvas.bind('<Configure>', fit)
    ui.body.bind('<Configure>', fit)
    ui.draw_mesh = load('desktop_mesh').paint(ui, canvas, ui.body)
    title = {'codex': 'Codex connection', 'claude': 'Claude connection', 'add': 'Add provider'}.get(ui.page, ui.page)
    status = busy or facts['status']
    ok = status == 'Running'
    ui.status.configure(text='●  ' + ('Router running  ›' if ok else status.rstrip('…')),
                        style='GoodOuter.TButton' if ok else 'AttentionOuter.TButton')
    ui.title.configure(text=title)
    if ui.page == 'Harnesses':
        ui.scan.configure(text='Checking' if busy == 'Checking harnesses…' else 'Check again')
        ui.scan.pack(before=ui.title, side='right')
        ui.scan.state(['disabled' if busy else '!disabled'])
        ui.actions['harnesses.detect'] = ui.scan
    else:
        ui.scan.pack_forget()
    if ui.narrow and facts.get('preview'):
        ui.text(ui.body, 'Preview  ·  Sample data', 10, color=ui.accent)
    if feedback and not (ui.installing and ui.page == 'About'):
        ui.text(ui.body, feedback, 10, color=ui.accent)
    return old


def _queue_text(widget):
    if isinstance(widget, tk.Label):
        widget.event_generate('<Expose>', width=widget.winfo_width(), height=widget.winfo_height())
    for child in widget.winfo_children():
        _queue_text(child)


def present(ui, old):
    ui.root.update_idletasks()
    ui.fit_body()
    if old:
        view = ui.content if old.master == ui.viewport else ui.shell
        # X11 waits until the page is raised to request a repaint. Queue its
        # text first so the backgrounds do not appear a frame before the labels.
        if ui.root.tk.call('tk', 'windowingsystem') == 'x11':
            _queue_text(view)
        view.lift()
        ui.root.update_idletasks()
        old.destroy()
    ui.root.update()
