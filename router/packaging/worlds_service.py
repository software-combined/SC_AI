"""Install, set up, turn on and remove Worlds, the optional agent service.

Worlds is separate from Router: its own folder, process, start-up entry and
version. Its settings and paired devices stay in the person's home folder, so
removing the service keeps them.
"""
import http.client
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loader  # noqa: E402
from native_payload import load, read_json

runtime = load('worlds_runtime')
startup = loader.load(Path(__file__).with_name('platforms') / 'worlds.py', 'router_platform_worlds')
ACTIONS = tuple('worlds.' + name for name in (
    'install', 'setup', 'enable', 'disable', 'pair', 'devices', 'update', 'remove'))
INSTALL = ('Install Worlds?\n\nWorlds is a small 3D office on your phone where you see your Codex and Claude agents, '
           'give them jobs and answer their questions. They work on this computer.\n\n'
           'You need a Worlds server, and Codex or Claude Code installed and signed in. '
           'It downloads about 200\u00a0MB, uses about 700\u00a0MB and stays off until you turn it on.')
OFFER = ('Install Softcom AI\n\nWorlds is an optional extra: a small 3D office on your phone where you see your Codex '
         'and Claude agents and give them jobs. It downloads about 200\u00a0MB, uses about 700\u00a0MB and '
         'stays off until you turn it on. '
         'You can add or remove it later in Services.')
PROGRESS = 'Installing Worlds\n\nThis can take a few minutes. Cancel stops after the current step finishes.'
SERVER = ('Worlds server\n\nEnter the address of your server, such as https://worlds.example. '
          'Ask the person who runs the server if you do not have it.\n\n'
          'Use a server that no other computer uses. Sharing one disconnects the other computer '
          'and removes its paired devices.')
TOKEN = 'Worlds server\n\nEnter the access token of the same server. It is saved only on this computer.'
FOLDER = ('Where should your agents work?\n\nChoose one project folder, such as a Git repository. Your agents start '
          'there, follow its instructions and treat everything inside it as part of the job.\n\n'
          'A folder that holds several projects also works. Then name the project in each job you give.')
PAIR = ('Pair a device\n\nScan this code with your phone, or open the link on another device. '
        'It works once, for 10 minutes. Anyone who opens it can direct your agents.\n\n'
        'Your phone then opens Worlds. Tap an agent there to give it a job.')
WINDOW = 'Worlds needs the Softcom AI window for this step. Restart Softcom AI, then try again.'


class Notice(RuntimeError):
    """A plain message safe to show as it is."""


def settings():
    return Path.home() / '.softcom-worlds'


def _root(home):
    return Path(home).resolve() / 'worlds'


def _installed(home):
    try:
        doc = read_json(_root(home) / 'installed.json')
        return doc if (_root(home) / doc['id']).is_dir() else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _save(home, **changes):
    doc = {**_installed(home), **changes}
    load('atomic_write').replace_json(_root(home) / 'installed.json', doc)


def turned_on(home):
    return _installed(home).get('enabled') is True


def _programs(home):
    node, _, connector = runtime.programs(_root(home) / _installed(home)['id'])
    return node, connector


def _ask(route, timeout=2):
    """The running connector's answer, or None. It listens on this computer only."""
    try:
        control = read_json(settings() / 'control.json')
        request = urllib.request.Request('http://127.0.0.1:%d%s' % (control['port'], route), method='POST',
                                         headers={'Authorization': 'Bearer ' + control['token']})
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with direct.open(request, timeout=timeout) as reply:
            return json.load(reply)
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):  # Another program may use the port.
        return None


def facts(home):
    """What the Services page shows. Fast and quiet, because the app repeats it."""
    installed = _installed(home)
    if not installed:
        return dict(state='absent')
    try:
        config = json.loads((settings() / 'config.json').read_text(encoding='utf-8'))  # Node.js wrote it.
        server, project = urlsplit(config['server']).netloc, Path(config['agents'][0]['cwd']).name
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        server = project = None
    on = turned_on(home)
    live = _ask('/status', timeout=1) if on and server else None
    state = ('offline' if on and live is None else 'setup' if not server else 'off' if not on else
             'connected' if live.get('connected') else 'refused' if live.get('refused') else 'waiting')
    return dict(state=state, server=server, project=project, update=installed['id'] != runtime.identity(),
                devices=(live or {}).get('devices', 0))


def _wait(ready, seconds):
    deadline = time.monotonic() + seconds
    while not ready():
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.5)
    return True


