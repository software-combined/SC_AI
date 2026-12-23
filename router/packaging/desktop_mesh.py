"""Low-contrast honeycomb on the two exposed parts of the scrolling canvas."""
import math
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


def paint(ui, canvas, body):
    # Split each cell into three unique edges. Skip the area hidden by the cards.
    def frame():
        if canvas != ui.canvas:
            return
        if not canvas.winfo_viewable():
            canvas.after(150, frame)
            return
        width, height = canvas.winfo_width(), canvas.winfo_height()
        boundary = body.winfo_height()
        t = time.monotonic() if ui.animate else 0
        for layer in (body, canvas):
            layer.delete('mesh')
        for y in range(-48, max(height, boundary) + 49, 48):
            for x in range(-56 + (y // 48 % 2) * 28, width + 57, 56):
                if y < boundary - 55 and 68 < x < width - 68:
                    continue
                points = []
                for a, b in ((x - 28, y - 16), (x, y - 32), (x + 28, y - 16), (x + 28, y + 16)):
                    points.extend((a + 12 * math.sin(b / 109 + t * .45 + a / 185),
                                   b + 14 * math.cos(a / 136 - t * .38 + b / 160)))
                if y < boundary + 55:
                    body.create_line(*points, fill=ui.mesh, tags='mesh')
                if y >= boundary - 55:
                    canvas.create_line(*points, fill=ui.mesh, tags='mesh')
        if ui.animate:
            canvas.after(100, frame)
    canvas.after(35, frame)
