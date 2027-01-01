"""Launch the real desktop window with synthetic, in-memory actions only."""
import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'packaging'))
sys.path.insert(0, str(ROOT))
from ai_router import work_account  # noqa: E402
from native_payload import load  # noqa: E402


def client(name):
    return dict(id=name, label='Codex' if name == 'codex' else 'Claude', selected='subscription',
                sign_in_status=None, choices=[dict(id=key, enabled=True, label=label)
                                             for key, label in load('desktop_control').DESTINATIONS[name]])


def sample_code():
    """The three corner marks of a pairing code around made-up dots. It cannot be scanned."""
    size, rows = 35, []
    for y in range(size):
        cells = ''
        for x in range(size):
            dx, dy = min(x - 1, size - 2 - x), min(y - 1, size - 2 - y)
            corner = 0 <= dx < 8 and 0 <= dy < 8 and not (x > size // 2 and y > size // 2)
            ring = max(abs(dx - 3), abs(dy - 3))
            cells += str(int(ring in (0, 1, 3) if corner else min(dx, dy) >= 0 and (x * x + 3 * y + x * y) % 5 < 2))
        rows.append(cells)
    return rows


def picker_sample():
    """A synthetic list for both window previews and offline visual checks."""
    examples = [('River', 'OpenRouter'), ('Fern', 'OpenRouter'), ('River', 'AWS Bedrock'),
                ('Atlas', 'Refuseless'), ('Echo', 'OpenRouter')]
    return dict(custom=False, revision='sample', unavailable=0, models=[
        dict(id=str(i), name='Example: ' + name + ' · ' + provider, upstream='example/' + name.lower(),
             checked=i < 2, preview=i >= 2) for i, (name, provider) in enumerate(examples)])


def sample():
    return dict(service_state='running', status='Running', version='1.7.0', running_version='1.7.0', key_status='saved',
                providers=load('desktop_providers').inventory({}, 'saved'),
                clients=[client('codex')], detected=dict(codex=True, claude=False), autostart=True,
                worlds=dict(state='absent'), picker_sample=picker_sample(),
                update=dict(channel='stable',
                latest_known_version='1.7.0', last_successful_check='Today'))


class Preview:
    def __init__(self):
        self.facts = sample()
        self.facts['preview'] = True
        self.facts['detected']['claude'] = True  # Show the disabled state until sample setup.

    def control(self, home, resources, action=None):
        from copy import deepcopy
        dialog = load('native_dialog')
        facts = self.facts
        if not action or action == 'harnesses.detect':
            return deepcopy(facts)
        if action in ('codex.subscription', 'codex.signed_in', 'codex.openrouter_fallback',
                      'claude.openrouter', 'claude.subscription'):
            name, key = action.split('.')
            row = next(c for c in facts['clients'] if c['id'] == name)
            choice = next(c for c in load('desktop_pages').options(row) if c[0] == action)
            question = 'Switch and restart ' + row['label'] + '?\n\n' + choice[1] + '\n' + choice[2]
            if not dialog.confirm_result(question, labels=('Switch and restart', 'Cancel')):
                return dict(outcome='cancelled')
            row.update(selected='subscription' if key == 'subscription' else 'openrouter',
                       sign_in_status='ChatGPT sign-in not used' if key == 'openrouter_fallback'
                       else 'ChatGPT sign-in required' if key == 'signed_in' else None)
        elif action.startswith('provider.') or action == 'setup.key':
            provider = next(p for p in facts['providers'] if p['action'] == action)
            prompt = load('desktop_prompt')
            if action == 'setup.key':
                choice = prompt.show(home, work_account.QUESTION, ('Continue', 'Cancel'), options=work_account.CHOICES)
                if not choice:
                    return dict(outcome='cancelled')
                if choice == 'work':
                    dialog.message('Preview only. No account was accessed.')
                    return dict(outcome='done')
            if not prompt.show(home, 'Preview only. This sample key cannot be changed or saved.',
                               ('Use sample key', 'Cancel'), key=provider['label'], sample=True):
                return dict(outcome='cancelled')
            provider['state'] = 'saved'
        elif action == 'help.github':
            return load('desktop_providers').apply(home, resources, action)
        elif action == 'startup.toggle':
            facts['autostart'] = not facts['autostart']
        elif action.endswith(('.disconnect', '.connect')):
            name, verb = action.split('.')
            owner = load('desktop_connections')
            removing = verb == 'disconnect'
            prompt, labels = owner.question([owner.GROUPS[name][-1]], removing)
            if not dialog.confirm_result(prompt, labels=labels):
                return dict(outcome='cancelled')
            facts['clients'] = [row for row in facts['clients'] if row['id'] != name]
            if not removing:
                facts['clients'].append(client(name))
        elif action == 'setup.add':
            if not dialog.confirm_result('Set up all detected harnesses?\n\nThis preview uses sample data.',
                                         labels=('Set up', 'Cancel')):
                return dict(outcome='cancelled')
            attached = {row['id'] for row in facts['clients']}
            for name in ('codex', 'claude'):
                if facts['detected'].get(name) and name not in attached:
                    facts['clients'].append(client(name))
        elif action.startswith('worlds.'):
            owner, label = load('worlds_service'), action.split('.')[1]
            if action == 'worlds.pair':
                load('desktop_prompt').show(home, owner.PAIR, ('Done',), code=sample_code(), entry='Link',
                                            value='https://worlds.example/#pair=sample', sample=True)
                return dict(outcome='done')
            text = owner.INSTALL if label == 'install' else owner.consent('worlds.example') if label == 'enable' else (
                label.capitalize() + ' Worlds?\n\nPreview only. No agent runs.')
            if not dialog.confirm_result(text, labels=(label.capitalize(), 'Cancel')):
                return dict(outcome='cancelled')
            state = dict(install='setup', setup='off', enable='connected', disable='off', remove='absent').get(label)
            if state:
                facts['worlds'] = dict(state=state, server='worlds.example', project='sample-project', devices=1)
        elif action in ('channel.stable', 'channel.beta'):
            target = action.split('.')[1]
            if not load('desktop_channel').confirm(home, target):
                return dict(outcome='cancelled')
            facts['update'] = dict(channel=target, last_successful_check='Today')
        elif action in ('updates.check', 'updates.review'):
            latest = '1.7.1.5' if facts['update']['channel'] == 'beta' else '1.7.1'
            newer = load('desktop_model')._version(latest) > load('desktop_model')._version(facts['version'])
            facts['update'].update(latest_known_version=latest, required_action='update' if newer else None)
        elif action == 'router.start':
            facts.update(status='Running', running_version=facts['version'], service_state='running')
            return dict(outcome='done', service_state='running')
        elif action in ('router.stop', 'router.restart', 'menu.quit'):
            clients = ['claude-desktop' if row['id'] == 'claude' else row['id'] for row in facts['clients']]
            text, labels = load('desktop_service').question(action, clients, facts['service_state'] == 'stopped')
            text += '\n\nPreview only. Your live router is unchanged.'
            if dialog.confirm_result(text, labels=labels) is not True:
                return dict(outcome='cancelled')
            if action == 'router.stop':
                facts.update(status='Service stopped', running_version='Unknown', service_state='stopped')
                return dict(outcome='done', service_state='stopped')
            if action == 'menu.quit':
                return dict(outcome='quit')
            facts['running_version'] = facts['version']
            return dict(outcome='done', service_state='running', feedback='Preview restarted.', show='overview')
        elif action == 'updates.install':
            latest = load('desktop_model').release_status(facts)[1]
            if not latest or not dialog.confirm_result(
                    'Install version ' + latest + '?\n\nThis preview changes only the sample version.',
                    labels=('Install update', 'Cancel')):
                return dict(outcome='cancelled')
            facts.update(version=latest, running_version=latest)
            facts['update']['required_action'] = None
        elif action == 'setup.resume':
            if not dialog.confirm_result('Repair Softcom AI?\n\nThis preview shows the installer '
                                         'without changing your computer.', labels=('Repair', 'Cancel')):
                return dict(outcome='cancelled')
            import time
            with dialog.Progress(home=home) as wait:
                for _ in range(40):
                    if wait.process.poll() is not None:
                        return dict(outcome='cancelled')
                    time.sleep(.1)
        elif action == 'setup.remove':
            dialog.confirm_result('Remove Softcom AI?\n\nThis preview cannot remove your installation.',
                                  labels=('Remove Softcom AI', 'Cancel'))
        else:
            dialog.message('Preview only. No applications, keys or settings were changed.')
        return dict(outcome='done')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--helper', type=Path, help='Native menu binary built from this checkout')
    args = parser.parse_args()
    preview = Preview()
    if args.helper:
        os.environ['SCG_ROUTER_PREVIEW'] = '1'
        menu = load('desktop_menu')
        menu._control = preview.control
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            load('client_dialog').desktop_home = home
            (home / 'control').mkdir()
            (home / 'installer.json').write_text('{"version":"1.7.0"}')
            (home / 'router/packaging/assets').mkdir(parents=True)
            shutil.copy(load('client_dialog').ICON, home / 'router/packaging/assets')
            shutil.copy(args.helper, home / 'control')
            return menu.run_menu(home, home)
    with tempfile.TemporaryDirectory() as tmp:
        standalone(preview, Path(tmp))


def standalone(preview, home):
    load('client_dialog').desktop_home = home
    ui = load('desktop_window').Window(lambda action: preview.control(home, home, action),
                                       preference=home / 'desktop-appearance')
    ui.root.protocol('WM_DELETE_WINDOW', ui.root.quit)
    ui.root.bind('<Escape>', lambda _: ui.show() if ui.page not in load('desktop_pages').PAGES else ui.root.quit())
    def draw():
        ui.pump(preview.facts)
        ui.root.after(70, draw)
    ui.show()
    draw()
    ui.root.mainloop()


if __name__ == '__main__':
    sys.exit(main())
