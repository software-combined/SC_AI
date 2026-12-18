"""Hub-style desktop questions, setup, progress and masked key entry."""
import json
from pathlib import Path
import subprocess
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_payload import load

_COMMAND = [sys.executable, '-B', '-I', str(Path(__file__).resolve())]
_FLAGS = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_UNAVAILABLE = 72


def request(home, text, labels, **fields):
    return json.dumps(dict(preference=str(Path(home) / 'desktop-appearance'),
                           text=text, labels=labels, **fields)) + '\n'


def show(home, text, labels, *, timeout=300, **fields):
    """None allows native fallback. Close, timeout or an unknown outcome never retries."""
    try:
        result = subprocess.run(_COMMAND, input=request(home, text, labels, **fields),
                                capture_output=True, text=True, timeout=timeout, creationflags=_FLAGS)
    except subprocess.TimeoutExpired:
        return False
    except OSError:
        return None
    if result.returncode == _UNAVAILABLE:
        return None
    if result.returncode:
        return False
    try:
        answer = json.loads(result.stdout)
    except ValueError:
        return False
    if fields.get('key') and not fields.get('sample'):
        return answer if isinstance(answer, str) else False
    if fields.get('options'):
        return answer if any(answer == k for k, _ in fields['options']) else False
    return answer is True


def progress(home, text, button):
    """Return a cancellable child only once its window is ready."""
    try:
        child = subprocess.Popen(_COMMAND, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, creationflags=_FLAGS)
    except OSError:
        return None
    ready = threading.Event()
    reply = []

    def handshake():
        try:
            child.stdin.write(request(home, text, (button,), waiting=True))
            child.stdin.flush()
            reply.append(child.stdout.readline(16))
        except OSError:
            pass
        finally:
            ready.set()

    reader = threading.Thread(target=handshake, daemon=True)
    reader.start()
    if ready.wait(8) and reply == ['ready\n']:
        return child
    child.kill()
    reader.join()
    child.communicate()
    if child.returncode == _UNAVAILABLE:
        return None
    raise OSError('Could not open the setup window.')


def _entry(ui, body, name, sample):
    import tkinter as tk
    ui.text(body, name + ' key', 10, bold=True, gap=(14, 5))
    box = tk.Frame(body, bg=ui.surface, highlightcolor=ui.ring, highlightbackground=ui.input, highlightthickness=2)
    box.pack(fill='x')
    entry = tk.Entry(box, font=(ui.family, -16), bg=ui.surface, fg=ui.ink, insertbackground=ui.ink,
                     selectbackground=ui.selected, selectforeground=ui.accent, borderwidth=0, highlightthickness=0,
                     exportselection=False, show='•', readonlybackground=ui.surface)
    entry.pack(fill='x', padx=12, pady=10)
    if sample:
        entry.insert(0, 'sample-only')
        entry.configure(state='readonly')
    else:
        ui.input_value = tk.StringVar(ui.root)
        entry.configure(textvariable=ui.input_value)
        ui.input_value.trace_add('write', lambda *_: ui.actions['accept'].state(
            ['!disabled' if ui.input_value.get().strip() else 'disabled']))
    return entry


def _choices(ui, body, options):
    import tkinter as tk
    ui.selection = tk.StringVar(ui.root, options[0][0])
    choices = []

    def select():
        for row in choices:
            active = row['value'] == ui.selection.get()
            row.configure(bg=ui.selected if active else ui.surface, fg=ui.accent if active else ui.ink,
                          highlightbackground=ui.tint if active else ui.border)

    for key, label in options:
        row = tk.Radiobutton(body, text='   ' + label, value=key, variable=ui.selection, command=select,
                             image=ui.radio[0], selectimage=ui.radio[1], indicatoron=False, compound='left',
                             font=(ui.family, -14), anchor='w', cursor='hand2', bd=0, relief='flat',
                             offrelief='flat', padx=12, pady=12, selectcolor=ui.selected, activebackground=ui.secondary,
                             activeforeground=ui.ink, highlightthickness=1, highlightcolor=ui.ring)
        row.pack(fill='x', pady=3)
        choices.append(row)
    select()


