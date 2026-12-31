"""Change only the requested harness. The installer owns attachment and restore."""
import hashlib
import os
import sys

from native_payload import load

GROUPS = {'codex': ('codex',), 'claude': ('claude', 'claude-desktop')}


def question(names, removing):
    labels = load('client_choice').LABELS
    title = ' and '.join(labels[key] for key in names)
    action = 'Remove connection' if removing else 'Connect'
    heading = f'Remove the connection for {title}?' if removing else f'Connect {title}?'
    detail = ('Restore previous settings. Keep saved keys, other connections and the Router service.' if removing
              else 'Use Softcom AI with your saved model settings.')
    return heading + '\n\n' + detail + ' Finish active tasks and close the affected apps first.', (action, 'Cancel')


def change(home, action, dialog):
    name, verb = action.split('.')
    group = GROUPS[name]
    removing = verb == 'disconnect'
    service = load('service')
    service.require_live_home(home, action)
    installer = load('install')
    receipts = installer._codex_config
    before = receipts.read_receipt(home).get('clients', {})
    names = [key for key in group if key in before]
    if not removing:
        if service._state.read_strict(service._state.path(home)).get('client') == 'none':
            return dict(outcome='unavailable', feedback='Service-only setup is active. Use setup with an explicit '
                        'client choice before connecting an app.')
        found = load('desktop_harnesses').detect()
        available = {'codex': found.get('codex') or found.get('codex_cli'),
                     'claude': found.get('claude_cli'), 'claude-desktop': found.get('claude')}
        names = [key for key in group if key not in before and available[key]]
    if not names:
        return dict(outcome='unavailable', feedback='Connections changed. Choose Check again.')
    text, labels = question(names, removing)
    if dialog.confirm_result(text, home, labels=labels) is not True:
        return dict(outcome='cancelled')
    with service.install_lock(home, 'update.lock') as updating:
        if not updating:
            return dict(outcome='unavailable', feedback=load('desktop_update').busy(home))
        with service.install_lock(home) as installing:
            if not installing:
                return dict(outcome='unavailable', feedback=load('desktop_update').busy(home))
            if (before != receipts.read_receipt(home).get('clients', {})
                    or any(os.path.lexists(home / marker) for marker in (
                        'codex-switch-pending.json', '.claude-profile-rotation-pending.json',
                        'installation-pending.json', '.router-removed', 'service-paused'))):
                return dict(outcome='unavailable', feedback='Check setup in Support before continuing.')
            if removing:
                switch = load('codex_switch_config')
                if name == 'codex' and switch.current(home) in switch.ROUTED_VARIANTS:
                    return dict(outcome='unavailable', feedback=switch.SWITCHED_REFUSAL)
                try:
                    disconnect(home, installer, group, before)
                except (OSError, ValueError, SystemExit):
                    return dict(outcome='unavailable', feedback='Removal incomplete. Check setup in Support, '
                                'then retry Remove connection.')
            else:
                connect(home, installer, names)
            return dict(outcome='done', feedback='Connection updated. Reopen the affected apps.')


def save(home, installer, names, removing):
    service = installer._svc
    attached = installer._codex_config.read_receipt(home).get('clients', {})

    def record(state):
        excluded = set(state.get('disconnected', ()))
        excluded = excluded.union(names) if removing else excluded.difference(names)
        state['disconnected'] = sorted(excluded)
        terminals = [key for key in ('codex', 'claude') if key in attached and key not in excluded]
        state['clients'] = installer._client_choice._choice(terminals)

    if service._state.update(home, record, service._atomic_write) is None:
        raise ValueError('Missing Router state')


def disconnect(home, installer, group, before):
    removal = load('client_removal')
    receipts = installer._codex_config
    plans = removal.preflight(home, receipts, sys.executable, targets=group)
    if not plans or before != receipts.read_receipt(home).get('clients', {}):
        raise ValueError('Connections changed')
    # Save intent before restoring any files. Recovery must not reinsert the
    # block if a write fails before we can retire the receipt.
    save(home, installer, group, True)
    for key, entry, files in plans:
        if entry != receipts.read_receipt(home).get('clients', {}).get(key):
            raise ValueError('Connection changed')
        if key == 'codex':
            digest = hashlib.sha256(files[0][1].encode()).hexdigest()
            installer._restore_owned_config(home, sys.executable, digest, entry)
        else:
            removal.apply(files)
    if 'claude-desktop' in group:
        load('claude_profile_hook').uninstall(home)
        for key, entry, _ in plans:
            receipts.drop_client(home, key, expected=entry)
    if not set(group).isdisjoint(receipts.read_receipt(home).get('clients', {})):
        raise ValueError('Connection removal incomplete')


def connect(home, installer, names):
    service = installer._svc
    state = service._state.read_strict(service._state.path(home))
    if state.get('client') == 'none' or not service.health(state, timeout=2):
        raise ValueError('Check setup before connecting')
    state['claude_mode'] = state.get('anthropic_mode', state.get('claude_mode', 'subscription'))
    try:
        installer._client_choice.attach_each(home, state, state.get('openai_mode', 'subscription'), names,
            codex=installer._codex_config, desktop=installer._desktop_config, claude=installer.attach_claude,
            python=sys.executable, explicit=True)
    finally:
        # Desktop and terminal attach independently. Keep a successful sibling
        # connected if the other one refused its settings.
        completed = set(names).intersection(installer._codex_config.read_receipt(home).get('clients', {}))
        if completed:
            save(home, installer, completed, False)
    if completed != set(names):
        raise ValueError('Connection incomplete')