def _start(home):
    _save(home, enabled=True)
    try:
        startup.turn_on(Path(home).resolve(), *_programs(home), sys.executable)
        if _wait(lambda: _ask('/status'), 30):
            return
    except (OSError, ValueError, subprocess.SubprocessError, SystemExit):
        pass
    _stop(home)
    raise Notice('Worlds could not start, so it is turned off. Try again. '
                 'On Linux, it needs a normal desktop sign-in with systemd.')


def _stop(home):
    """Agents end first. The start-up entry goes even when the connector does not answer.

    False means that Worlds stopped but a full disk kept that from being saved.
    """
    saved = True
    try:
        if _installed(home):
            _save(home, enabled=False)
    except OSError:
        saved = False  # A full disk must not keep agents running.
    if _ask('/shutdown', timeout=10):
        _wait(lambda: _ask('/status') is None, startup.STOP_SECONDS)
    try:
        startup.turn_off(Path(home).resolve())
        stopped = not _ask('/status')
    except (OSError, subprocess.SubprocessError, SystemExit):
        stopped = False
    if not stopped:
        raise Notice('Worlds did not stop. Try again. If it still runs, sign out of this computer and back in.')
    return saved


def _add(home):
    """Put this release's copy in place. A running older copy keeps working until the swap."""
    root = _root(home)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with load('native_dialog').Progress(PROGRESS, home=home, themed=True) as progress:
        folder = runtime.install(root, lambda: progress.process.poll() is not None)
    running = _installed(home).get('enabled')
    if running:
        _stop(home)
    _save(home, id=folder.name, enabled=False)
    if running:
        _start(home)
    runtime.prune(root, folder)


def _question(home, text, labels=('Continue', 'Cancel'), **fields):
    answer = load('desktop_prompt').show(home, text, labels, timeout=900, **fields)
    if answer is None:
        raise Notice(WINDOW)
    return answer


