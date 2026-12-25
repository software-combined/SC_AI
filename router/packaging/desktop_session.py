"""Pump the application on the controller's main thread, alongside the tray."""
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


def tick(state, request, send):
    try:
        request.unlink()
        state['show'] = 'overview'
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
