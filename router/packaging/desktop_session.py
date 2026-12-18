"""Pump the application on the controller's main thread, alongside the tray."""
from native_payload import load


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
        state['window'].pump(state['facts'], state['busy'], state['checked_update'], state.get('feedback', ''))
