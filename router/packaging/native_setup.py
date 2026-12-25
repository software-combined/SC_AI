"""Graphical setup and maintenance, running entirely on the bundled Python."""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_payload import install_arguments, load, metadata, read_json, record_channel, retained, succeeded as _succeeded
import setup_completion as _completion

ACTIONS = (('resume', 'Repair'), ('status', 'Check setup'),
           ('add', 'Set up detected harnesses'), ('key', 'Manage provider access'),
           ('remove', 'Remove Softcom AI'))


def environment(resources):
    """Find the packaged wrapper; it scopes GTK dependencies to its child."""
    env = dict(os.environ)
    gui = Path(resources) / 'gui'
    if gui.is_dir():
        env['PATH'] = str(gui / 'bin') + os.pathsep + env.get('PATH', '')
    return env


def run_installer(resources, home, flags=(), run=subprocess.run):
    key, repair, package = (flag in flags for flag in ('--setup', '--repair', '--install-package'))
    args = install_arguments(resources, home, key=key, repair=repair and not package)
    if package and repair:
        args.append('--repair')  # Use the verified local package, not the remote repair feed.
    args += [flag for flag in flags if flag not in ('--setup', '--repair', '--install-package')]
    if flags and not (key or repair or package) and '--desktop' not in args:
        # Mode-only completion follows every attachment, Claude desktop included.
        if 'claude-desktop' in load('codex_config').read_receipt(home).get('clients', {}):
            args.append('--desktop')
    env = environment(resources)
    env.update(ROUTER_NO_KEY_WINDOW='1', ROUTER_NO_NOTICE='1')
    env['SCG_NATIVE_RESOURCES'] = str(resources)
    return load('install_delivery').run_logged(home, 'setup',
        'key' if key else 'repair' if repair else 'install',
        lambda: run(args, capture_output=True, text=True, timeout=900, env=env))


def status(resources, home, run=subprocess.run, *, readiness=True):
    python = Path(resources) / 'runtime' / metadata(resources)['runtime_exec']
    source = load('native_controller').launcher_source(home, Path(resources) / 'router')
    result = run([str(python), str(source / 'packaging/install.py'),
                  '--status', '--json', '--home', str(home)], capture_output=True,
                 text=True, timeout=30, env=environment(resources))
    if result.returncode:
        raise ValueError('The router status could not be checked.')
    facts = json.loads(result.stdout)
    if readiness:
        progress = read_json(Path(home) / 'setup-progress.json')
        facts['onboarding'] = load('native_readiness').check(home, source, facts, progress, run)
    facts['downloads'] = {'access_ready': True, 'public': True}
    return facts


def _complete_choices(resources, home):
    return _completion.complete_native(resources, home, run_installer)


def _key(resources, home, replace=False, run=subprocess.run, confirm=True):
    """Return the key window's outcome: 0 saved/usable, 1 reported failure, 2 cancel.

    Setup passes confirm=False: its closing notice is the one confirmation.
    """
    state = read_json(Path(home) / 'mixed-router-state.json')
    if not replace:
        diagnostics = load('diagnostics')
        if not diagnostics._provider_defs().unhandled(Path(home), state, diagnostics._key_private):
            return _complete_choices(resources, home)
    if replace:
        with load('native_dialog').Progress('Opening key setup\n\nThis can take a few minutes. '
                'Cancel closes setup after the current step finishes.', home=home) as progress:
            result = run_installer(resources, home, ['--setup'])
        if progress.cancelled:
            return 2
        if not _succeeded(result):
            raise ValueError('The key window could not be prepared. Try setup again.')
        state = read_json(Path(home) / 'mixed-router-state.json')
    setup = state.get('setup', {})
    if not setup.get('nonce') or setup.get('expires', 0) <= time.time():
        return _complete_choices(resources, home)
    python = Path(resources) / 'runtime' / metadata(resources)['runtime_exec']
    url = 'http://127.0.0.1:%s/%s/setup/%s' % (state['port'], state['token'], setup['nonce'])
    release = Path(home) / 'releases' / (Path(home) / 'current').read_text().strip()
    try:
        attached = load('codex_config').read_receipt(home).get('clients', {})
    except (OSError, ValueError):  # An unreadable receipt must not block replacing the key.
        attached = {}
    clients = state.get('clients', 'codex')
    if clients == 'none' and 'claude-desktop' in attached:
        clients = 'claude'  # Kept for older key windows; the current window ignores --clients.
    env = dict(environment(resources), ROUTER_HOME=str(home))
    if replace:
        env['ROUTER_CANCEL_REPLACEMENT'] = '1'
    if not confirm:
        env['ROUTER_NO_KEY_CONFIRM'] = '1'
    result = run([str(python), '-m', 'ai_router.key_prompt', '--stdin',
                  '--clients', clients], input=url + '\n',
                 capture_output=True, text=True, cwd=release, env=env)
    if result.returncode in (1, 2):
        return result.returncode
    if result.returncode != 0:
        raise ValueError('The key window could not finish. Open Softcom AI to try again.')
    return _complete_choices(resources, home)


