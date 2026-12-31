"""Checks for a larger display scale, and for the steps of an update."""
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
