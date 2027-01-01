"""Exercise model choices, larger displays and update progress with preview data."""
from contextlib import ExitStack

from desktop_preview import client, load, sample


def scaled(out, dark, density, capture, facts):
    """This system's own window as it looks at a larger display scale."""
    theme = load('desktop_theme')
    metrics = theme.window_metrics
    with ExitStack() as stack:
        stack.callback(setattr, theme, 'window_metrics', metrics)
        def larger(system, *_):
            width, height, text, layout = metrics(system, 1920, 1080)
            return round(width * density), round(height * density), text * density, layout * density
        theme.window_metrics = larger
        ui = load('desktop_window').Window(lambda _: None, dark)
        stack.callback(ui.root.destroy)
        ui.root.geometry('+0+0')
        windowing = ui.root.tk.call('tk', 'windowingsystem')
        width, height, *_ = larger(windowing)
        if ui.root.winfo_screenwidth() < width or ui.root.winfo_screenheight() < height + 60 * density:
            if windowing == 'win32':
                raise ValueError('This display is too small to check the scale that Windows people use')
            return  # The picture would be cut off. Another runner covers this scale.
        for page in ('Harnesses', 'Services', 'Settings', 'About'):
            ui.show(page)
            capture(ui, facts, out / ('%s-scale-%d-%s.png' % (
                'dark' if dark else 'light', density * 100, page.lower())))


def scales(out, dark, capture):
    facts = sample()
    facts['clients'].append(client('claude'))
    facts['detected']['claude'] = True
    for density in (1.25, 1.5):
        scaled(out, dark, density, capture, facts)


def picker(ui, facts, shot):
    """Exercise the real controls without writing preferences or changing the connection."""
    from queue import SimpleQueue

    ui.actions['app.models_codex'].invoke()
    shot('models-crafted')
    ui.actions['picker.custom'].invoke()
    shot('models-custom')
    ui.actions['picker.next'].invoke()
    ui.actions['picker.row.0'].invoke()
    ui.actions['picker.search'].insert(0, 'river')
    if 'picker.next' in ui.actions or 'picker.back' in ui.actions:
        raise ValueError('Single page still shows page controls')
    ui.actions['picker.row.0'].invoke()
    ui.actions['picker.row.1'].invoke()
    shot('models-filtered')
    if ui.picker.draft.selected != {'1', '2', '4'} or 'picker.row.2' in ui.actions:
        raise ValueError('Search or paging lost a model choice')
    ui.actions['picker.search'].insert('end', ' missing')
    shot('models-no-matches')
    ui.actions['picker.reset'].invoke()
    ui.pump(facts)
    if ui.picker.draft.selected != {'1', '2', '4'} or 'picker.reset' in ui.actions:
        raise ValueError('Clearing the search changed a model choice')
    if 'picker.next' not in ui.actions:
        raise ValueError('Clearing search did not restore page controls')
    ui.actions['app.overview'].invoke()
    ui.pump(facts)
    if ui.picker is not None:
        raise ValueError('Cancelling kept the old model choices')

    ui.actions['app.models_claude'].invoke()
    ui.pump(facts)
    ui.picker.pending = SimpleQueue()
    ui.previous = None
    shot('models-saving')
    ui.picker.pending.put('The list changed. Reload it and check your choices.')
    shot('models-reload')
    ui.picker.sample = dict(facts['picker_sample'], custom=True, models=[], unavailable=2)
    ui.actions['picker.reload'].invoke()
    shot('models-empty')
    ui.actions['picker.save'].invoke()
    shot('models-saved')
    ui.actions['app.overview'].invoke()
    ui.pump(facts)


def narrow_picker(ui, facts, shot):
    """The results can grow and shrink without resizing the window."""
    ui.actions['app.models_codex'].invoke()
    ui.pump(facts)
    ui.actions['picker.custom'].invoke()
    shot('narrow-models')
    entry = ui.actions['picker.search']
    for query in ('missing', '', 'fern', ''):
        entry.delete(0, 'end')
        entry.insert(0, query)
        for _ in range(3):
            ui.pump(facts)
        bounds = ui.root.tk.splitlist(ui.canvas.cget('scrollregion'))
        if int(bounds[3]) != max(ui.canvas.winfo_height(), ui.body.winfo_reqheight()):
            raise ValueError('Model search left the wrong scroll bounds')
    ui.canvas.yview_moveto(1)
    shot('narrow-models-end')
    top = ui.canvas.winfo_rooty()
    bottom = top + ui.canvas.winfo_height()
    for action in ('picker.save', 'app.overview'):
        button = ui.actions[action]
        y = button.winfo_rooty()
        if not button.winfo_ismapped() or y < top or y + button.winfo_reqheight() > bottom:
            raise ValueError('Cannot reach ' + action + ' after clearing model search')


def updates(ui, facts, shot):
    """A delayed update and a running one fit the About page and offer only what works."""
    facts['update'].update(retry_pending=True, problem='Softcom AI could not reach the update service. '
                           'Check your internet connection.')
    ui.pump(facts, feedback='Could not check for updates. Try again later.')
    if ui.bar.winfo_ismapped() and ui.root.winfo_height() >= 540 * ui.density:
        raise ValueError('Update retry causes the About page to scroll')
    shot('update-retry')
    for name, note in (('starting', ''), ('waiting', load('desktop_update').LOCKS[0][2])):
        ui.pump(facts, 'Updating…', feedback=note)
        if 'updates.install' in ui.actions:
            raise ValueError('Offered an update during an update')
        shot('update-' + name, 'Updating…', note)
    ui.pump(facts)