def _check(resources, home, dialog):
    facts = status(resources, home)
    if not facts.get('serving'):
        dialog.message(REPAIR_NOTICE, home=home)
        return
    update = facts.get('update', {})
    if update.get('required_action'):
        dialog.message('Softcom AI is running, but updates need attention.\n\n'
            'Running version: %s\nLatest known for this channel: %s\nLast successful check: %s\n\n'
            'Choose Repair to continue.' % (facts.get('running_version') or 'Unknown',
            update.get('latest_known_version') or 'Unknown',
            load('update_status').display_time(update.get('last_successful_check_at'))), home=home)
        return
    if facts.get('service_key_usable') is False:
        if dialog.confirm_result('Model access needs setup.\n\n'
                'Use your Microsoft work account with Softcom Hub or enter your own OpenRouter API key.',
                home, labels=('Set up access', 'Cancel')) is True:
            _key(resources, home, replace=True)
        return
    if not facts['onboarding'].get('choices_applied', True):
        _complete_choices(resources, home)
        facts = status(resources, home)
    pending = facts['onboarding']['clients']
    saved_key = facts.get('service_key_usable') is True
    ready_message = _completion.ready_message(pending, saved_key)
    if update.get('retry_pending'):
        ready_message += ' An update check is pending. Updates will retry automatically.'
    if facts['onboarding'].get('ready'):
        dialog.message(ready_message, home=home)
        return
    if not saved_key and dialog.confirm_result(
            'Softcom AI is running. Setup is not finished.\n\n'
            'Finish setup now? You may need to restart your assistants and send a test message.',
            home, labels=('Finish setup', 'Cancel')) is not True:
        return
    if not pending or any(not row['plugins_available'] for row in pending.values()):
        dialog.message('Your assistant tools still need setup. Open Softcom AI and choose Repair.', home=home)
        return
    progress = read_json(Path(home) / 'setup-progress.json')
    for client, checks in pending.items():
        if checks['fresh_session_confirmed'] and checks['reply_seen']:
            continue
        if not _completion.confirm_client(home, dialog, client, saved_key):
            return
        if not load('native_readiness').successful_reply(home, progress['started'], client):
            dialog.message('A successful reply has not reached Softcom AI yet. '
                           'Check your selected model, then open Softcom AI and choose Check setup.', home=home)
            return
        confirmed = progress.setdefault('confirmed_clients', [])
        if client not in confirmed:
            confirmed.append(client)
        load('atomic_write').replace_json(Path(home) / 'setup-progress.json', progress)
    facts = status(resources, home)
    dialog.message(ready_message if facts['onboarding']['ready'] else
                   'Setup is saved. Open Softcom AI and choose Check setup to finish.', home=home)


