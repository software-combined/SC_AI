"""Start Worlds at sign-in on each platform. Separate from Router's own service.

`turn_on` registers the program and starts it now. `turn_off` removes the
registration. The caller has already asked the connector to stop, because
Windows has no other way to end its agents cleanly.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import loader  # noqa: E402

PACKAGING = Path(__file__).resolve().parents[1]
UNIT = 'softcom-worlds.service'
LABEL = 'com.softwarecombined.worlds'
STOP_SECONDS = 30
RUNNING = '.worlds.run.lock'  # The Windows launcher holds it for as long as Worlds runs.


def _load(name):
    return loader.load(PACKAGING / (name + '.py'))


def _unit(node, connector):
    quote = _load('systemd').quote
    return ('[Unit]\nDescription=Worlds connector for Softcom AI\n'
            '[Service]\nExecStart=%s %s run\nWorkingDirectory=%%h\nRestart=on-failure\nRestartSec=15\n'
            'TimeoutStopSec=%d\n[Install]\nWantedBy=default.target\n'
            % (quote(node, True), quote(connector, True), STOP_SECONDS))


def _plist(home, node, connector):
    log = str(home / 'logs/worlds.log')
    return dict(Label=LABEL, ProgramArguments=[str(node), str(connector), 'run'], RunAtLoad=True,
                KeepAlive={'SuccessfulExit': False}, ThrottleInterval=15, ExitTimeOut=STOP_SECONDS,
                ProcessType='Interactive', WorkingDirectory=str(Path.home()),
                StandardOutPath=log, StandardErrorPath=log)


def _shortcut(home, python, on, run):
    startup = _load('desktop_startup')
    startup.windows_link(startup.windows_folder() / 'Softcom AI Worlds.lnk', python,
                         [str(home / 'worlds_launch.py')], LABEL + ':' + str(home), on, run)


def _pythonw(python):
    path = Path(python).with_name('pythonw.exe')
    if not path.is_file():
        raise ValueError('The bundled Windows setup application is incomplete.')
    return path


def turn_on(home, node, connector, python, run=subprocess.run, platform=sys.platform):
    if platform == 'linux':
        manager = _load('systemd').Manager(home, run)
        manager.check()
        manager.units.mkdir(parents=True, exist_ok=True)
        _load('atomic_write').replace_text(manager.units / UNIT, _unit(node, connector))
        manager.ctl('daemon-reload')
        manager.ctl('enable', '--now', UNIT)
    elif platform == 'darwin':
        launchd = _load('launchd')
        (home / 'logs').mkdir(exist_ok=True)
        launchd.write_plist(launchd.plist_path(LABEL), _plist(home, node, connector))
        if not launchd.reload_job(run, os.getuid(), LABEL, unload_timeout=STOP_SECONDS + 15):
            raise OSError('Worlds did not start')
    else:
        _load('service')._install_home_file(home, PACKAGING.parent, 'worlds_launch.py')
        pythonw = _pythonw(python)
        _shortcut(home, pythonw, True, run)
        subprocess.Popen([str(pythonw), str(home / 'worlds_launch.py')], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def turn_off(home, run=subprocess.run, platform=sys.platform):
    if platform == 'linux':
        manager = _load('systemd').Manager(home, run)
        if (manager.units / UNIT).is_file():
            manager.ctl('disable', '--now', UNIT)
            (manager.units / UNIT).unlink()
            manager.ctl('daemon-reload')
    elif platform == 'darwin':
        launchd = _load('launchd')
        if not launchd.unload(run, os.getuid(), LABEL, timeout=STOP_SECONDS + 15):
            raise OSError('Worlds did not stop')
        launchd.plist_path(LABEL).unlink(missing_ok=True)
    else:
        _shortcut(home, '', False, run)
        # The launcher ends a connector that ignored the request, then releases this.
        with _load('service').install_lock(home, RUNNING, wait=STOP_SECONDS + 20) as ended:
            if not ended:
                raise OSError('Worlds did not stop')


def refresh(home, python, run=subprocess.run, platform=sys.platform):
    """An app update replaces the Python that Windows uses to start Worlds. Other platforms start Node.js directly."""
    if platform == 'win32':
        _load('service')._install_home_file(home, PACKAGING.parent, 'worlds_launch.py')
        _shortcut(home, _pythonw(python), True, run)
