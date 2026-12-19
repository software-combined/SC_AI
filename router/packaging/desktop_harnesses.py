"""Read-only app discovery for the desktop snapshot. Never export paths or launch clients."""
import shutil
import subprocess
import sys

from native_payload import load


def _run(command, **kwargs):
    # Both lookups share the controller's 15-second snapshot budget.
    kwargs['timeout'] = min(4, kwargs.get('timeout', 4))
    return subprocess.run(command, **kwargs)


def detect():
    platform = load('claude_desktop_platform')
    found = {}
    for name, app in (('codex', load('codex_desktop_switch').CODEX), ('claude', platform.CLAUDE)):
        try:
            platform.app_identity(sys.platform, app=app, run=_run)
            found[name] = True
        except OSError as exc:
            reason = getattr(exc, 'facts', {}).get('reason')
            uncertain = reason == 'timeout' or (name == 'codex' and reason and reason != 'app_unavailable')
            found[name] = None if uncertain else False
        except (subprocess.SubprocessError, ValueError, KeyError, TypeError):
            found[name] = None
    path = load('client_executable').client_path()
    for name in ('codex', 'claude'):
        found[name + '_cli'] = bool(shutil.which(name, path=path))
    return found