def build(text, labels, preference=None, dark=None, *, options=None, key=None, sample=False, waiting=False):
    import tkinter as tk
    ui = load('desktop_window').Window(lambda _: None, dark, Path(preference) if preference else None)
    root = ui.root
    root.geometry('')
    root.configure(bg=ui.surface)
    ui.accepted = False
    ui.answer = False
    width = min(478, root.winfo_screenwidth() - 90)
    heading, sep, detail = text.partition('\n\n')
    if not sep or len(heading) > 70:
        heading, detail = load('client_dialog').TITLE, text
    if options:
        heading, detail = text, ''
    if key:
        heading, detail = 'Set up ' + key, text
    title = tk.Frame(root, bg=ui.surface)
    title.pack(fill='x', padx=20, pady=16)
    ui.text(title, heading, 14, bold=True, wrap=False).configure(wraplength=width)
    tk.Frame(root, height=1, bg=ui.border, width=width+40).pack(fill='x')
    body = tk.Frame(root, bg=ui.surface)
    body.pack(fill='x', padx=20, pady=17)
    if detail:
        ui.text(body, detail, muted=True, wrap=False).configure(wraplength=width)
    if options:
        _choices(ui, body, options)
    if key:
        ui.entry = _entry(ui, body, key, sample)
    if waiting:
        bar = tk.Canvas(body, height=5, width=width, highlightthickness=0, bg=ui.secondary)
        bar.pack(fill='x', pady=(15, 3))
        track = bar.create_rectangle(0, 0, 0, 5, fill=ui.primary, outline='')

        def pulse(x=0):
            bar.coords(track, x-110, 0, x, 5)
            ui.animation = bar.after(25, pulse, (x+8) % (width+110))
        pulse(110)
        bar.bind('<Destroy>', lambda _: bar.after_cancel(ui.animation))

    def finish(accepted):
        ui.accepted = accepted and not waiting
        if ui.accepted:
            ui.answer = (True if sample else ui.entry.get().strip() if key else
                         ui.selection.get() if options else True)
        root.quit()  # The owner destroys the window after reading the result.

    ui.send = lambda action: finish(action == 'accept')
    root.protocol('WM_DELETE_WINDOW', lambda: finish(False))
    root.bind('<Escape>', lambda _: finish(False))
    tk.Frame(root, height=1, bg=ui.border).pack(fill='x')
    buttons = tk.Frame(root, bg=ui.surface)
    buttons.pack(anchor='e', padx=12, pady=12)
    if len(labels) == 2:
        ui.button(buttons, labels[1], 'cancel')
    default = ui.button(buttons, labels[0], 'accept', primary=not waiting)
    if key and not sample:
        default.state(['disabled'])
    def invoke(_):
        button = ui.actions.get('cancel')
        if button is not None and root.focus_get() is button:
            button.invoke()
        else:
            default.invoke()
        return 'break'

    root.bind('<Return>', invoke)
    root.update_idletasks()
    x = max(0, (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2)
    y = max(0, (root.winfo_screenheight() - root.winfo_reqheight()) // 2)
    root.geometry(f'+{x}+{y}')
    root.deiconify()
    root.lift()
    (ui.entry if key else default).focus_force()
    if not root.winfo_viewable():
        root.wait_visibility()
    root.grab_set()
    return ui


def main():
    fields = json.loads(sys.stdin.readline())
    try:
        window = build(**fields)
    except Exception:
        return _UNAVAILABLE
    if fields.get('waiting'):
        print('ready', flush=True)
    window.root.mainloop()
    window.root.destroy()
    if not window.accepted:
        return 1
    print(json.dumps(window.answer))
    return 0


if __name__ == '__main__':
    sys.exit(main())
