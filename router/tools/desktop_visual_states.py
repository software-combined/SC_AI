"""Checks for a larger display scale, and for the steps of an update."""
from contextlib import ExitStack

from desktop_preview import client, load, sample


def scaled(out, dark, density, capture, facts):
    """The Windows layout at a larger display scale, on whatever size of screen this runner has."""
    theme = load('desktop_theme')
    metrics = theme.window_metrics
    with ExitStack() as stack:
        stack.callback(setattr, theme, 'window_metrics', metrics)
        theme.window_metrics = lambda *_: (round(860 * density), round(540 * density), density, density)
        ui = load('desktop_window').Window(lambda _: None, dark)
        stack.callback(ui.root.destroy)
        ui.root.geometry('+0+0')
        if ui.root.winfo_screenwidth() < 860 * density or ui.root.winfo_screenheight() < 600 * density:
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
