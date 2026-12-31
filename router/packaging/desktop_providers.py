"""Build a safe inventory from the registry. No credential data goes to the UI."""
from native_payload import load

KEYS = load('diagnostics')._provider_defs()
OPTIONAL = {'provider.' + p.id: p.id for p in KEYS.external_defs() if not p.required}


def inventory(raw, status):
    providers = []
    for provider in KEYS.external_defs():
        info = raw.get('providers', {}).get(provider.id, {})
        if provider.id == KEYS.default_id():
            state, action = status, 'setup.key'
        else:
            state = ('saved' if info.get('key_usable') is True else
                     'attention' if info.get('key_present') is True else 'needed')
            action = 'provider.' + provider.id
        providers.append(dict(label=provider.label, state=state, action=action,
                              regional=provider.regional))
    return providers


def apply(home, resources, action):
    if action == 'help.github':
        import webbrowser
        return dict(outcome='done' if webbrowser.open('https://github.com/software-combined/SC_AI') else 'failed')
    setup = load('native_setup')
    if action in OPTIONAL:
        rc = setup._optional_key(resources, home, provider_id=OPTIONAL[action])
    else:
        if action == 'setup.add' and load('native_dialog').confirm_result(
                'Set up all detected harnesses?\n\nSetup can restart your apps and install a newer Softcom AI version.',
                home, labels=('Set up', 'Cancel')) is not True:
            return dict(outcome='cancelled')
        if action == 'setup.resume' and load('native_dialog').confirm_result(
                'Repair Softcom AI?\n\nThis restores the service and assistant connections. '
                'Your assistants may close. Repair can also install a newer version. '
                'Your saved keys and choices stay in place.', home, labels=('Repair', 'Cancel')) is not True:
            return dict(outcome='cancelled')
        rc = setup.onboard(resources, home, action.split('.')[1])
    return dict(outcome='cancelled' if rc is None else 'done' if rc == 0 else 'failed')
