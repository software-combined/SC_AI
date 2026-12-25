"""Persistent navigation and staged page rendering for the Router window."""
import tkinter as tk
from tkinter import ttk
from native_payload import load


def sidebar(ui, facts):
    ui.nav_buttons = {}
    pages, theme = load('desktop_pages'), load('desktop_theme')
    rail = tk.Frame(ui.shell, bg=ui.rail, padx=12, pady=16)
    rail.pack(side='top' if ui.narrow else 'left', fill='x' if ui.narrow else 'y')
    brand = tk.Label(rail, image=ui.icon, text='  ' + load('client_dialog').TITLE, compound='left',
                     font=(ui.display, -ui.px(17), 'bold'), anchor='w', bg=ui.rail, fg=ui.ink)
    brand.pack(fill='x', pady=(0, 8 if ui.narrow else 18))
    current = 'Providers' if ui.page == 'add' else ui.page if ui.page in pages.PAGES else 'Harnesses'
    if ui.narrow:
        nav = ttk.Combobox(rail, values=pages.PAGES, state='readonly')
        nav.set(current)
        nav.pack(fill='x')
        ui.nav = nav
        nav.bind('<<ComboboxSelected>>', lambda _: ui.navigate(nav.get()))
    else:
        for page in pages.PAGES:
            active = page == current
            button = ttk.Button(rail, text=page, command=lambda p=page: ui.navigate(p),
                                padding=(38, 6, 12, 6), style='Selected.TButton' if active else 'Nav.TButton')
            button.pack(fill='x', pady=3)
            ui.nav_buttons[page] = button
            glyph = theme.icon(ui, button, page, ui.accent if active else ui.muted,
                               ui.selected if active else ui.rail)
            glyph.place(x=13, rely=.5, anchor='w')
            glyph.bind('<Button-1>', lambda _, b=button: b.invoke())
            if page == 'Services':
                # Separate configuration from the harness, provider and service lists.
                tk.Frame(rail, height=1, bg=ui.border).pack(fill='x', pady=9, padx=10)
        ui.text_at_bottom = tk.Label(rail, text='Version ' + facts.get('version', 'Unknown'),
                                     bg=ui.rail, fg=ui.muted, anchor='w', font=(ui.family, -ui.px(13)))
        ui.text_at_bottom.pack(side='bottom', fill='x', padx=10)
        if facts.get('preview'):
            tk.Label(rail, text='Preview  ·  Sample data', bg=ui.rail, fg=ui.accent, anchor='w',
                     font=(ui.family, -ui.px(13), 'bold')).pack(side='bottom', fill='x', padx=10, pady=4)
        tk.Frame(ui.shell, bg=ui.border, width=1).pack(side='left', fill='y')
    heading = tk.Frame(ui.shell, bg=ui.bg, padx=14 if ui.narrow else 24)
    heading.pack(fill='x', pady=(12 if ui.narrow else 18, 6))
    ui.status = ttk.Button(heading if ui.narrow else rail, command=lambda: ui.navigate('Settings'))
    ui.status.pack(side='bottom', anchor='w', pady=5)
    ui.title = ui.text(heading, '', 19, bold=True)
    ui.scan = ttk.Button(heading, text='Check again', style='BaseOuter.TButton',
                         command=lambda: ui.visit('harnesses.detect'))
    ui.viewport = tk.Frame(ui.shell, bg=ui.bg)
    ui.viewport.pack(fill='both', expand=True)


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
                    glyph.configure(bg=bg)
                    for part in glyph.find_all():
                        if glyph.type(part) == 'line':
                            glyph.itemconfigure(part, fill=fg)
                        else:
                            glyph.itemconfigure(part, fill=bg, outline=fg)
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
    def fit(event):
        if ui.canvas != canvas:
            return
        if event.widget == canvas:
            canvas.itemconfigure(win, width=event.width)
        height = ui.body.winfo_reqheight()
        body_height = max(height, canvas.winfo_height())
        canvas.itemconfigure(win, height=body_height)
        canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), body_height))
        if height > canvas.winfo_height()+2 and canvas.winfo_height() > 1:
            if not ui.bar.winfo_manager():
                ui.bar.pack(side='right', fill='y', before=canvas)
        elif ui.bar.winfo_manager():
            ui.bar.pack_forget()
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
        ui.scan.pack(before=ui.title, side='right', padx=12)
        ui.scan.state(['disabled' if busy else '!disabled'])
        ui.actions['harnesses.detect'] = ui.scan
    else:
        ui.scan.pack_forget()
    if ui.narrow and facts.get('preview'):
        ui.text(ui.body, 'Preview  ·  Sample data', 10, color=ui.accent)
    if feedback and not busy:
        ui.text(ui.body, feedback, 10, color=ui.accent)
    return old


def _queue_text(widget):
    if isinstance(widget, tk.Label):
        widget.event_generate('<Expose>', width=widget.winfo_width(), height=widget.winfo_height())
    for child in widget.winfo_children():
        _queue_text(child)


def present(ui, old):
    ui.root.update_idletasks()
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