def _setup(home):
    dialog = load('native_dialog')
    part, current = 'both', facts(home)
    if current['server']:
        part = dialog.choose('What would you like to change?', (
            ('project', 'The folder your agents work in'), ('server', 'Server address and access token')))
        if part is None:
            return dict(outcome='cancelled')
    arguments, token = [], None
    if part in ('both', 'server'):
        address = _question(home, SERVER, entry='Server address')
        token = address and _question(home, TOKEN, entry='Access token', masked=True)
        if not token:
            return dict(outcome='cancelled')
        arguments += ['--server', address if '://' in address else 'https://' + address, '--token-stdin']
    if part in ('both', 'project'):
        folder = (_question(home, FOLDER, ('Choose folder', 'Cancel'))
                  and _question(home, 'Choose the folder your agents work in', folder=str(Path.home())))
        if not folder:
            return dict(outcome='cancelled')
        arguments += ['--project', folder]
    node, connector = _programs(home)
    result = subprocess.run([str(node), str(connector), 'setup', *arguments], input=token or '',
                            capture_output=True, text=True, timeout=60,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        problem = result.stderr.strip()  # The connector explains a wrong address or token in one line.
        raise Notice(problem if problem and '\n' not in problem else 'The set-up could not be saved. Try again.')
    if current['state'] == 'setup':
        return dict(outcome='done', feedback='Worlds is set up. Turn it on when you are ready.')
    if current['state'] != 'off':
        _stop(home)
        _start(home)
    return dict(outcome='done', feedback='Saved. Pair your devices again if the server changed.')


def consent(server):
    return ('Turn on Worlds?\n\nIts agents run as you, with full access to your files, apps and accounts. '
            'Some risky actions wait for your approval, but Worlds cannot recognise them all. '
            'Agent messages, code and screens pass through %s. Use only a server you trust.\n\n'
            'Worlds also starts when you sign in.' % server)


def _enable(home):
    if load('native_dialog').confirm_result(consent(facts(home)['server']), home,
                                            labels=('Turn on', 'Cancel')) is not True:
        return dict(outcome='cancelled')
    _start(home)
    return dict(outcome='done', feedback='Worlds is on.' + (
        '' if facts(home)['devices'] else ' Choose Pair a device to connect your phone.'))


def _pair():
    answer = _ask('/pair')
    if not answer:
        raise Notice('Worlds is not running. Turn it off and on, then try again.')
    return answer


def _devices(home):
    dialog, rows = load('native_dialog'), _ask('/devices')
    if rows is None:
        raise Notice('Worlds is not running. Turn it off and on, then try again.')
    if not rows:
        dialog.message('No devices are paired.', home=home)
        return dict(outcome='done')
    # Two phones can share a name, so each choice also shows when it was paired.
    options = [(row['id'], '%s, paired %s' % (row['name'], time.strftime('%d/%m/%Y %H:%M', time.localtime(
        row['pairedAt'] / 1000)))) for row in rows]
    chosen = dialog.choose('Which device should lose access?', options, labels=('Remove device', 'Close'))
    if chosen is None:
        return dict(outcome='cancelled')
    removed = (_ask('/devices/remove/' + quote(chosen, safe='')) or {}).get('removed')
    if not removed:
        raise Notice('The device could not be removed. Try again.')
    return dict(outcome='done', feedback='Device removed. It can no longer direct your agents.')


def apply(home, action):
    dialog = load('native_dialog')
    with load('service').install_lock(Path(home), '.worlds.lock') as held:
        if not held:
            raise Notice('Worlds is already changing. Try again shortly.')
        if action == 'worlds.pair':
            answer = _pair()
            _question(home, PAIR, ('Done',), code=answer['code'], entry='Link', value=answer['link'], sample=True)
            return dict(outcome='done')
        if action in ('worlds.setup', 'worlds.enable', 'worlds.devices'):
            return {'setup': _setup, 'enable': _enable, 'devices': _devices}[action.split('.')[1]](home)
        question, label = {
            'worlds.install': (INSTALL, 'Install'),
            'worlds.update': ('Update Worlds?\n\nIf it is on, its agents stop and it starts again.', 'Update'),
            'worlds.disable': ('Turn off Worlds?\n\nIts agents stop now, even in the middle of a task. '
                               'Your set-up and paired devices stay.', 'Turn off'),
            'worlds.remove': ('Remove Worlds?\n\nIts agents stop and its program files are deleted. Your projects, '
                              'set-up and paired devices stay on this computer.', 'Remove Worlds')}[action]
        if dialog.confirm_result(question, home, labels=(label, 'Cancel')) is not True:
            return dict(outcome='cancelled')
        if action == 'worlds.disable':
            if not _stop(home):
                raise Notice('Worlds stopped, but this could not be saved. '
                             'Free some disk space, then turn it off again.')
            return dict(outcome='done', feedback='Worlds is off.')
        if action == 'worlds.remove':
            remove(home)
            return dict(outcome='done', feedback='Worlds was removed.')
        try:
            _add(home)
        except runtime.Cancelled:
            return dict(outcome='cancelled')
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            raise Notice('Worlds could not be downloaded. Check your internet connection and free disk space, '
                         'then try again.') from None
        return dict(outcome='done', feedback='Worlds is up to date.' if action == 'worlds.update' else
                    'Worlds is installed. Choose Set up.')


def remove(home):
    _stop(home)
    (_root(home) / 'installed.json').unlink(missing_ok=True)
    runtime.prune(_root(home))
    try:
        _root(home).rmdir()
    except OSError:
        pass  # A locked copy stays whole, so a later install can use it.


def uninstall(home):
    """Part of removing Softcom AI: no agent may keep running without the app that manages it.

    It comes before the assistants, because a running agent blocks safe changes to their settings.
    """
    if _root(home).is_dir():
        try:
            remove(home)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError, SystemExit):
            raise SystemExit('Worlds did not stop. No assistants were detached; retry removal.') from None


def refresh(home, python):
    """After an app update. A failure here must not undo that update."""
    try:
        if _installed(home).get('enabled'):
            startup.refresh(Path(home).resolve(), python)
    except (OSError, ValueError, subprocess.SubprocessError, SystemExit) as exc:
        load('update_reconcile').log(Path(home), 'worlds', 'refresh_failed', error=type(exc).__name__)


def offer(home):
    """The installer's options, with Worlds switched off. No answer means no Worlds, and never stops the install."""
    if (Path(home) / 'current').exists():
        return False
    return load('desktop_prompt').show(home, OFFER, ('Continue',), toggle='Also install Worlds') is True


def after_setup(home):
    """The person ticked Worlds in the installer. Softcom AI is already installed, whatever happens here."""
    dialog = load('native_dialog')
    if _installed(home) or not (Path(home) / 'current').exists():
        return
    try:
        with load('service').install_lock(Path(home), '.worlds.lock') as held:
            if not held:
                return
            _add(home)
        dialog.message('Worlds is installed and turned off.\n\n'
                       'To set it up, open Softcom AI and choose Services.', home=home)
    except runtime.Cancelled:
        pass
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        dialog.message('Worlds could not be installed. Softcom AI is ready to use.\n\n'
                       'To try again, open Softcom AI and choose Services.', home=home)