def _remove(resources, home, dialog, doc):
    try:  # Before anything closes: removal refuses while Codex is switched.
        load('codex_switch_config').refuse_switched(home)
    except SystemExit as exc:
        dialog.message(str(exc))
        return 0
    if dialog.confirm_result('Remove Softcom AI and restore your assistant settings?\n\n'
                             'Your key and saved settings will stay on this computer. '
                             'Worlds is also removed if you installed it, and its agents stop.', home,
                             labels=('Remove Softcom AI', 'Cancel')) is not True:
        return 0
    clients = load('codex_config').read_receipt(home).get('clients', {})
    if not load('repair_ui').close_assistants(home, removing=True):
        return 0
    python = resources / 'runtime' / doc['runtime_exec']
    source = load('native_controller').launcher_source(home, resources / 'router')
    with dialog.Progress('Removing Softcom AI. If an update is running, removal waits for it '
                         'to finish. A message appears when removal is done.', button='OK'):
        result = subprocess.run([str(python), str(source / 'packaging/install.py'), '--home', str(home),
                                 '--uninstall'], capture_output=True, text=True, timeout=600,
                                env=environment(resources))
    if 'deferred:' in (result.stdout or ''):
        dialog.message('Softcom AI is still updating, so nothing was removed. '
                       'Try again in a few minutes.')
        return 1
    if not _succeeded(result):
        dialog.message('Softcom AI could not be removed safely. Contact Software Combined IT.')
        return result.returncode or 1
    reopen = [label for name, label in (('codex', 'Codex'), ('claude', 'Claude Code')) if name in clients]
    finish = ' Quit and reopen %s to finish.' % ' and '.join(reopen) if reopen else ''
    dialog.message('Softcom AI was removed.%s\n\nYour model key and settings stay in %s, so setting '
                   'up Softcom AI again keeps them. Delete that folder to remove them.' % (finish, home))
    return 0


def _optional_key(resources, home, run=subprocess.run, provider_id=None):
    """Ask only for the optional key. Keep the installed service and clients running."""
    service = load('service')
    python = Path(resources) / 'runtime' / metadata(resources)['runtime_exec']
    with service.install_lock(home, name='optional-key.lock') as held:
        release = service.current_release_dir(home)
        if not held or not release:
            raise ValueError('Model access is busy. Please try again shortly.')
        args = ['-m', 'ai_router.optional_key']
        if provider_id:
            # A retained older runtime must fail closed instead of using its default provider.
            args = ['-c', 'import sys; from ai_router.optional_key import main; sys.exit(main(sys.argv[1]))',
                    provider_id]
        result = run([str(python), *args],
                     cwd=release, env=dict(environment(resources), ROUTER_HOME=str(home)),
                     capture_output=True, timeout=960)
    if result.returncode not in (0, 2):
        raise ValueError('Open Softcom AI and choose Repair, then try again.')
    return 0


def onboard(resources, home, action=None):
    if sys.platform == 'win32' and action != 'remove':
        # Scheduled maintenance runs outside the installer's ROUTER_NO_NOTICE environment.
        with load('service').install_lock(home, '.update-notice.lock', wait=60) as held:
            if not held:
                load('update_reconcile').log(home, 'setup', 'dialog_busy')
                return 1
            return _onboard(resources, home, action)
    return _onboard(resources, home, action)


