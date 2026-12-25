"""Shared colours and scalable, keyboard-accessible controls for the desktop."""
import tkinter as tk
from tkinter import ttk


def shape(ui, fill, edge, radius=8, *, dot=None):
    # A small, stretchable image keeps rounded edges on real ttk buttons.
    size = radius * 2 + 1
    # ttk tiles the centre and edges on every hover. A 1px centre requires
    # thousands of image copies on Windows. Only radio dots need a circle.
    dx, dy = (47, 15) if dot is None else (0, 0)
    image = tk.PhotoImage(master=ui.root, width=size + dx, height=size + dy)
    for y in range(size):
        for x in range(size):
            d = ((x - radius) ** 2 + (y - radius) ** 2) ** .5
            if d <= radius + .25:
                color = edge if d > radius - 1 else fill
                if dot and d < radius * .45:
                    color = edge
                image.put(color, (x + (dx if x > radius else 0), y + (dy if y > radius else 0),
                                  x + 1 + (dx if x >= radius else 0), y + 1 + (dy if y >= radius else 0)))
    ui.images.append(image)
    return image


# Light and dark roles for the desktop window and every themed dialog.
_COLOURS = {
    'bg': ('#f8f5ec', '#000000'),
    'rail': ('#fffdf7', '#101010'),
    'surface': ('#ffffff', '#1c1c1c'),
    'ink': ('#141414', '#f4f1ea'),
    'muted': ('#5e5b55', '#cfcac0'),
    'border': ('#d4cfc2', '#3a3936'),
    'input': ('#918b80', '#736f67'),
    'primary': ('#ffe97a', '#ffe97a'),
    'on_primary': ('#141414', '#141414'),
    'hover': ('#fff1a8', '#fff1a8'),
    'selected': ('#fff1a8', '#302b19'),
    'accent': ('#705100', '#ffe97a'),
    'tint': ('#e7d46a', '#60552a'),
    'ring': ('#775400', '#ffe97a'),
    'secondary': ('#f4f1ea', '#292824'),
    'good': ('#226543', '#9edbb6'),
    'positive': ('#e2f3e9', '#143328'),
    'danger': ('#a12622', '#ffa89e'),
    'mesh': ('#e4dece', '#292824'),
    'track': ('#287b55', '#30835c'),
}


def palette(dark):
    return {role: pair[1 if dark else 0] for role, pair in _COLOURS.items()}


def window_metrics(system, width, height):
    # Pixel fonts bypass Linux desktop scaling. Leave padding at its normal size.
    width, height = width - 32, height - 96
    if system == 'x11':
        scale = min(1.25, 1.25 * width / 1024, 1.25 * height / 570)
        return min(width, 1024), min(height, 570), max(1, scale)
    return min(width, 860), min(height, 500), 1


