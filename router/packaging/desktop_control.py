"""Redacted desktop status and allowlisted actions; configuration stays with its owners."""
import argparse
import contextlib
import http.client
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_payload import load, succeeded

lifecycle = load('desktop_service')
providers = load('desktop_providers')
worlds = load('worlds_service')
desktop_update = load('desktop_update')
DESTINATIONS = {
    'codex': [('subscription', 'ChatGPT + OpenRouter'), ('openrouter', 'OpenRouter')],
    'claude': [('subscription', 'Claude subscription'), ('openrouter', 'OpenRouter')]}
MAINTENANCE = ('setup.status', 'setup.resume', 'setup.add', 'setup.key', 'setup.refuseless', 'setup.remove',
               'router.start', 'router.stop', 'menu.quit', 'router.restart',
               'updates.check', 'updates.review', 'updates.install',
               'help.guide', 'help.support', 'startup.toggle')
ACTIONS = ('help.github',) + tuple(load('desktop_channel').CHANNELS) + tuple(providers.OPTIONAL) + MAINTENANCE + tuple(
    client + '.' + action for client in DESTINATIONS for action in ('subscription', 'openrouter', 'open')) + (
    'codex.openrouter_fallback', 'codex.signed_in', 'codex.limit_offer',
    'codex.disconnect', 'claude.disconnect', 'codex.connect', 'claude.connect') + worlds.ACTIONS
_status = load('update_status')


class Notice(RuntimeError):
    """A plain message safe to show as it is."""
def version(value):
    return _status.version(value) or 'Unknown'


def snapshot(home):
    """No dialogs, model requests, credential values or private paths."""
    home = Path(home)
    raw = load('diagnostics')._status_document(home)
    clients = []
    for client, receipt_name in (('codex', 'codex'), ('claude', 'claude-desktop')):
        if receipt_name not in raw.get('clients', {}):
            continue
        selected, subscription, sign_in_status = None, True, None
        try:
            if client == 'codex':
                owner = load('codex_switch_config')
                entry = owner._codex.codex_attachment(home)
                owner.managed_block(entry)
                subscription = entry.get('openai_mode') != 'none'
                variant = owner.current(home)
                selected = ('openrouter' if not subscription or variant in owner.ROUTED_VARIANTS
                            else 'subscription')
                if selected == 'openrouter':
                    sign_in_status = ('ChatGPT sign-in not used' if not subscription or variant == owner.SWITCHED
                                      else 'ChatGPT sign-in required')
            else:
                owner = load('claude_desktop_switch')
                subscription = owner.subscription_chosen(home)
                _, doc = owner.attached_profile(home)
                selected = 'subscription' if doc['deploymentMode'] == '1p' else 'openrouter'
        except (Exception, SystemExit):
            selected = None
        attached = raw['clients'][receipt_name].get('attached', True)
        clients.append(dict(id=client, label='Codex' if client == 'codex' else 'Claude',
                            selected=selected if attached else None, sign_in_status=sign_in_status,
                            choices=[dict(id=key, label=label, enabled=key != 'subscription' or subscription,
                                          reselect=client == 'codex' and key == 'openrouter' and subscription)
                                     for key, label in DESTINATIONS[client]]))
    health = raw.get('routing_healthy')
    usable, present = raw.get('service_key_usable'), raw.get('service_key_present')
    key_status = ('saved' if usable is True else
                  'attention' if usable is False and present is True else
                  'needed' if usable is False else 'unknown')
    status = ('Running' if health is True else
              'Router is not running' if health is False else 'Status unknown')
    if health is True and key_status in ('needed', 'attention'):
        status = 'Key needed' if key_status == 'needed' else 'Needs attention'
    service_state = lifecycle.status(home, raw)
    if service_state in ('interrupted', 'stopped'):
        status = 'Service stopped' if service_state == 'stopped' else 'Check service'
    updates = raw['update'] if isinstance(raw.get('update'), dict) else {}
    update = dict(pinned=(home / 'feed').exists(), latest_known_version=version(updates.get('latest_known_version')),
        source=updates.get('source') if isinstance(updates.get('source'), str)
        and re.fullmatch(r'[0-9a-f]{64}', updates['source']) else None,
        channel='beta' if raw.get('channel') == 'beta' else 'stable',
        last_successful_check=_status.display_time(updates.get('last_successful_check_at')),
        last_successful_check_at=_status.stamp(updates.get('last_successful_check_at')),
        required_action=updates.get('required_action') if updates.get('required_action') in ('update', 'repair') else None,
        retry_pending=updates.get('retry_pending') is True,
        problem=desktop_update.problem(updates) if updates.get('retry_pending') is True else None,
        component_repairs=_status.components({'component_repairs': updates.get('component_repairs')}))
    delivery = 'unknown'
    try:
        value = json.loads((home / 'desktop-delivery.json').read_text()).get('status')
        if value in ('ready', 'failed'):
            delivery = value
    except (OSError, ValueError, AttributeError):
        pass
    return dict(schema=1, status=status, service_state=service_state, version=version(raw.get('version')),
                running_version=version(raw.get('running_version')), update=update,
                providers=providers.inventory(raw, key_status), clients=clients,
                detected=load('desktop_harnesses').detect(),
                worlds=worlds.facts(home),
                terminal=raw.get('clients', {}).get('claude', {}).get('attached') is True,
                autostart=load('desktop_startup').enabled(home),
                menu_delivery=delivery, key_status=key_status)


