"""Shared, moving honeycomb vertices and code highlights behind the desktop cards."""
from math import ceil, cos, hypot, sin, sqrt
import time

from native_payload import load


def toggle(ui):
    try:
        if ui.motion:
            if ui.animate:
                load('atomic_write').replace_text(ui.motion, 'paused\n')
            else:
                ui.motion.unlink(missing_ok=True)
        ui.animate = not ui.animate
    except (ValueError, OSError):
        load('native_dialog').message('Could not save the motion setting. Try again.')
    ui.previous = None


def _smooth(value):
    u = min(1, max(0, value))
    return u * u * (3 - 2 * u)


def _breeze(x, y, t):
    waves = (sin(x * .0042 + t * .21) + sin(y * .0051 - t * .17)
             + sin((x * .7 + y) * .0033 + t * .13) + sin((x - y * .6) * .0061 - t * .09))
    return .1125 * waves + .55 * sin(x * .0042 - t * .9 + 1.3 * sin(y * .0031 + t * .2))


def _warp(x, y, t, amplitude):
    wave = _breeze(x, y, .6 * t)
    return (x + amplitude * sin(y * .0034 + .3 * t + 2.2 * wave),
            y + amplitude * cos(x * .0029 - .26 * t + 1.9 * wave))


def _fold(x, y, t):
    dx = _breeze(x + 28, y, t) - _breeze(x - 28, y, t)
    dy = _breeze(x, y + 28, t) - _breeze(x, y - 28, t)
    light = _smooth((1.25 * (5 * dx + 2.5 * dy) + .6) / 1.5)
    band = min(1, max(0, (_breeze(x, y, t) + .57) / .72))
    return light, band * sqrt(band)


def _noise(n):
    return sin(n * 127.1) * 43758.5453 % 1


def _grid(width, height, radius):
    # Integer half-cell coordinates give neighbouring cells one shared vertex.
    vertices, edges = {}, []
    half = sqrt(3) * radius / 2
    for row in range(-1, ceil(height / (1.5 * radius)) + 3):
        for col in range(-2 + row % 2, ceil(width / half) + 3, 2):
            top = (col, 3 * row - 2)
            right = (col + 1, 3 * row - 1)
            for start, end in (((col - 1, 3 * row - 1), top), (top, right), (right, (col + 1, 3 * row + 1))):
                x, y = start[0] * half, start[1] * radius / 2
                u, v = end[0] * half, end[1] * radius / 2
                i = vertices.setdefault((x, y), len(vertices))
                j = vertices.setdefault((u, v), len(vertices))
                edges.append((i, j, (x + u) / 2, (y + v) / 2))
    return vertices, edges


def _shades(ui):
    bg, ink = bytes.fromhex(ui.bg[1:]), bytes.fromhex(ui.ink[1:])
    return ['#%02x%02x%02x' % tuple(round(a + (b - a) * n / 64) for a, b in zip(bg, ink))
            for n in range(65)]


