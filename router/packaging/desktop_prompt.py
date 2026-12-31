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


def show(home, text, labels, *, timeout=300, require_answer=False, **fields):
    """None allows native fallback. Close, timeout or an unknown outcome never retries."""
    try:
        result = subprocess.run(_COMMAND, input=request(home, text, labels, **fields),
                                capture_output=True, text=True, timeout=timeout, creationflags=_FLAGS)
    except subprocess.TimeoutExpired:
        if require_answer:
            raise OSError('Notice timed out') from None
        return False
    except OSError:
        return None
    if result.returncode == _UNAVAILABLE:
        return None
    if require_answer:
        # Durable notices need evidence of a response, including an explicit dismissal.
        if result.returncode == 1 and result.stdout.strip() == 'false':
            return False
        if result.returncode == 0 and result.stdout.strip() == 'true':
            return True
        raise OSError('Notice response was not confirmed')
    if result.returncode:
        return False
    try:
        answer = json.loads(result.stdout)
    except ValueError:
        return False
    if any(fields.get(name) for name in ('key', 'entry', 'folder')) and not fields.get('sample'):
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


def _entry(ui, body, label, sample, value='', masked=True):
    import tkinter as tk
    ui.text(body, label, 10, bold=True, gap=(14, 5))
    box = tk.Frame(body, bg=ui.surface, highlightcolor=ui.ring, highlightbackground=ui.input,
                   highlightthickness=ui.dp(2))
    box.pack(fill='x')
    entry = tk.Entry(box, font=(ui.family, -ui.px(16)), bg=ui.surface, fg=ui.ink, insertbackground=ui.ink,
                     selectbackground=ui.selected, selectforeground=ui.accent, borderwidth=0, highlightthickness=0,
                     exportselection=False, show='•' if masked else '', readonlybackground=ui.surface)
    entry.pack(fill='x', padx=ui.dp(12), pady=ui.dp(10))
    if sample:
        entry.insert(0, value or 'sample-only')
        entry.configure(state='readonly')
    else:
        menu = tk.Menu(entry, tearoff=False, bg=ui.surface, fg=ui.ink,
                       activebackground=ui.selected, activeforeground=ui.accent)
        menu.add_command(label='Paste', command=lambda: entry.event_generate('<<Paste>>'))

        def popup(event):
            entry.focus_set()
            menu.tk_popup(event.x_root, event.y_root)
            return 'break'

        if ui.root.tk.call('tk', 'windowingsystem') == 'aqua':
            entry.bind('<Button-2>', popup)
            entry.bind('<Control-Button-1>', popup)
        else:
            entry.bind('<Button-3>', popup)
        ui.input_value = tk.StringVar(ui.root, value)
        entry.configure(textvariable=ui.input_value)
        ui.input_value.trace_add('write', lambda *_: ui.actions['accept'].state(
            ['!disabled' if ui.input_value.get().strip() else 'disabled']))
    return entry


def _choices(ui, body, options):
    import tkinter as tk
    from tkinter import ttk
    ui.selection = tk.StringVar(ui.root, options[0][0])
    for key, label in options:
        row = ttk.Radiobutton(body, text='   ' + label, value=key, variable=ui.selection,
                              image=(ui.radio[0], 'selected', ui.radio[1]), compound='left',
                              style='Dialog.TRadiobutton')
        row.pack(fill='x', pady=ui.dp(3))


def _switch(ui, body, label):
    import tkinter as tk
    ui.flag = tk.BooleanVar(ui.root, False)
    row = tk.Frame(body, bg=ui.surface)
    row.pack(fill='x', pady=(ui.dp(14), 0))
    ui.switch = load('desktop_theme').toggle(ui, row, label, None)
    ui.switch.configure(command='')


def _folder(title, start):
    from tkinter import filedialog
    root = load('desktop_window').Window(lambda _: None).root
    try:
        return filedialog.askdirectory(parent=root, title=title, initialdir=start, mustexist=True)
    finally:
        root.destroy()