def setup(ui):
    for role, colour in palette(ui.dark).items():
        setattr(ui, role, colour)
    ui.root.configure(bg=ui.bg)
    style = ttk.Style(ui.root)
    name = 'softcom-dark' if ui.dark else 'softcom-light'
    if name in style.theme_names():
        style.theme_use(name)
        ui.radio = ui.radios[name]
        return
    style.theme_create(name, parent='clam')
    style.theme_use(name)
    ui.radio = [shape(ui, ui.surface, ui.muted, 9, dot=False),
                shape(ui, ui.selected, ui.accent, 9, dot=True)]
    ui.radios[name] = ui.radio
    # Classic macOS buttons paint a light bezel over the dark surface.
    for tag, padding, font in (('Dialog', 11, (ui.family, -ui.px(14))),
                               ('Connection', (4, 1), (ui.family, -ui.px(15), 'bold'))):
        radio = tag + '.TRadiobutton'
        style.element_create(tag, 'image', shape(ui, ui.surface, ui.border if tag == 'Dialog' else ui.surface, 4),
                             ('focus', 'selected', shape(ui, ui.selected, ui.ring, 4)),
                             ('focus', shape(ui, ui.surface, ui.ring, 4)),
                             ('selected', shape(ui, ui.selected, ui.selected, 4)), border=4, sticky='nsew')
        style.layout(radio, [(tag, {'sticky': 'nsew', 'children': [
            ('Radiobutton.padding', {'sticky': 'nsew', 'children': [('Radiobutton.label', {'sticky': 'nsew'})]})]})])
        style.configure(radio, font=font, foreground=ui.ink, background=ui.surface, anchor='w', padding=padding)
        style.map(radio, foreground=[('disabled', ui.muted), ('selected', ui.accent if tag == 'Dialog' else ui.ink)],
                  background=[('selected', ui.selected), ('active', ui.surface)])
    style.configure('Compact.Connection.TRadiobutton', wraplength=206)
    style.layout('Switch.TCheckbutton', [('Checkbutton.focus', {'children': [('Checkbutton.label', {})]})])
    style.configure('Switch.TCheckbutton', background=ui.surface, focuscolor=ui.ring)
    style.map('Switch.TCheckbutton', background=[('active', ui.surface)])
    for tag, bg, fg, edge, hover in (
            ('Base', ui.surface, ui.ink, ui.input, ui.selected),
            ('Danger', ui.surface, ui.danger, ui.surface, ui.secondary),
            ('Primary', ui.primary, ui.on_primary, ui.primary, ui.hover),
            ('BaseOuter', ui.surface, ui.ink, ui.input, ui.selected),
            ('PrimaryOuter', ui.primary, ui.on_primary, ui.primary, ui.hover),
            ('GoodOuter', ui.positive, ui.good, ui.positive, ui.positive),
            ('AttentionOuter', ui.selected, ui.accent, ui.selected, ui.selected),
            ('Nav', ui.rail, ui.muted, ui.rail, ui.secondary),
            ('Choice', ui.selected, ui.accent, ui.tint, ui.selected),
            ('Selected', ui.selected, ui.accent, ui.tint, ui.selected)):
        name = tag + '.TButton'
        style.element_create(tag, 'image', shape(ui, bg, edge),
                             ('disabled', shape(ui, ui.bg, ui.border)),
                             ('focus', shape(ui, bg, ui.ring)),
                             ('active', shape(ui, hover, hover)), border=8, sticky='nsew')
        style.layout(name, [(tag, {'sticky': 'nsew', 'children': [
            ('Button.padding', {'sticky': 'nsew', 'children': [('Button.label', {'sticky': 'nsew'})]})]})])
        base = ui.rail if tag in ('Nav', 'Selected') else ui.bg if tag.endswith('Outer') else ui.surface
        style.configure(name, background=base,
                        foreground=fg, padding=(8, 5),
                        anchor='w', width=0, font=(ui.family, -ui.px(14), 'normal' if tag == 'Nav' else 'bold'))
        style.map(name, background=[('disabled', base), ('active', base)],
                  foreground=[('disabled', ui.muted), ('active', ui.accent if tag.startswith('Base') else fg)])


def appearance(ui, value):
    if value == ui.appearance:
        return
    if ui.preference:
        from native_payload import load
        try:
            load('atomic_write').replace_text(ui.preference, value + '\n')
        except (OSError, ValueError):
            load('native_dialog').message('Could not save the appearance. Please try again.')
            return
    ui.appearance = value
    ui.dark = ui.system_dark if value == 'system' else value == 'dark'
    setup(ui)
    ui.previous = None


def toggle(ui, panel, title, action):
    # Keep native keyboard and focus behaviour, including Space to toggle.
    art = []
    for active in (False, True):
        image = tk.PhotoImage(master=ui.root, width=40, height=24)
        for x in range(40):
            for y in range(24):
                if (x - min(28, max(11, x)))**2 + (y - 11.5)**2 <= 121:
                    color = ui.track if active else ui.input
                    if (x - (28 if active else 11))**2 + (y - 11.5)**2 <= 64:
                        color = '#ffffff'
                    image.put(color, (x, y))
        art.append(image)
    button = ttk.Checkbutton(panel, image=(art[0], 'selected', art[1]), variable=ui.flag,
                             style='Switch.TCheckbutton', command=lambda: ui.visit(action))
    button.images = art
    button.flag = ui.flag
    button.pack(side='right', padx=8)
    label = ui.text(panel, title, 12, bold=True, gap=8)
    label.bind('<Button-1>', lambda _: button.invoke())
    return button


