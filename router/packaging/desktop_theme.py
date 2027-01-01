"""Shared colours and scalable, keyboard-accessible controls for the desktop."""
import ctypes
import tkinter as tk
from tkinter import ttk

from native_payload import load

art = load('desktop_art')


def shape(ui, fill, edge, radius=8):
    # A small, stretchable image keeps rounded edges on real ttk buttons. ttk tiles
    # its centre on every hover, so a 1px centre costs thousands of copies on Windows.
    size = 2 * ui.dp(radius) + 1
    image = art.rounded(ui, size + 47, size + 15, ui.dp(radius), fill, edge, ui.dp(1))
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


def sharpen():
    """Ask Windows for real pixels, before the first window. Otherwise it stretches a small, blurred copy."""
    libraries = getattr(ctypes, 'windll', None)
    try:
        if libraries:
            libraries.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass  # The window still works, at the size and sharpness Windows chooses.


def density(root, system):
    """Real pixels for each layout pixel. macOS scales by itself."""
    return max(1, root.winfo_fpixels('1i') / 96) if system == 'win32' else 1


def window_metrics(system, width, height, density=1):
    """Window width and height, then the scale of text and the scale of everything else."""
    # Pixel fonts bypass Linux desktop scaling. Leave padding at its normal size.
    width, height = width - 32, height - 96
    if system == 'x11':
        scale = min(1.25, 1.25 * width / 1024, 1.25 * height / 570)
        return min(width, 1024), min(height, 570), max(1, scale), 1
    # A display too small for its own scale gets a smaller layout, not a cut-off one.
    density = max(1, min(density, width / 860, height / 540))
    return min(width, round(860 * density)), min(height, round(540 * density)), density, density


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
    ui.radio = [art.dot(ui, ui.dp(9), ui.surface, ui.muted, ui.dp(1.5), False),
                art.dot(ui, ui.dp(9), ui.selected, ui.accent, ui.dp(1.5), True)]
    ui.radios[name] = ui.radio
    # Classic macOS buttons paint a light bezel over the dark surface.
    for tag, padding, font in (('Dialog', ui.dp(11), (ui.family, -ui.px(14))),
                               ('Connection', (ui.dp(4), ui.dp(1)), (ui.family, -ui.px(15), 'bold'))):
        radio = tag + '.TRadiobutton'
        style.element_create(tag, 'image', shape(ui, ui.surface, ui.border if tag == 'Dialog' else ui.surface, 4),
                             ('focus', 'selected', shape(ui, ui.selected, ui.ring, 4)),
                             ('focus', shape(ui, ui.surface, ui.ring, 4)),
                             ('selected', shape(ui, ui.selected, ui.selected, 4)), border=ui.dp(4), sticky='nsew')
        style.layout(radio, [(tag, {'sticky': 'nsew', 'children': [
            ('Radiobutton.padding', {'sticky': 'nsew', 'children': [('Radiobutton.label', {'sticky': 'nsew'})]})]})])
        style.configure(radio, font=font, foreground=ui.ink, background=ui.surface, anchor='w', padding=padding)
        style.map(radio, foreground=[('disabled', ui.muted), ('selected', ui.accent if tag == 'Dialog' else ui.ink)],
                  background=[('selected', ui.selected), ('active', ui.surface)])
    style.configure('Picker.TCheckbutton', font=(ui.family, -ui.px(14)), background=ui.surface,
                    foreground=ui.ink, focuscolor=ui.ring, indicatorbackground=ui.surface,
                    indicatorforeground=ui.ink, indicatorsize=ui.dp(16), padding=ui.dp(3))
    style.map('Picker.TCheckbutton', background=[('active', ui.secondary)],
              indicatorbackground=[('selected', ui.primary)], indicatorforeground=[('selected', ui.on_primary)])
    style.configure('Picker.TEntry', foreground=ui.ink, fieldbackground=ui.surface,
                    bordercolor=ui.input, insertcolor=ui.ink, padding=ui.dp(7))
    style.map('Picker.TEntry', bordercolor=[('focus', ui.ring)])
    style.configure('Compact.Connection.TRadiobutton', wraplength=ui.dp(206))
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
                             ('active', shape(ui, hover, hover)), border=ui.dp(8), sticky='nsew')
        style.layout(name, [(tag, {'sticky': 'nsew', 'children': [
            ('Button.padding', {'sticky': 'nsew', 'children': [('Button.label', {'sticky': 'nsew'})]})]})])
        rail = tag in ('Nav', 'Selected', 'GoodOuter', 'AttentionOuter')
        base = ui.rail if rail else ui.bg if tag.endswith('Outer') else ui.surface
        style.configure(name, background=base,
                        foreground=fg, padding=(ui.dp(8), ui.dp(5)),
                        anchor='w', width=0, font=(ui.family, -ui.px(14), 'normal' if tag == 'Nav' else 'bold'))
        style.map(name, background=[('disabled', base), ('active', base)],
                  foreground=[('disabled', ui.muted), ('active', ui.accent if tag.startswith('Base') else fg)])