def paint(ui, canvas, body):
    shades = _shades(ui)
    glyphs = {}
    spare = []
    letters = '01/\\#>:+=*<-'
    lines = {}
    spare_lines = []
    size, unit = None, ui.density  # Shapes and speed are worked out in layout pixels, then drawn in real ones.
    deadline = time.monotonic()

    def frame():
        nonlocal size, vertices, edges, deadline
        now = time.monotonic()
        if now < deadline or canvas != ui.canvas or not canvas.winfo_viewable():
            return
        # Draw at most once per controller tick. A Tk timer can repeatedly fire
        # inside a single update() when repainting takes longer than the delay.
        deadline = max(deadline + 1 / 30, now + .016) if ui.animate else float('inf')
        width, height = body.winfo_width() / unit, body.winfo_height() / unit
        window = ui.root.winfo_width() / unit
        narrow = window < 700
        radius = 26 if narrow else max(34, min(50, window / 32))
        if size != (width, height, radius):
            size = width, height, radius
            body.delete('mesh')
            glyphs.clear()
            spare.clear()
            vertices, edges = _grid(*size)
            lines.clear()
            spare_lines.clear()
        cards = [(c.winfo_x() / unit, c.winfo_y() / unit, (c.winfo_x() + c.winfo_width()) / unit,
                  (c.winfo_y() + c.winfo_height()) / unit) for c in body.winfo_children()]
        t = now if ui.animate else 40
        px, py = body.winfo_pointerxy()
        px, py = (px - body.winfo_rootx()) / unit, (py - body.winfo_rooty()) / unit
        if not ui.animate or not (0 <= px < width and 0 <= py < height):
            px = py = -10000
        points = [_warp(x, y, t, .8 * radius) for x, y in vertices]
        visible = {}
        active = set()
        endpoints = set()
        for index, (i, j, x, y) in enumerate(edges):
            a, b = points[i]
            c, d = points[j]
            left, right = min(a, c) - 7, max(a, c) + 7
            top, bottom = min(b, d) - 7, max(b, d) + 7
            if (right < 0 or bottom < 0 or left > width or top > height or
                    any(l < left and right < r and u < top and bottom < v for l, u, r, v in cards)):
                continue
            mx, my = (a + c) / 2, (b + d) / 2
            light, band = _fold(x, y, t)
            distance = hypot((mx / width - .34) / .46, (my / height - .47) / .42)
            mask = (.16 + .84 * _smooth((distance - .45) / .7)) * _smooth(my / 70)
            alpha = (.02 + .3 * light * (.35 + .65 * band)) * mask
            shade = round(alpha * 64)
            if shade:
                visible[index] = a, b, c, d, shade
            code = _smooth((light - .62) / .33) * band * mask * (.5 if narrow else .8)
            code += .15 * max(0, 1 - hypot(mx - px, my - py) / 190)
            if code < .03:
                continue
            count = max(2, round(hypot(c - a, d - b) / (7.7 if narrow else 8.8)))
            # Three edges share each vertex. Only draw its symbol once.
            for k in range(count + 1):
                if k in (0, count):
                    vertex = i if k == 0 else j
                    if vertex in endpoints:
                        continue
                    endpoints.add(vertex)
                gx, gy = a + (c - a) * k / count, b + (d - b) * k / count
                if any(l+5 < gx < r-5 and u+7 < gy < v-7 for l, u, r, v in cards):
                    continue
                seed = _noise(index * 13.1 + k)
                phase = int(int(t * 2.2) * (.3 + seed))
                char = letters[int(_noise(index * 7.3 + k * 3.1 + phase) * len(letters))]
                key = index, k
                active.add(key)
                shade = round(64 * code * (.42 + .58 * seed))
                if key not in glyphs:
                    font = ('Courier', -ui.dp(9 if narrow else 11))
                    glyph = spare.pop() if spare else body.create_text(0, 0, tags='mesh', font=font)
                    glyphs[key] = glyph, None, None
                glyph, old_shade, old_char = glyphs[key]
                body.coords(glyph, gx * unit, gy * unit)
                if shade != old_shade or char != old_char:
                    body.itemconfigure(glyph, fill=shades[shade], text=char)
                    glyphs[key] = glyph, shade, char
        for key in glyphs.keys() - active:
            glyph, _, _ = glyphs.pop(key)
            body.coords(glyph, -50, -50)
            spare.append(glyph)
        for index in lines.keys() - visible.keys():
            line, _ = lines.pop(index)
            body.coords(line, -10, -10, -10, -10)
            spare_lines.append(line)
        for index, (a, b, c, d, shade) in visible.items():
            if index not in lines:
                line = spare_lines.pop() if spare_lines else body.create_line(0, 0, 0, 0, width=.8 * unit, tags='mesh')
                lines[index] = line, None
            line, previous = lines[index]
            body.coords(line, a * unit, b * unit, c * unit, d * unit)
            if previous != shade:
                body.itemconfigure(line, fill=shades[shade])
                lines[index] = line, shade

    vertices, edges = (), ()
    return frame
