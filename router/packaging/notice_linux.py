"""Restart only the Linux desktop that owns this user's Codex profile."""
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_payload import load, metadata

EXTRA = Path('/usr/bin/chatgpt-desktop-extra')
MANUAL = 'Couldn’t confirm the restart\n\nIf Codex is still open, quit it. Then open Codex again.'
LABELS = ('Restart Codex', 'Later')


def command(home, clients, names):
    """Use the retained runtime. The updater's temporary directory can disappear."""
    resources = load('native_resources').current(home)
    worker = resources / 'router/packaging/notice_linux.py'
    if not worker.is_file():
        return None
    python = resources / 'runtime' / metadata(resources)['runtime_exec']
    return [str(python), '-I', '-B', str(worker), str(home), load('client_dialog').TITLE,
            clients, *names]


def owner():
    """Electron's shared-profile lock identifies the main process, excluding sandbox and helpers."""
    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    lock = config / 'Codex/SingletonLock'
    try:
        host, _, number = os.readlink(lock).rpartition('-')
    except FileNotFoundError:
        return None
    if (host != socket.gethostname() or not number.isascii() or not number.isdecimal()
            or number.startswith('0') or len(number) > 7):
        raise ValueError('Invalid Codex profile owner')
    pid = int(number)
    proc = Path('/proc') / str(pid)
    if pid <= 1 or proc.stat().st_uid != os.getuid():
        raise ValueError('Unexpected desktop user')
    exe = os.readlink(proc / 'exe')
    fields = (proc / 'stat').read_bytes().rsplit(b') ', 1)[-1].split()
    if len(fields) < 20:
        raise ValueError('Incomplete process status')
    started = int(fields[19])
    boot = time.time() - time.clock_gettime(time.CLOCK_BOOTTIME)
    if lock.lstat().st_mtime + 2 < boot + started / os.sysconf('SC_CLK_TCK'):
        raise ValueError('Stale Codex profile lock')
    linux = load('desktop_linux')
    app = linux.app_identity('codex')
    if exe == app['exe']:
        launch = ('/usr/bin/gtk-launch', app['desktop_id'])
    elif linux.codex_copy(exe):
        launch = (str(EXTRA),)
    else:
        raise ValueError('Unverified Codex desktop')
    if not os.access(launch[0], os.X_OK):
        raise OSError('Codex launcher unavailable')
    return pid, started, launch


def restart(target):
    """Pin the process before rechecking consent. Never escalate or retry a launch."""
    pid, _, launch = target
    fd = os.pidfd_open(pid)
    try:
        if owner() != target:
            return False
        exited = select.poll()
        exited.register(fd, select.POLLIN)
        signal.pidfd_send_signal(fd, signal.SIGTERM)
        if not exited.poll(15000):
            return False
    finally:
        os.close(fd)
    subprocess.Popen(launch, cwd=Path.home(), start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        time.sleep(.25)
        try:
            current = owner()
        except (OSError, ValueError):
            continue
        if current and current[:2] != target[:2] and current[2] == launch:
            return True
    return False


def present(home, text, labels=('OK',)):
    answer = load('desktop_prompt').show(home, text, labels, require_answer=True)
    if answer is not None:
        return answer
    dialog = load('client_dialog')
    command = dialog.notice_argv(text, 'linux', len(labels) > 1, labels, dialog.tool(home=home))
    return subprocess.run(command).returncode == 0


def offer(home, clients, names):
    try:
        target = owner()
    except (OSError, ValueError):
        target = None
        action = 'Quit and reopen Codex.'
    else:
        action = 'Open Codex.' if not target else 'Finish active work before restarting Codex.'
    if target and (not hasattr(os, 'pidfd_open') or not hasattr(signal, 'pidfd_send_signal')):
        target, action = None, 'Quit and reopen Codex.'
    if names:
        action = ('If your harness is open, restart it to make the new models available '
                  'in the model selector.')
    elif clients == 'both':
        action += ' Restart Claude Code separately.'
    heading = 'New models available' if names else 'Softcom Router is ready'
    listed = '\n'.join(names) + '\n\n' if names else ''
    text = heading + '\n\n' + listed + action
    if not target:
        present(home, text)
        return
    if present(home, text, LABELS):
        try:
            if restart(target):
                return
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        present(home, MANUAL)


if __name__ == '__main__':
    home, title, clients, *names = sys.argv[1:]
    offer(Path(home), clients, names)