def _onboard(resources, home, action):
    started = time.monotonic()

    def milestone(event):
        load('update_reconcile').log(home, 'setup', event,
                                     elapsed_ms=round((time.monotonic() - started) * 1000))

    dialog = load('native_dialog')
    existing = (home / 'current').exists() or (home / 'current').is_symlink()
    action = action or (dialog.choose('What would you like to do?', ACTIONS) if existing else 'resume')
    if action is None:
        return 0
    if action == 'signin':
        dialog.message('Softcom AI downloads are public. No download sign-in is needed.')
        return 0
    if action == 'status':
        _check(resources, home, dialog)
        return 0
    if action == 'key':
        return 1 if _key(resources, home, replace=True) == 1 else 0
    if action == 'refuseless':
        return _optional_key(resources, home)
    doc = metadata(resources)
    if action == 'remove':
        return _remove(resources, home, dialog, doc)
    package_install = action == 'install'
    progress_args = {}
    if package_install and (state := read_json(home / 'mixed-router-state.json')):
        plan = _completion.package_plan(home, state, doc['version'], dialog)
        if plan is None:
            return None
        flags, progress_args = plan
    else:  # A manual run attaches every assistant it finds; nothing asks which.
        flags = ['--repair'] if existing else []
    if action == 'add':  # An explicit request: it also connects over a saved `--clients none`.
        flags.append('--connect-found')
    with dialog.Progress(home=home, **progress_args) as progress:
        permanent = retained(resources, home)
        milestone('files_ready')
        python = permanent / 'runtime' / doc['runtime_exec']
        if sys.platform != 'win32':
            load('native_shortcuts').install(home, permanent, python)
        result = run_installer(permanent, home, flags)
        milestone('installer_returned')
    if not _succeeded(result):
        dialog.message('Setup could not finish. '
                       'Open Softcom AI to try again, or contact Software Combined IT.')
        return 1
    output = getattr(result, 'stdout', '') or ''
    # A same-version or older package changes nothing, so its channel is not adopted.
    up_to_date = package_install and existing and any(
        line.startswith('up to date') for line in output.splitlines())
    if not up_to_date and not (package_install and '--repair' in flags):
        record_channel(permanent, home, existing=existing, package=package_install)
    try:
        permanent = load('native_resources').current(home)
        doc = metadata(permanent)
    except (OSError, ValueError, KeyError):
        pass
    source = permanent / 'router'
    python = permanent / 'runtime' / doc['runtime_exec']
    if sys.platform != 'win32':
        load('native_controller').install(home, source)
        load('native_shortcuts').install(home, permanent, python)
        load('native_resources').confirm_controls(home, permanent)
    atomic = load('atomic_write')
    if not package_install or read_json(home / 'setup-progress.json').get('version') != doc['version']:
        atomic.replace_json(home / 'setup-progress.json',
                            {'version': doc['version'], 'started': time.time(), 'confirmed_clients': []})
    if progress.cancelled:
        load('desktop_menu').start(home, permanent, after_update=True)
        return None  # Cancelled, so nothing optional follows.
    try:
        milestone('key_step_started')
        key_result = _key(permanent, home, confirm=False)
        milestone('key_step_returned')
        if key_result == 0:
            _finish(permanent, home, dialog, up_to_date)
        return 1 if key_result == 1 else 0
    finally:
        # Keep Providers accessible even when the key window failed or was deferred.
        load('desktop_menu').start(home, permanent, after_update=not package_install)


REPAIR_NOTICE = 'Softcom AI needs repair. Open Softcom AI and choose Repair in Support.'


def _finish(resources, home, dialog, up_to_date):
    """Setup's one closing notice; Check setup in the menu verifies a reply."""
    started = time.monotonic()
    try:
        serving = status(resources, home, readiness=False).get('serving')
    except Exception:  # Any failed check fails closed to the repair notice.
        serving = False
    load('update_reconcile').log(home, 'setup', 'status_checked',
                                 duration_ms=round((time.monotonic() - started) * 1000))
    if not serving:
        dialog.message(REPAIR_NOTICE, home=home)
        return
    if up_to_date:
        dialog.message('Softcom AI is up to date.', home=home)
        return
    try:
        attached = load('codex_config').read_receipt(home).get('clients', {})
    except (OSError, ValueError):
        attached = {}
    opened = 'codex' in attached and _completion.codex_open(sys.platform)
    if dialog.message(_completion.finish_message(attached, codex_open=opened), home=home):
        # The notice already asks for the restart; a later restart notice would repeat it.
        load('notice').suppress_closed_client_restart(home)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resources', type=Path, required=True)
    parser.add_argument('--home', type=Path, default=Path.home() / '.codex/mixed-model-router')
    parser.add_argument('--status', action='store_true')
    parser.add_argument('--worlds', choices=('ask', 'add'), help='also install Worlds, or offer it on a first install')
    parser.add_argument('--action', choices=['install', *[key for key, _ in ACTIONS]])
    args = parser.parse_args(argv)
    resources = args.resources.resolve()
    try:
        if args.home.expanduser().is_symlink():
            raise ValueError('The setup folder is not safe to use.')
        args.home = args.home.expanduser().resolve()
        metadata(resources)
        os.environ.update(environment(resources))
        if args.status:
            print(json.dumps(status(resources, args.home)))
            return 0
        dialog = load('client_dialog')
        previous = dialog.desktop_home
        try:
            dialog.desktop_home = args.home
            add = args.worlds == 'add' or args.worlds == 'ask' and load('worlds_service').offer(args.home)
            result = onboard(resources, args.home, args.action)
            if add and result == 0:
                load('worlds_service').after_setup(args.home)
            return result or 0
        finally:
            dialog.desktop_home = previous
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        if args.status:
            return 1
        message = str(exc) if isinstance(exc, _completion.SavedKeyError) else (
            'Setup needs attention. Open Softcom AI to try again, or contact Software Combined IT.')
        load('native_dialog').message(message, home=args.home)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
