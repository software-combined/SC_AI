"""Edit one app's external model picker without switching its connection."""
import queue
import threading

from native_payload import load

PAGE_SIZE = 4


class Draft:
    """Keep search and page state separate from the complete set of ticks."""

    def __init__(self, doc):
        if type(doc['custom']) is not bool or type(doc['unavailable']) is not int:
            raise ValueError('Invalid list')
        self.custom = doc['custom']
        self.rows = doc['models']
        self.revision = doc['revision']
        self.unavailable = doc['unavailable']
        self.selected = {row['id'] for row in self.rows if row['checked']}
        self.damaged = doc.get('damaged', False)
        for row in self.rows:
            if not all(isinstance(row[key], str) for key in ('id', 'name', 'upstream')):
                raise ValueError('Invalid model')
            if not all(type(row[key]) is bool for key in ('checked', 'preview')):
                raise ValueError('Invalid flag')
        self.query, self.start = '', 0

    def matches(self):
        words = self.query.casefold().split()
        return [row for row in self.rows
                if all(word in (row['name'] + ' ' + row['upstream']).casefold() for word in words)]

    def change(self):
        return dict(custom=self.custom, selected=sorted(self.selected), revision=self.revision)


class Editor:
    """Send local requests off the Tk thread. Closing a page drops its pending reply."""

    def __init__(self, home, client, sample=None):
        self.home, self.client, self.sample = home, client, sample
        self.draft = self.pending = None
        self.message = ''
        self.fetch()

    def fetch(self, change=None):
        if self.pending is not None:
            return
        self.pending = pending = queue.SimpleQueue()
        self.message = ''

        def call():
            try:
                owner = load('desktop_control')
                try:
                    result = owner.picker(self.home, self.client, change)
                except owner.Notice as exc:
                    result = str(exc)
            except Exception:
                result = ('Couldn’t confirm the save. Reload to check your choices.' if change else
                          'Couldn’t load the list. Check that Router is running.')
            pending.put(result)

        if self.sample is not None:
            self.pending.put(self.sample if change is None else {'saved': True, 'applied': True})
            self.finish()
        else:
            threading.Thread(target=call, daemon=True, name='picker').start()

    def finish(self):
        if self.pending is None or self.pending.empty():
            return False
        result, self.pending = self.pending.get(), None
        label = 'Codex' if self.client == 'codex' else 'Claude'
        try:
            if isinstance(result, str):
                self.message = result
                self.draft = None
            elif result.get('saved'):
                self.message = ('Saved. Reopen ' + label + ' when you’re ready to refresh its menu.'
                                if result['applied'] else 'Saved. Router will update the list on its next check.')
            else:
                self.draft = Draft(result)
        except (KeyError, TypeError, AttributeError, ValueError):
            self.message = 'Couldn’t read this list. Check setup in Support.'
            self.draft = None
        return True


def render(ui, facts, client):
    import tkinter as tk
    from tkinter import ttk
    if not ui.picker:
        home = ui.preference.parent if ui.preference else None
        ui.picker = Editor(home, client, facts.get('picker_sample'))
    editor = ui.picker
    draft = editor.draft

    def request(change=None):
        editor.fetch(change)
        ui.previous = None

    if editor.pending is not None:
        ui.text(ui.body, 'Saving choices…' if draft else 'Loading models…')
        if not draft:
            ui.button(ui.group(ui.body), 'Cancel', 'app.overview')
        return
    if editor.message:
        ui.text(ui.body, editor.message, color=ui.good if draft else ui.accent)
        actions = ui.group(ui.body)
        if not draft:
            ui.button(actions, 'Reload', 'picker.reload', True).configure(command=request)
        ui.button(actions, 'Done' if draft else 'Cancel', 'app.overview', bool(draft))
        return

    panel = ui.panel()
    modes = ui.group(panel, gap=2)
    mode = tk.BooleanVar(ui.root, draft.custom)

    def switch():
        draft.custom = mode.get()
        ui.previous = None

    for key, label in ((False, 'Crafted'), (True, 'Custom')):
        radio = ttk.Radiobutton(modes, text='  ' + label, variable=mode, value=key, command=switch,
                                image=(ui.radio[0], 'selected', ui.radio[1]), compound='left',
                                style='Connection.TRadiobutton')
        radio.choice = mode
        radio.pack(side='left', padx=(0, ui.dp(16)))
        ui.actions['picker.' + label.lower()] = radio
    if draft.damaged:
        ui.text(panel, 'Router couldn’t read your saved choices. Save a new list to replace them.', 10)
    if draft.custom:
        show_choices(ui, panel, draft)
    else:
        ui.text(panel, 'Use the models Softcom AI recommends for your keys.', gap=(8, 4))
        ui.text(panel, 'Choose Custom to search the models your providers offer. '
                'You can return to Crafted without losing your ticks.', 10, muted=True)
    ui.text(ui.body, 'Your connection and subscription stay the same.', 10, muted=True)
    actions = ui.group(ui.body)
    ui.button(actions, 'Save', 'picker.save', True).configure(command=lambda: request(draft.change()))
    ui.button(actions, 'Cancel', 'app.overview')