def picker(home, client, change=None):
    """Use the running Router's key-scoped view. Never follow redirects or send provider keys."""
    if client not in DESTINATIONS:
        raise ValueError('Unknown client')
    service = load('service')
    state = service._state.read(service._state.path(home))
    if not state or type(state.get('port')) is not int or not isinstance(state.get('token'), str):
        raise Notice('Check setup in Support, then try again.')
    conn = http.client.HTTPConnection('127.0.0.1', state['port'], timeout=10)
    try:
        body = json.dumps(change) if change is not None else None
        conn.request('POST' if change is not None else 'GET', '/picker/' + client, body,
                     {'Authorization': 'Bearer ' + state['token'], 'Content-Type': 'application/json'})
        with conn.getresponse() as reply:
            if reply.status == 409:
                raise Notice('The list changed. Reload it and check your choices.')
            if reply.status == 503:
                raise Notice('Router can’t read or save your choices. Check file access and free space. '
                             'If a newer Router saved them, use that version.')
            if reply.status != 200:
                raise Notice('Couldn’t open the model list. Check setup in Support.')
            return json.loads(reply.read(16 * 1024 * 1024))
    finally:
        conn.close()


def _installer(home, flags, run):
    controller = load('native_controller').installer(home)
    command = controller or Path(__file__).with_name('install.py')
    def launch():
        return run([sys.executable, str(command), '--home', str(home)] + list(flags),
                   capture_output=True, text=True, timeout=900,
                   env={k: v for k, v in os.environ.items() if k != 'ROUTER_UPDATE_ORIGIN'},
                   **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}))
    if '--update' in flags:
        return load('install_delivery').run_logged(home, 'menu', 'update', launch)
    return launch()