def appearance(ui, value):
    if value == ui.appearance:
        return
    if ui.preference:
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
    images = [art.switch(ui, ui.dp(40), ui.dp(24), ui.track if on else ui.input, '#ffffff', on)
              for on in (False, True)]
    button = ttk.Checkbutton(panel, image=(images[0], 'selected', images[1]), variable=ui.flag,
                             style='Switch.TCheckbutton', command=lambda: ui.visit(action))
    button.images = images
    button.flag = ui.flag
    button.pack(side='right', padx=ui.dp(8))
    label = ui.text(panel, title, 12, bold=True, gap=8)
    label.bind('<Button-1>', lambda _: button.invoke())
    return button


def pairing_code(ui, parent, rows):
    """Black on white in both themes, because phone cameras expect that."""
    size = max(3, ui.px(216) // len(rows))
    canvas = tk.Canvas(parent, width=size * len(rows), height=size * len(rows), bg='#ffffff', highlightthickness=0)
    canvas.pack(pady=(ui.dp(14), 0))
    for y, row in enumerate(rows):
        for x, cell in enumerate(row):
            if cell == '1':
                canvas.create_rectangle(x * size, y * size, (x + 1) * size, (y + 1) * size, fill='#000000', width=0)


def selector(ui, title, choices, current, prefix, note=''):
    panel = ui.panel()
    controls = ui.group_right(panel) if not ui.narrow else None
    heading = ui.text(panel, title, 12, bold=True, gap=6)
    if not note and not ui.narrow:
        heading.pack_configure(expand=True)  # Level with its buttons.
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
    box.pack(fill='x', pady=ui.dp(5), padx=ui.dp(14 if ui.narrow else 24))
    inner = tk.Frame(box, bg=ui.surface)
    inner.pack(fill='x', padx=ui.dp(pad), pady=ui.dp(9))
    radius, line = ui.dp(10), ui.dp(1)
    key = radius, ui.surface, ui.border
    if key not in ui.corners:
        ui.corners[key] = art.corners(ui, *key, line)

    def paint(event):
        w, h, r = event.width, event.height, radius
        box.delete('panel')
        for inset, colour in ((0, ui.border), (line, ui.surface)):
            box.create_rectangle(r, inset, w - r, h - inset, fill=colour, width=0, tags='panel')
            box.create_rectangle(inset, r, w - inset, h - r, fill=colour, width=0, tags='panel')
        for image, x, y in zip(ui.corners[key], (0, w - r, 0, w - r), (0, 0, h - r, h - r)):
            box.create_image(x, y, image=image, anchor='nw', tags='panel')
    box.bind('<Configure>', paint)
    return inner


def icon(ui, name, color):
    key = name, color
    if key not in ui.glyphs:
        ui.glyphs[key] = art.glyph(ui, name, color, ui.dp(22))
    return ui.glyphs[key]