def pairing_code(ui, parent, rows):
    """Black on white in both themes, because phone cameras expect that."""
    size = max(3, ui.px(216) // len(rows))
    canvas = tk.Canvas(parent, width=size * len(rows), height=size * len(rows), bg='#ffffff', highlightthickness=0)
    canvas.pack(pady=(14, 0))
    for y, row in enumerate(rows):
        for x, cell in enumerate(row):
            if cell == '1':
                canvas.create_rectangle(x * size, y * size, (x + 1) * size, (y + 1) * size, fill='#000000', width=0)


def selector(ui, title, choices, current, prefix, note=''):
    panel = ui.panel()
    controls = ui.group_right(panel) if not ui.narrow else None
    ui.text(panel, title, 12, bold=True, gap=6)
    if note:
        ui.text(panel, note, 10, muted=True)
    if ui.narrow:
        controls = ui.group(panel)
    for value, label in choices:
        action = prefix + value
        button = ui.button(controls, label, action)
        if current == value:
            button.configure(style='Choice.TButton')
            button.configure(command=lambda: None, takefocus=False)
        elif prefix == 'appearance.':
            button.configure(command=lambda v=value: appearance(ui, v))


def panel(ui, parent, pad=20):
    # Canvas only paints the backing. Text and buttons stay accessible widgets.
    box = tk.Canvas(parent, bg=parent['bg'], highlightthickness=0, height=1, width=1)
    box.pack(fill='x', pady=5, padx=14 if ui.narrow else 24)
    inner = tk.Frame(box, bg=ui.surface)
    inner.pack(fill='x', padx=pad, pady=9)
    def paint(event):
        w, h, r = event.width-1, event.height-1, 26
        box.delete('panel')
        box.create_polygon(r, 0, w-r, 0, w, 0, w, r, w, h-r, w, h, w-r, h, r, h,
                           0, h, 0, h-r, 0, r, 0, 0, smooth=True, fill=ui.surface,
                           outline=ui.border, tags='panel')
    box.bind('<Configure>', paint)
    return inner


def icon(ui, parent, name, color, background):
    c = tk.Canvas(parent, width=22, height=22, bg=background, highlightthickness=0)
    def line(*coords):
        c.create_line(*coords, fill=color, width=2, capstyle='round', joinstyle='round')
    def circle(x, y, radius):
        c.create_oval(x-radius, y-radius, x+radius, y+radius, outline=color, width=2, fill=background)
    if name == 'Harnesses':
        for x in (3, 12):
            for y in (3, 12):
                c.create_rectangle(x, y, x+6, y+6, outline=color, width=2)
    elif name == 'Providers':
        line(6, 11, 16, 5)
        line(6, 11, 16, 17)
        for x, y in ((5, 11), (16, 5), (16, 17)):
            circle(x, y, 3)
    elif name == 'Services':
        for y in (3, 12):
            c.create_rectangle(3, y, 19, y+6, outline=color, width=2)
            line(6, y+3, 7, y+3)
    elif name == 'Settings':
        for x, y in ((8, 6), (14, 16)):
            line(3, y, 19, y)
            circle(x, y, 3)
    elif name == 'Support':
        circle(11, 11, 9)
        circle(11, 11, 4)
        for x in (-1, 1):
            for y in (-1, 1):
                line(11+3*x, 11+3*y, 11+6*x, 11+6*y)
    else:
        circle(11, 11, 9)
        line(11, 10, 11, 15)
        line(11, 6, 11, 7)
    return c
