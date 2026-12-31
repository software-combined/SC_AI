"""Pump the application on the controller's main thread, alongside the tray."""
import json
import subprocess

from native_payload import load


def activity(action):
    if action.endswith(('.disconnect', '.connect')):
        return 'Removing connection' if action.endswith('.disconnect') else 'Connecting'
    if action.endswith('.open'):
        return 'Opening…'
    if action.startswith(('codex.', 'claude.')):
        return 'Switching…'
    return {'updates.review': 'Checking for updates…', 'updates.install': 'Updating…',
            'router.start': 'Starting…', 'router.stop': 'Stop requested…',
            'router.restart': 'Restart requested…', 'menu.quit': 'Confirm quit…',
            'worlds.install': 'Installing Worlds…', 'worlds.update': 'Updating Worlds…',
            'worlds.enable': 'Turning on Worlds…', 'worlds.disable': 'Turning off Worlds…',
            'worlds.remove': 'Removing Worlds…', 'setup.key': 'Connecting…'}.get(action, 'Working…')


def closing(answer):
    """The line a finished action leaves on the page."""
    return answer.get('feedback') or {'failed': 'Action could not finish. Check setup in Support.',
                                      'cancelled': 'Cancelled.'}.get(answer.get('outcome'), '')


def notes(action, state):
    """An update takes minutes, so it reports each step to the page."""
    return [lambda text: state.update(feedback=text)] if action == 'updates.install' else []


def expire(request, now):
    """Drop an old request to open the window. A reload names its page, and can start slowly after an update."""
    if now - request.stat().st_mtime > (120 if request.read_text() else 3):
        request.unlink(missing_ok=True)


def follow(command, note):
    """Run a long action and pass on each progress line. The controller limits its own waits."""
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as child:
        doc = None
        while line := child.stdout.readline(65537):
            doc = json.loads(line)
            if not isinstance(doc, dict):
                raise ValueError('Invalid desktop response')
            if 'progress' in doc:
                note(str(doc['progress']))
    if doc is None or 'progress' in doc:
        raise ValueError('No desktop response')
    return doc


def tick(state, request, send):
    try:
        updated = request.read_text() == 'updates'
        request.unlink()
        state['show'] = 'updates' if updated else 'overview'
        if updated:  # The previous version closed its window to start this one.
            state['feedback'] = ('Update finished. You now have version '
                                 + load('service').current_version(request.parent) + '.')
    except FileNotFoundError:
        pass
    if state['show']:
        route, state['show'] = state['show'], None
        try:
            import tkinter as tk
        except ImportError:
            state.update(desktop=False, needs_fallback=True)
            return
        try:
            module = load('desktop_window')
            if not state['window']:
                state['window'] = module.Window(send, preference=request.parent / 'desktop-appearance')
            state['window'].show(module.ROUTES.get(route, 'Harnesses'))
        except (OSError, RuntimeError, tk.TclError):
            state.update(desktop=False, needs_fallback=True)
            return
    if state['window']:
        window = state['window']
        window.pump(state['facts'], state['busy'], state['checked_update'], state.get('feedback', ''))
        if window.refresh_harnesses is True:
            window.refresh_harnesses = False
            # A pending snapshot already checks both apps. Actions refresh on completion.
            if state.get('job') is None:
                state['next_check'] = 0
