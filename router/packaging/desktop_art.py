"""Smooth shapes, icons and artwork for the desktop, drawn at the display's own scale.

Tk draws canvas lines and resized images without smoothing on Windows and Linux.
These small images carry soft edges instead, so corners and icons stay clean.
"""
import base64
from math import hypot
from pathlib import Path
import struct
import tkinter as tk
import zlib

SIGNATURE = b'\x89PNG\r\n\x1a\n'


def _photo(ui, width, height, pixels):
    """A Tk image from RGBA bytes. PNG is the one format that keeps partial transparency."""
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\0' + pixels[y * width * 4:(y + 1) * width * 4] for y in range(height))
    data = (SIGNATURE + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 1)) + chunk(b'IEND', b''))
    return tk.PhotoImage(master=ui.root, data=base64.b64encode(data))


def _rgb(colour):
    return bytes.fromhex(colour[1:])


def _cover(distance):
    """How much of a pixel lies inside an edge that is `distance` pixels away."""
    return min(1, max(0, .5 - distance))


def _mix(under, over, amount):
    return bytes(round(a + (b - a) * amount) for a, b in zip(under, over))


def rounded(ui, width, height, radius, fill, edge, line=1):
    """A filled rounded box with an outline. One corner is measured and mirrored."""
    inside, outline = _rgb(fill), _rgb(edge)
    middle = inside + b'\xff'

    def pixel(x, y):
        dx, dy = radius - x - .5, radius - y - .5
        distance = hypot(dx, dy) - radius if dx > 0 and dy > 0 else -min(x, y) - .5
        return (_mix(inside, outline, _cover(-distance - line)) + bytes([round(255 * _cover(distance))]))

    size = max(radius, line)
    rows = []
    for y in range(height):
        depth = min(y, height - 1 - y)
        if depth < size:
            corner = [pixel(x, depth) for x in range(size)]
            centre = (outline if depth < line else inside) + b'\xff'
        else:
            corner, centre = [(outline if x < line else inside) + b'\xff' for x in range(size)], middle
        rows.append(b''.join(corner) + centre * (width - 2 * size) + b''.join(reversed(corner)))
    return _photo(ui, width, height, b''.join(rows))


def corners(ui, radius, fill, edge, line):
    """The four corners of a card, in the order top left, top right, bottom left, bottom right."""
    whole = rounded(ui, 2 * radius, 2 * radius, radius, fill, edge, line)
    parts = []
    for y in (0, radius):
        for x in (0, radius):
            part = tk.PhotoImage(master=ui.root, width=radius, height=radius)
            part.tk.call(part, 'copy', whole, '-from', x, y, x + radius, y + radius)
            parts.append(part)
    return parts


def dot(ui, radius, fill, edge, line, selected):
    """A radio button."""
    size, pixels = 2 * radius + 1, bytearray()
    for y in range(size):
        for x in range(size):
            distance = hypot(x - radius, y - radius)
            ring = _cover(radius - line - distance)
            colour = _mix(_rgb(fill), _rgb(edge), max(ring, _cover(distance - radius * .45)) if selected else ring)
            pixels += colour + bytes([round(255 * _cover(distance - radius))])
    return _photo(ui, size, size, bytes(pixels))


def switch(ui, width, height, track, knob, on):
    """An on or off switch: a pill with a round knob at one end."""
    pixels, half, gap = bytearray(), height / 2, height / 8
    centre = width - half if on else half
    for y in range(height):
        for x in range(width):
            px, py = x + .5, y + .5
            pill = hypot(px - min(width - half, max(half, px)), py - half) - half
            colour = _mix(_rgb(track), _rgb(knob), _cover(hypot(px - centre, py - half) - half + gap))
            pixels += colour + bytes([round(255 * _cover(pill))])
    return _photo(ui, width, height, bytes(pixels))


# Strokes on a 22 unit square. A circle hides the lines beneath it.
_GLYPHS = {
    'Harnesses': [('box', x, y, x + 6, y + 6) for x in (3.5, 12.5) for y in (3.5, 12.5)],
    'Providers': [('line', 6, 11, 16, 5), ('line', 6, 11, 16, 17),
                  *[('circle', x, y, 2.8) for x, y in ((5, 11), (16.5, 5), (16.5, 17))]],
    'Services': [part for y in (3.5, 12.5) for part in (('box', 3, y, 19, y + 6), ('line', 6.4, y + 3, 7.4, y + 3))],
    'Settings': [part for x, y in ((8, 6.5), (14, 15.5)) for part in (('line', 3, y, 19, y), ('circle', x, y, 2.8))],
    'Support': [('circle', 11, 11, 8.5), ('circle', 11, 11, 3.8),
                *[('line', 11 + 2.7 * x, 11 + 2.7 * y, 11 + 6 * x, 11 + 6 * y) for x in (-1, 1) for y in (-1, 1)]],
    'About': [('circle', 11, 11, 8.5), ('line', 11, 10.4, 11, 15), ('line', 11, 7, 11, 7.1)],
}


