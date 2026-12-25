"""Read-only inventory for installer retention. Never log process arguments."""
import os
import subprocess
import sys
from pathlib import Path

import loader

ROOT = Path(__file__).resolve().parents[1]


def _output(*args):
    return subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=10, text=True, errors='replace')


def _linux_processes():
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            command = (proc / 'cmdline').read_bytes()
            if not command:
                continue
            yield os.fsdecode(command)
            try:
                # Mapped runtime libraries may no longer have an open descriptor.
                with (proc / 'maps').open('rb') as mappings:
                    for line in mappings:
                        if b'/setup/' in line or b'/control/' in line or b'/releases/' in line:
                            yield os.fsdecode(line)
            except PermissionError:
                pass
            try:
                files = list((proc / 'fd').iterdir())
            except PermissionError:
                files = []
            for link in (proc / 'exe', proc / 'cwd', *files):
                try:
                    yield os.readlink(link)
                except (FileNotFoundError, PermissionError):
                    # Some user services deny ptrace even to their owner.
                    continue
        except (FileNotFoundError, ProcessLookupError):
            continue


def processes():
    if sys.platform == 'linux':
        yield from _linux_processes()
    elif sys.platform == 'darwin':
        yield _output('/bin/ps', '-ww', '-U', str(os.getuid()), '-o', 'command=')
        yield _output('/usr/sbin/lsof', '-nP', '-w', '-u', str(os.getuid()), '-Fn')
    elif sys.platform == 'win32':
        shell = loader.load(ROOT / 'windows_shell.py')
        script = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Get-CimInstance Win32_Process | ForEach-Object { $_.ExecutablePath; $_.CommandLine }
Get-ScheduledTask | Where-Object TaskName -like 'CodexMixedModelRouter*' |
    ForEach-Object { $_.Actions.Execute; $_.Actions.Arguments }
$shell = New-Object -ComObject WScript.Shell
Get-ChildItem ([Environment]::GetFolderPath('Programs')) -Filter 'SCG Router - *.lnk' |
    ForEach-Object { $shell.CreateShortcut($_.FullName).TargetPath }
"""
        # PowerShell startup alone can exceed 15 seconds on Windows ARM.
        yield shell.run_script(script, capture_output=True, check=True, text=True,
                               encoding='utf-8', timeout=60).stdout
    else:
        raise OSError('Unknown process inventory')


def jobs():
    if sys.platform == 'linux':
        units = loader.load(ROOT / 'systemd.py')
        config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
        for name in (units.SERVICE, units.UPDATE, units.EXPRESS_UPDATE):
            yield _output('systemctl', '--user', 'show', name, '--property=ExecStart', '--value')
            yield optional(config / 'systemd/user' / name)
        yield optional(config / 'autostart/com.softwarecombined.router.menu.desktop')
        data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
        yield optional(data / 'applications/com.softwarecombined.router.setup.desktop')
        for shortcut in (data / 'applications').glob('scg-router-*.desktop'):
            yield optional(shortcut)
    elif sys.platform == 'darwin':
        jobs = loader.load(ROOT / 'launchd.py')
        for label in (jobs.LABEL, jobs.UPDATE_LABEL, jobs.EXPRESS_LABEL, 'com.softwarecombined.router.menu'):
            plist = Path.home() / 'Library/LaunchAgents' / (label + '.plist')
            yield optional(plist)
            command = jobs.loaded_command(subprocess.run, os.getuid(), label)
            if command:
                yield '\n'.join(command)
        apps = Path.home() / 'Applications'
        for name in ('SCG Router', 'Softcom Router', 'Softcom AI', 'Switch Codex', 'Switch Claude', 'Open Claude'):
            yield optional(apps / (name + '.app') / 'Contents/MacOS' / name)
        for name in ('SCG Router', 'Softcom Router'):  # A renamed app keeps this until its refresh finishes.
            yield optional(apps / 'Softcom AI.app/Contents/MacOS' / name)


def _linux_locked(path):
    """Probe the files even when another user's process or ptrace policy hides handles."""
    import fcntl
    import signal
    import stat

    if not hasattr(fcntl, 'F_SETLEASE'):
        return True
    # An open racing this short lease sends SIGIO. Never let it kill the installer.
    previous = signal.signal(signal.SIGIO, signal.SIG_IGN)
    try:
        for _, _, files, directory in os.fwalk(path, onerror=_raise):
            for name in files:
                mode = os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode
                if stat.S_ISLNK(mode):
                    continue  # rmtree unlinks the link itself.
                if not stat.S_ISREG(mode):
                    return True
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                try:
                    # The kernel refuses an exclusive lease if any process has this inode open.
                    fcntl.fcntl(fd, fcntl.F_SETLEASE, fcntl.F_WRLCK)
                finally:
                    os.close(fd)  # Releases the lease without changing file contents.
    except OSError:
        return True
    finally:
        signal.signal(signal.SIGIO, previous)
    return False


def locked(path):
    """Check for sharing conflicts before removing any part of a tree."""
    if sys.platform == 'linux':
        return _linux_locked(path)
    if sys.platform != 'win32':
        return False
    import _winapi
    try:
        for directory, dirs, files in os.walk(path, onerror=_raise):
            for name in dirs + files:
                member = os.path.join(directory, name)
                if os.path.islink(member) or getattr(os.path, 'isjunction', lambda _: False)(member):
                    return True
                # FILE_FLAG_BACKUP_SEMANTICS permits directory handles. No sharing or writes.
                handle = _winapi.CreateFile(member, _winapi.GENERIC_READ, 0, 0, _winapi.OPEN_EXISTING,
                                            0x02000000, 0)
                _winapi.CloseHandle(handle)
    except OSError:
        return True
    return False


def _raise(error):
    raise error


def optional(path):
    try:
        return path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return ''