def show_choices(ui, panel, draft):
    import tkinter as tk
    from tkinter import ttk
    if draft.unavailable:
        count = draft.unavailable
        subject = '1 saved model is' if count == 1 else f'{count} saved models are'
        ui.text(panel, subject + ' unavailable. Router keeps your ticks until access returns.', 10, muted=True)
    if not draft.rows:
        ui.text(panel, 'No models available. Check your keys in Providers. Router checks again every five minutes.')
        return
    header = ui.group(panel, gap=0)
    clear = ui.button(ui.group_right(header), 'Untick available' if draft.unavailable else 'Untick all', 'picker.clear')
    ui.text(header, 'Search by model, ID or provider', 10, bold=True, gap=8)
    query = tk.StringVar(ui.root, draft.query)
    entry = ttk.Entry(panel, textvariable=query, style='Picker.TEntry', font=(ui.family, -ui.px(15)))
    entry.query = query
    entry.pack(fill='x')
    ui.actions['picker.search'] = entry
    counter = ui.group(panel, gap=0)
    pages = ui.group_right(counter)
    placement = pages.pack_info()
    back = ui.button(pages, 'Previous', 'picker.back')
    more = ui.button(pages, 'Next', 'picker.next')
    status = ui.text(counter, '', 10, muted=True, gap=8)
    choices = ui.group(panel, gap=0)
    style = ttk.Style(ui.root)
    choices.bind('<Configure>', lambda event: style.configure(
        'Picker.TCheckbutton', wraplength=max(ui.dp(80), event.width - ui.dp(36))))

    def reset_search():
        query.set('')
        entry.focus_set()

    def paint(start=0):
        ui.actions.pop('picker.reset', None)
        for index, button in enumerate(choices.winfo_children()):
            ui.actions.pop('picker.row.' + str(index), None)
            button.destroy()
        draft.query, draft.start = query.get(), start
        matches = draft.matches()
        end = min(len(matches), start + PAGE_SIZE)
        if len(matches) > PAGE_SIZE:
            if not pages.winfo_manager():
                pages.pack(before=status, **placement)
                ui.actions.update({'picker.back': back, 'picker.next': more})
        else:
            pages.pack_forget()
            ui.actions.pop('picker.back', None)
            ui.actions.pop('picker.next', None)
        back.state(['disabled' if not start else '!disabled'])
        more.state(['disabled' if end == len(matches) else '!disabled'])
        progress = f'{start + 1}–{end} of {len(matches)}' if matches else 'No matches'

        def count():
            count_text = f'{len(draft.selected)} selected' if draft.selected else 'No external models selected'
            status.configure(text=progress + '  ·  ' + count_text)
            clear.state(['!disabled' if draft.selected else 'disabled'])

        def toggle(key):
            draft.selected.symmetric_difference_update({key})
            count()

        count()
        if not matches:
            ui.button(choices, 'Clear search', 'picker.reset').configure(command=reset_search)
        for number, row in enumerate(matches[start:end]):
            key = row['id']
            tick = tk.BooleanVar(ui.root, key in draft.selected)
            name = row['name']
            if row['preview']:
                name += '  ·  Preview'
            button = ttk.Checkbutton(choices, text=name, style='Picker.TCheckbutton',
                                     variable=tick, command=lambda k=key: toggle(k))
            button.tick = tick
            button.pack(fill='x')
            ui.actions['picker.row.' + str(number)] = button

    def clear_all():
        draft.selected.clear()
        paint(draft.start)

    watcher = query.trace_add('write', lambda *_: paint())
    entry.bind('<Destroy>', lambda _: query.trace_remove('write', watcher))
    clear.configure(command=clear_all)
    back.configure(command=lambda: paint(draft.start - PAGE_SIZE))
    more.configure(command=lambda: paint(draft.start + PAGE_SIZE))
    paint(draft.start)
    ui.text(panel, 'Custom keeps the versions you tick. Preview models may lack support for tools.',
            10, muted=True, gap=(6, 2))
