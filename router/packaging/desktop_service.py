"""Desktop service controls. Pause and resume only the installed router job."""
import json
import os
import subprocess
import sys
from pathlib import Path


def question(action, clients, paused=False):
    """Use only known app names, even when the receipt includes extra data."""
    names = [label for key, label in (('codex', 'Codex'), ('claude-desktop', 'Claude'), ('claude', 'Claude Code'))
             if key in clients]
    apps = ' and '.join(names) if len(names) < 3 else ', '.join(names[:-1]) + ' and ' + names[-1]
    apps = apps or 'Your apps'
    if action == 'router.stop':
        return ('Stop the background service?\n\n' + apps + ' will stay open. '
                'Active tasks may fail. Requests through Softcom Router will fail until you choose Start in Settings. '
                'Direct connections are unaffected.\n\n'
                'Automatic updates will pause too. Wait for active tasks to finish before stopping.',
                ('Stop service', 'Cancel'))
    if action == 'menu.quit' and paused:
        return ('Quit the desktop app?\n\nThe window and menu icon will close. '
                'This won’t start the background service.', ('Quit app', 'Cancel'))
    if action == 'menu.quit':
        return ('Quit the desktop app?\n\nThe window and menu icon will close. '
                'The background service will keep running for ' + (apps if names else 'your apps') + '.',
                ('Quit app', 'Cancel'))
    if action == 'router.restart':
        if not names:
            return ('Restart Softcom Router?\n\nA request is in progress. Restarting now may interrupt it. '
                    'Wait for it to finish before restarting.', ('Restart', 'Cancel'))
        return ('Restart Softcom Router?\n\n' + apps + ' will stay open. '
                'A reply or the next step of a task may fail during restart.\n\n'
                'Wait for active tasks to finish before restarting.', ('Restart', 'Cancel'))
    raise ValueError('Unknown desktop action')


def open_clients(clients):
    from native_payload import load
    opened = []
    if 'codex' in clients and load('setup_completion').codex_open(sys.platform):
        opened.append('codex')
    if 'claude-desktop' in clients:
        try:
            if load('claude_desktop_platform').is_running(sys.platform):
                opened.append('claude-desktop')
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            pass
    return opened


def active_request(home):
    from native_payload import load
    service = load('service')
    state = service._state.read(service._state.path(home))
    if not state or not state.get('port') or not state.get('token'):
        return None
    health = service.health(state, timeout=1) or {}
    count = health.get('inflight')
    return count > 0 if type(count) is int and count >= 0 else None


def confirm(action, home, dialog):
    from native_payload import load
    try:
        clients = load('codex_config').read_receipt(home).get('clients', {})
    except (OSError, ValueError):
        clients = {}
    if action == 'router.restart':
        clients = open_clients(clients)
        if not clients:
            active = active_request(home)
            if active is False:
                return True
            if active is None:
                return dialog.confirm_result(
                    'Restart Softcom Router?\n\nRouter couldn’t check for active requests. '
                    'Restarting may interrupt work in progress.', home, labels=('Restart', 'Cancel')) is True
    text, labels = question(action, clients, os.path.lexists(home / 'service-paused'))
    return dialog.confirm_result(text, home, labels=labels) is True


def status(home, raw):
    marker = home / 'service-paused'
    healthy = raw.get('routing_healthy')
    if os.path.lexists(marker):
        try:
            if healthy is False and marker.read_text() == 'stopped':
                return 'stopped'
        except (OSError, UnicodeError):
            pass
        return 'interrupted'
    if healthy is True:
        return 'running'
    return 'offline' if raw.get('installed') and healthy is False else 'unknown'


def change(home, action, service, backend):
    service.require_live_home(home, action)
    backend.check(home)
    with service.install_lock(home, 'update.lock') as updating:
        if not updating:
            return 'busy'
        with service.install_lock(home) as installing:
            if not installing:
                return 'busy'
            if not service.current_release_dir(home) or not backend.installation_ready(home):
                raise RuntimeError('Incomplete installation')
            state = service._state.read_strict(service._state.path(home))
            marker = home / 'service-paused'
            if action == 'router.stop':
                health = service.health(state, timeout=1)
                if os.path.lexists(marker) or not health or health.get('draining'):
                    raise RuntimeError('Service state changed')
                service._atomic_write.replace_text(marker, 'pending')
                backend.pause(home)
                if service.health(state, timeout=1):
                    raise RuntimeError('Service is still running')
                service._atomic_write.replace_text(marker, 'stopped')
            elif action == 'router.start':
                service._atomic_write.replace_text(marker, 'pending')
                backend.resume(home)
                health = service.wait_version(state, service.current_version(home))
                if not health or health.get('draining'):
                    raise RuntimeError('Service did not start')
                marker.unlink()
            else:
                raise ValueError('Unknown service action')
    return 'done'


def restart(args, service, backend):
    home = Path(args.home).expanduser()
    if args.dry_run:
        print('would restart Softcom Router')
        return 0
    if os.path.lexists(home / 'service-paused'):
        raise SystemExit('Choose Start in Settings first.')
    release = service.current_release_dir(home)
    if release is None:
        raise SystemExit('Softcom Router needs setup before it can restart.')
    state = json.loads((home / 'mixed-router-state.json').read_text())
    python = service.find_python(args.python or sys.executable)
    if not python:
        raise SystemExit('Softcom Router needs repair before it can restart.')
    # The repair lifecycle waits for the old process to leave. Same-version
    # health after TERM alone could accept the process that is still draining.
    backend.install(python, home, state, release, None)
    if not service.wait_version(state, service.current_version(home)):
        raise SystemExit('Softcom Router did not restart. Choose Repair.')
    print('Softcom Router restarted')
    return 0