def execute(home, resources, action, run=subprocess.run, say=lambda text: None):
    if action not in ACTIONS:
        raise ValueError('Unknown desktop action')
    home, resources = Path(home), Path(resources)
    dialog = load('native_dialog')
    if action in ('router.restart', 'updates.install') and os.path.lexists(home / 'service-paused'):
        raise Notice('Choose Start in Settings first.')
    if action.startswith(('setup.', 'provider.')) or action == 'help.github':
        return providers.apply(home, resources, action)
    if action in worlds.ACTIONS:
        return worlds.apply(home, action)
    if action.startswith('channel.'):
        return load('desktop_channel').switch(home, action)
    # A running agent looks like an open assistant, so a switch could not finish.
    if (action.startswith(('codex.', 'claude.')) and not action.endswith(('.open', '.limit_offer'))
            and worlds.turned_on(home)):
        raise Notice('Turn off Worlds in Services first. Its agents use the same assistant programs.')
    if action == 'codex.limit_offer':
        return load('codex_switch_offer').offer_and_switch(home, dialog)
    if action.endswith(('.disconnect', '.connect')):
        return load('desktop_connections').change(home, action, dialog)
    if action.startswith(('codex.', 'claude.')):
        client, target = action.split('.')
        if client == 'codex':
            owner = load('codex_desktop_switch')
            if target == 'open':
                with load('service').install_lock(home) as held:
                    if not held:
                        raise Notice(desktop_update.busy(home))
                    owner._platform.open_app(sys.platform, app=owner.CODEX)
                result = True
            else:
                result = owner.switch(home, target={
                    'openrouter': 'openrouter_toggle', 'signed_in': 'openrouter',
                    'openrouter_fallback': 'switched',
                    'subscription': 'switched_back'}[target])
        else:
            owner = load('claude_desktop_switch')
            result = owner.switch(home, action='start' if target == 'open' else 'switch',
                                  target=None if target == 'open' else
                                  ('3p' if target == 'openrouter' else '1p'))
        return dict(outcome='cancelled' if result is None or result is False else 'done')
    if action == 'startup.toggle':
        startup = load('desktop_startup')
        with load('service').install_lock(home) as held:
            if not held:
                raise Notice(desktop_update.busy(home))
            startup.configure(home, resources, not startup.enabled(home))
        return dict(outcome='done')
    if action == 'help.guide':
        if sys.platform == 'win32':
            os.startfile('https://github.com/software-combined/SC_AI/blob/main/docs/troubleshooting/README.md')
            return dict(outcome='done')
        guide = resources / 'router/docs/troubleshooting/README.md'
        if not guide.exists():  # an older bundle keeps the flat page
            guide = resources / 'router/docs/troubleshooting.md'
        if sys.platform == 'darwin':
            command = ['open', str(guide)]
        else:
            command = ['xdg-open', str(guide)]
        run(command, check=True, timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return dict(outcome='done')
    if (inline := action == 'updates.review'):
        action = 'updates.check'
    if action in ('router.start', 'router.stop'):
        if action == 'router.stop' and not lifecycle.confirm(action, home, dialog):
            return dict(outcome='cancelled')
        service = load('service')
        platforms = service.load('router_platforms', Path(__file__).with_name('platforms') / '__init__.py')
        if lifecycle.change(home, action, service, platforms.host(service)) == 'busy':
            raise Notice(desktop_update.busy(home))
        return dict(outcome='done', service_state='running' if action == 'router.start' else 'stopped')
    if action in ('router.restart', 'menu.quit') and not lifecycle.confirm(action, home, dialog):
        return dict(outcome='cancelled')
    if action == 'menu.quit':
        return dict(outcome='quit')
    if action == 'updates.install' and dialog.confirm_result(
            'Install the update?\n\nThis takes a few minutes. The Softcom AI window closes and opens again '
            'when it is ready. Your settings and keys stay in place.\n\n'
            'A reply in progress in Codex or Claude may pause briefly.', home,
            labels=('Install update', 'Cancel')) is not True:
        return dict(outcome='cancelled')
    if action == 'updates.install':
        return dict(outcome='done', checked_update=None, feedback=desktop_update.install(
            home, lambda: _installer(home, ['--update'], run), say, Notice))
    flags = {'router.restart': ['--restart'], 'updates.check': ['--check-update', '--json'],
             'help.support': ['--support']}[action]
    result = _installer(home, flags, run)
    if result.returncode == 0 and not succeeded(result):
        raise Notice(desktop_update.busy(home))
    if result.returncode:
        if action == 'updates.check':
            raise Notice('Softcom AI could not check for updates. '
                         'Check your internet connection, then try again.')
        raise RuntimeError('Router action failed')
    if action == 'router.restart':
        return dict(outcome='done', service_state='running', feedback='Softcom AI restarted.', show='overview')
    if action == 'updates.check':
        checked = json.loads(result.stdout)
        available = checked.get('available') if version(checked.get('available')) != 'Unknown' else None
        needs_repair = checked.get('required_action') == 'repair'
        summary = ('Updates need repair. Choose Repair in Softcom AI.' if needs_repair
            else 'Version %s is available. Open About to install it.' % available
            if available else 'Softcom AI is up to date.')
        if not inline:
            dialog.message(summary)
        checked_at = _status.stamp(checked.get('checked_at')) or _status.utc_now()
        return dict(outcome='done', feedback='' if inline else summary, available=None if needs_repair else available,
                    checked_update=dict(installed=checked.get('installed'), latest=checked.get('latest'),
                        source=checked.get('source'), channel=checked.get('channel'),
                        repair=needs_repair, checked_at=checked_at, at=_status.display_time(checked_at)))
    if action == 'help.support':
        path = Path(result.stdout.strip())
        if (not path.is_absolute() or path.is_symlink() or not path.is_file()
                or path.parent.resolve() != (home / 'logs').resolve()
                or not re.fullmatch(r'support-\d{8}T\d{6}Z\.json', path.name)):
            raise ValueError('Invalid support bundle path')
        command = (['open', '-R', str(path)] if sys.platform == 'darwin' else
                   ['explorer', '/select,', str(path)] if sys.platform == 'win32' else
                   ['xdg-open', str(path.parent)])
        run(command, check=sys.platform != 'win32', timeout=15,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        dialog.message('Your redacted support bundle is in the opened folder.')
    return dict(outcome='done')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, required=True)
    parser.add_argument('--resources', type=Path, required=True)
    parser.add_argument('--action', choices=ACTIONS)
    args = parser.parse_args(argv)
    if args.action:
        load('client_dialog').desktop_home = args.home
    try:
        answers = sys.stdout

        def say(text):
            print(json.dumps(dict(progress=text)), file=answers, flush=True)
        # Owners can print diagnostics. Only the allowlisted response reaches the shell.
        with contextlib.redirect_stdout(io.StringIO()):
            result = execute(args.home, args.resources, args.action, say=say) if args.action else snapshot(args.home)
        print(json.dumps(result))
        return 0
    except (Exception, SystemExit) as exc:
        feedback = {}
        if args.action == 'updates.review':
            print(json.dumps(dict(outcome='unavailable', feedback='Could not check for updates. Try again later.')))
            return 1
        if args.action:
            safe = 'Softcom AI could not finish. Choose Repair, then try again.'
            try:
                shown = (Notice, worlds.Notice, load('codex_switch_transaction').SwitchError,
                         load('claude_desktop_switch').SwitchError)
                if isinstance(exc, shown):
                    safe = str(exc)
                    feedback = dict(feedback=safe)
            except Exception:
                pass  # A damaged install keeps the generic text.
            try:
                load('native_dialog').message(safe)
            except Exception:
                pass
        print(json.dumps(dict(outcome='failed', status='Needs attention', **feedback)))
        return 1


if __name__ == '__main__':
    sys.exit(main())