def _stroke(kind, shape, x, y):
    """Distance from the centre of one stroke, and whether the point is inside a circle."""
    if kind == 'circle':
        distance = hypot(x - shape[0], y - shape[1]) - shape[2]
        return abs(distance), distance
    left, top, right, bottom = shape
    if kind == 'box':
        dx, dy = abs(x - (left + right) / 2) - (right - left) / 2, abs(y - (top + bottom) / 2) - (bottom - top) / 2
        return abs(hypot(max(dx, 0), max(dy, 0)) + min(0, max(dx, dy))), 1
    width, height = right - left, bottom - top
    along = min(1, max(0, ((x - left) * width + (y - top) * height) / (width * width + height * height)))
    return hypot(x - left - along * width, y - top - along * height), 1


def glyph(ui, name, colour, size):
    """A navigation icon. Its background stays transparent."""
    scale, pixels, ink = size / 22, bytearray(), _rgb(colour)
    for row in range(size):
        for column in range(size):
            x, y, shown = (column + .5) / scale, (row + .5) / scale, 0
            for kind, *shape in _GLYPHS[name]:
                distance, inside = _stroke(kind, shape, x, y)
                shown = max(shown * (1 - _cover(inside * scale)), _cover((distance - .85) * scale))
            pixels += ink + bytes([round(255 * shown)])
    return _photo(ui, size, size, bytes(pixels))


def _decode(path):
    """Width, height and rows of an 8-bit RGBA PNG that is not interlaced, which all bundled artwork is."""
    data, position, packed = Path(path).read_bytes(), len(SIGNATURE), b''
    width, height, depth, kind, _, _, interlaced = struct.unpack('>IIBBBBB', data[16:29])
    if (depth, kind, interlaced) != (8, 6, 0):
        raise ValueError('Unsupported artwork')
    while position < len(data):
        length, name = struct.unpack('>I4s', data[position:position + 8])
        if name == b'IDAT':
            packed += data[position + 8:position + 8 + length]
        position += length + 12
    raw, stride = zlib.decompress(packed), width * 4
    rows, above = [], bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        method, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            left, up, corner = (row[i - 4], above[i], above[i - 4]) if i > 3 else (0, above[i], 0)
            if method == 1:
                row[i] = row[i] + left & 255
            elif method == 2:
                row[i] = row[i] + up & 255
            elif method == 3:
                row[i] = row[i] + (left + up) // 2 & 255
            elif method == 4:
                guess = left + up - corner
                a, b, c = abs(guess - left), abs(guess - up), abs(guess - corner)
                row[i] = row[i] + (left if a <= b and a <= c else up if b <= c else corner) & 255
        rows.append(row)
        above = row
    return width, height, rows


def _weights(source, target):
    """For each target pixel, the source pixels it covers. Enlarging blends the nearest two."""
    step, result = source / target, []
    for index in range(target):
        centre, reach = (index + .5) * step, max(step, 1)
        shares = [(at, reach - abs(at + .5 - centre)) for at in range(
            max(0, int(centre - reach)), min(source, int(centre + reach) + 1))]
        shares = [(at, share) for at, share in shares if share > 0]
        total = sum(share for _, share in shares)
        result.append([(at, share / total) for at, share in shares])
    return result


def artwork(ui, path, size):
    """Bundled square artwork at `size` pixels, smoothed in both directions."""
    width, height, rows = _decode(path)
    # Weight each colour by its opacity, or the edges pick up the hidden background.
    solid = [[(r * a, g * a, b * a, a) for r, g, b, a in zip(*[iter(row)] * 4)] for row in rows]
    across, down = _weights(width, size), _weights(height, size)
    narrow = [[tuple(sum(row[at][n] * share for at, share in shares) for n in range(4)) for shares in across]
              for row in solid]
    pixels = bytearray()
    for shares in down:
        for x in range(size):
            red, green, blue, alpha = (sum(narrow[at][x][n] * share for at, share in shares) for n in range(4))
            pixels += bytes(min(255, round(value / alpha)) if alpha else 0 for value in (red, green, blue))
            pixels.append(min(255, round(alpha)))
    return _photo(ui, size, size, bytes(pixels))
