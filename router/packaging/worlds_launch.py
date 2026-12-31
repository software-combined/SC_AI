"""Windows sign-in entry point for Worlds, written by the installer. Not imported.

Windows starts it with pythonw, so no console window appears. It runs the
connector, and starts it again only after a failure while Worlds is turned on.
Once Worlds is turned off, it ends a connector that did not stop by itself, such
as one that was still starting. The app waits for its lock before it says "off".
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

try:
    import msvcrt
except ImportError:  # Tests on other platforms.
    msvcrt = None

GRACE = 30
home = Path(__file__).resolve().parent
root, log = home / 'worlds', home / 'logs' / 'worlds.log'
hidden = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def installed():
    """The copy to run, or None when Worlds is off or removed."""
    try:
        doc = json.loads((root / 'installed.json').read_text())
    except FileNotFoundError:
        return None
    return doc['id'] if doc.get('enabled') else None


def turned_off():
    try:
        return installed() is None
    except (OSError, ValueError):
        return False  # The app is replacing the file.


def run(folder, output):
    child = subprocess.Popen([str(folder / 'node/node.exe'), str(folder / 'app/src/cli.ts'), 'run'],
                             stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                             cwd=Path.home(), creationflags=hidden)
    waited = 0
    while child.poll() is None:
        time.sleep(1)
        waited = waited + 1 if turned_off() else 0
        if waited >= GRACE:
            subprocess.run(['taskkill', '/PID', str(child.pid), '/T', '/F'], stdin=subprocess.DEVNULL,
                           stdout=output, stderr=subprocess.STDOUT, creationflags=hidden)
            child.wait(10)
    return child.returncode


lock = os.open(home / '.worlds.run.lock', os.O_RDWR | os.O_CREAT, 0o600)
if msvcrt:
    try:
        msvcrt.locking(lock, msvcrt.LK_NBLCK, 1)
    except OSError:
        sys.exit(0)  # Worlds already runs.
while copy := installed():
    log.parent.mkdir(exist_ok=True)
    try:
        if log.stat().st_size > 1048576:
            os.replace(log, log.with_suffix('.log.1'))
    except OSError:
        pass  # Rotation must not stop the service.
    with log.open('ab') as stream:
        if run(root / copy, stream) == 0:
            break
    time.sleep(15)