def build(text, labels, preference=None, dark=None, *, options=None, key=None, sample=False, waiting=False,
          entry=None, value='', masked=False, code=None, toggle=None):
    import tkinter as tk
    ui = load('desktop_window').Window(lambda _: None, dark, Path(preference) if preference else None)
    root = ui.root
    root.geometry('')
    root.configure(bg=ui.surface)
    ui.accepted = False
    ui.answer = False
    width = min(ui.px(478), root.winfo_screenwidth() - ui.dp(90))
    heading, sep, detail = text.partition('\n\n')
    if not sep or len(heading) > 70:
        heading, detail = load('client_dialog').TITLE, text
    if options and not sep:
        heading, detail = text, ''
    if key:
        heading, detail = 'Set up ' + key, text
    title = tk.Frame(root, bg=ui.surface)
    title.pack(fill='x', padx=ui.dp(20), pady=ui.dp(16))
    ui.text(title, heading, 14, bold=True, wrap=False).configure(wraplength=width)
    tk.Frame(root, height=ui.dp(1), bg=ui.border, width=width + ui.dp(40)).pack(fill='x')
    body = tk.Frame(root, bg=ui.surface)
    body.pack(fill='x', padx=ui.dp(20), pady=ui.dp(17))
    if detail:
        ui.text(body, detail, muted=True, wrap=False).configure(wraplength=width)
    if options:
        _choices(ui, body, options)
    if code:
        load('desktop_theme').pairing_code(ui, body, code)
    if toggle:
        _switch(ui, body, toggle)
    if key or entry:
        ui.entry = _entry(ui, body, key + ' key' if key else entry, sample, value, bool(key) or masked)
    if waiting:
        bar = tk.Canvas(body, height=ui.dp(5), width=width, highlightthickness=0, bg=ui.secondary)
        bar.pack(fill='x', pady=(ui.dp(15), ui.dp(3)))
        track = bar.create_rectangle(0, 0, 0, ui.dp(5), fill=ui.primary, outline='')

        def pulse(x=0):
            bar.coords(track, x - ui.dp(110), 0, x, ui.dp(5))
            ui.animation = bar.after(25, pulse, (x + ui.dp(8)) % (width + ui.dp(110)))
        pulse(ui.dp(110))
        bar.bind('<Destroy>', lambda _: bar.after_cancel(ui.animation))

    def finish(accepted):
        ui.accepted = accepted and not waiting
        if ui.accepted:
            ui.answer = (True if sample else ui.entry.get().strip() if key or entry else
                         ui.flag.get() if toggle else
                         ui.selection.get() if options else True)
        root.quit()  # The owner destroys the window after reading the result.

    ui.send = lambda action: finish(action == 'accept')
    root.protocol('WM_DELETE_WINDOW', lambda: finish(False))
    root.bind('<Escape>', lambda _: finish(False))
    tk.Frame(root, height=ui.dp(1), bg=ui.border).pack(fill='x')
    buttons = tk.Frame(root, bg=ui.surface)
    buttons.pack(anchor='e', padx=ui.dp(12), pady=ui.dp(12))
    if len(labels) == 2:
        ui.button(buttons, labels[1], 'cancel')
    default = ui.button(buttons, labels[0], 'accept', primary=not waiting)
    if key and not sample or entry and not value:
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
    (ui.entry if (key or entry) and not code else default).focus_force()
    if not root.winfo_viewable():
        root.wait_visibility()
    root.grab_set()
    return ui


def main():
    fields = json.loads(sys.stdin.readline())
    try:
        if fields.get('folder'):
            print(json.dumps(_folder(fields['text'], fields['folder'])))
            return 0
        window = build(**fields)
    except Exception:
        return _UNAVAILABLE
    if fields.get('waiting'):
        print('ready', flush=True)
    window.root.mainloop()
    window.root.destroy()
    if not window.accepted:
        print('false')
        return 1
    print(json.dumps(window.answer))
    return 0


if __name__ == '__main__':
    sys.exit(main())
