"""Native window acceptance on disposable graphical desktops with sample data."""
import argparse
import json
import tkinter as tk
from contextlib import ExitStack
from html import escape
from pathlib import Path
import subprocess
import sys
import time

from PIL import ImageChops, ImageGrab
from desktop_preview import ROOT, client, load, sample, work_account


def descendants(parent):
    for child in parent.winfo_children():
        yield child
        yield from descendants(child)

def check_radio_backgrounds(ui, image):
    if ui.dark:
        for row in descendants(ui.root):
            if row.winfo_class() in ('Radiobutton', 'TRadiobutton'):
                x = row.winfo_rootx() - ui.root.winfo_rootx()
                y = row.winfo_rooty() - ui.root.winfo_rooty()
                area = image.crop((x, y, x + row.winfo_width(), y + row.winfo_height()))
                if sum(area.convert('L').histogram()[170:]) > area.width * area.height // 2:
                    raise ValueError('Light background behind dark-mode radio label')

def capture(window, facts, path, busy=None):
    root = window.root
    for _ in range(4):
        window.pump(facts, busy)
        time.sleep(.06)
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    image = ImageGrab.grab((x, y, x + root.winfo_width(), y + root.winfo_height()),
                           xdisplay='' if sys.platform.startswith('linux') else None).convert('RGB')
    image.save(path)
    check_radio_backgrounds(window, image)
    colors = image.getcolors(image.width * image.height)
    if len(colors) < 24 or max(n for n, _ in colors) < image.width * image.height / 10:
        raise ValueError('No readable window in ' + path.name)
    background = tuple(v // 257 for v in root.winfo_rgb(window.bg))
    if sum(n for n, rgb in colors if max(abs(a-b) for a, b in zip(rgb, background)) < 8) < image.width * 40:
        raise ValueError('Window hidden or wrong theme in ' + path.name)
    for name, button in window.actions.items():
        if button.winfo_width() < button.winfo_reqwidth() - 3:
            raise ValueError('Clipped button in ' + path.name + ' / ' + name)
    if not window.narrow and root.winfo_height() >= 500 and window.bar.winfo_ismapped():
        raise ValueError('Unnecessary scrollbar in ' + path.name)
    if not window.narrow:
        for widget in descendants(root):
            if widget.winfo_class() != 'Label':
                continue
            if str(widget.cget('text')).startswith('●  ') and widget.winfo_height() > 25:
                raise ValueError('Wrapped status label in ' + path.name)
            if widget.cget('text') in ('Desktop app', 'Codex', 'Claude'):
                if widget.winfo_height() > 1.8 * int(root.tk.call('font', 'metrics', widget['font'], '-linespace')):
                    raise ValueError('Split assistant label in ' + path.name)
    if window.body.winfo_width() != window.canvas.winfo_width():
        raise ValueError('Unexpected horizontal overflow')


def exercise(out, dark):
    sent, errors = [], []
    ui = load('desktop_window').Window(sent.append, dark)
    ui.root.report_callback_exception = lambda *error: errors.append(error[1])
    ui.root.geometry('+24+44')
    facts = sample()

    def shot(name, busy=None):
        capture(ui, facts, out / (('dark-' if dark else 'light-') + name + '.png'), busy)
        if not ui.narrow and (ui.root.winfo_width(), ui.root.winfo_height()) != window_size:
            raise ValueError('Window resized on ' + name)

    try:
        ui.show()
        ui.root.update()
        window_size = (ui.root.winfo_width(), ui.root.winfo_height())
        shot('harnesses')
        if sys.platform == 'linux' and ui.root.winfo_screenwidth() >= 1056 and ui.root.winfo_screenheight() >= 666:
            title_size = int(ui.root.tk.splitlist(ui.title.cget('font'))[1])
            if window_size != (1024, 570) or title_size != -31:
                raise ValueError('Linux window or title did not use the larger text layout')
        # A late configure event can report an old size after the window has settled.
        ui.root.event_generate('<Configure>', width=390, height=500)
        ui.pump(facts)
        if ui.narrow or 'Harnesses' not in ui.nav_buttons:
            raise ValueError('Standard window lost the navigation rail')
        if ('harnesses.detect' not in ui.actions or ui.title.cget('text') != 'Harnesses'
                or {'app.access', 'setup.add', 'claude.open'} & ui.actions.keys()):
            raise ValueError('Expected only available harness controls on the opening page')
        ui.actions['app.codex'].invoke()
        shot('connections')
        ui.actions['codex.openrouter_fallback'].invoke()
        ui.actions['app.overview'].invoke()
        shot('cancelled')
        if sent:
            raise ValueError('Cancel dispatched a switch')
        ui.show('codex')
        ui.pump(facts)
        ui.actions['codex.signed_in'].invoke()
        ui.actions['review'].invoke()
        if sent != ['codex.signed_in']:
            raise ValueError('Wrong sign-in target')
        ui.show()
        shot('switching', 'Switching…')
        ui.actions['codex.open'].invoke()
        if len(sent) != 1:
            raise ValueError('Action started during a switch')
        facts['detected']['claude'] = True
        shot('not-enabled')
        if 'setup.add' not in ui.actions or 'claude.open' in ui.actions:
            raise ValueError('Incorrect disabled harness controls')
        facts['clients'].append(client('claude'))
        facts['checked_harnesses'] = '12:34:56'
        shot('two-harnesses')
        facts['update'].update(required_action='update', latest_known_version='1.7.1')
        rail = ui.nav_buttons['Harnesses']
        for page in load('desktop_pages').PAGES[1:]:
            if page == 'Settings':
                ui.status.invoke()
            else:
                ui.show(page)
            shot(page.lower().replace(' ', '-'))
            if ui.nav_buttons['Harnesses'] is not rail or not rail.winfo_ismapped():
                raise ValueError('Navigation was rebuilt')
            if page == 'Support' and 'help.support' not in ui.actions:
                raise ValueError('Missing support bundle action')
            if page == 'Settings':
                ui.actions['router.stop'].invoke()
                facts.update(status='Service stopped', service_state='stopped')
                shot('stopped')
                if 'router.stop' in ui.actions or 'router.restart' in ui.actions:
                    raise ValueError('Paused service still offers stop or restart')
                ui.actions['router.start'].invoke()
                if sent[-2:] != ['router.stop', 'router.start']:
                    raise ValueError('Incorrect service controls')
                facts.update(status='Running', service_state='running')
                ui.actions['appearance.light' if dark else 'appearance.dark'].invoke()
                ui.pump(facts)
                if ui.dark == dark:
                    raise ValueError('Appearance did not change')
                ui.actions['appearance.system'].invoke()
                ui.pump(facts)
                rail = ui.nav_buttons['Harnesses']
        if ui.page != 'About':
            raise ValueError('About must be last')
        if sent.count('updates.review') != 1:
            raise ValueError('About must check once on entry')
        ui.actions['channel.stable'].invoke()
        ui.actions['channel.beta'].invoke()
        if [a for a in sent if a.startswith('channel.')] != ['channel.beta']:
            raise ValueError('Wrong channel action')
        ui.show('Providers')
        ui.pump(facts)
        ui.actions['app.add'].invoke()
        shot('add-provider')
        if 'setup.key' in ui.actions or 'provider.bedrock' not in ui.actions:
            raise ValueError('Add provider must exclude connected providers')
        for entry in facts['providers']:
            entry['state'] = 'saved'
        ui.show('Providers')
        shot('all-providers')
        if 'app.add' in ui.actions:
            raise ValueError('All providers installed')
        for entry in facts['providers']:
            entry['state'] = 'needed'
        shot('no-providers')
        facts.update(sample())
        facts['update'].update(channel='beta', required_action='update', latest_known_version='1.7.1.5')
        ui.show('About')
        shot('beta')
        facts['update']['retry_pending'] = True
        ui.pump(facts, feedback='Could not check for updates. Try again later.')
        if ui.bar.winfo_ismapped() and ui.root.winfo_height() >= 500:
            raise ValueError('Update retry causes the About page to scroll')
        if 'updates.install' not in ui.actions:
            raise ValueError('Missing beta update')
        facts.update(sample())
        shot('current')
        if 'updates.install' in ui.actions:
            raise ValueError('Offered an old update')
        ui.root.withdraw()
        ui.show()
        facts['clients'].clear()
        facts['detected'] = dict(codex=False, claude=False)
        facts['update'].clear()
        shot('empty')
        facts['terminal'] = True
        facts['detected']['claude_cli'] = True
        shot('terminal')
        facts.pop('terminal')
        facts.update(sample())
        facts['detected'].update(codex=None, codex_cli=True, claude_cli=True)
        shot('unavailable')
        if {'codex.open', 'app.codex', 'claude.open'} & ui.actions.keys():
            raise ValueError('Unverified desktop app offered in Harnesses')
        facts.update(sample())
        facts['running_version'] = '1.6.21'
        shot('restart-due')
        if 'app.updates' in ui.actions:
            raise ValueError('Unexpected update link on Harnesses')
        facts.update(sample())
        row = facts['clients'][0]
        row.update(selected='openrouter', sign_in_status='ChatGPT sign-in not used')
        for choice in row['choices']:
            if choice['id'] == 'subscription':
                choice['enabled'] = False
        shot('external-only')
        if 'app.codex' in ui.actions:
            raise ValueError('Unavailable subscription offered')
        facts.update(sample())
        facts['key_status'] = 'needed'
        facts['providers'][0]['state'] = 'needed'
        ui.show('Providers')
        shot('key-needed')
        ui.show()
        facts['status'] = 'Router is not running'
        shot('offline')
        facts['clients'][0]['selected'] = None
        shot('unknown-connection')
        if 'app.codex' in ui.actions:
            raise ValueError('Unknown connection still offers switch')
        ui.root.geometry('390x640+24+44')
        facts.update(sample())
        shot('narrow')
        if not ui.narrow or not ui.nav.winfo_ismapped():
            raise ValueError('Small window needs compact navigation')
        ui.show('codex')
        shot('narrow-switch')
        if errors:
            raise errors[0]
    finally:
        ui.root.destroy()


def examples():
    from ai_router import key_dialog, provider_defs
    for name, action in [('stop', 'router.stop'), ('restart', 'router.restart'), ('quit', 'menu.quit')]:
        yield name, *load('desktop_service').question(action, ['codex', 'claude-desktop']), {}
    yield 'work-hold', work_account.recovery_message(work_account.WORK_KEY_HOLD, True), ('Enter API key', 'Later'), {}
    setup, notice = load('setup_completion'), load('notice_windows')
    yield 'ready', setup.finish_message(['codex'], codex_open=False), ('OK',), {}
    yield 'ready-all', setup.finish_message(setup.CLIENT_LABELS), ('OK',), {}
    yield 'codex-restart', notice.RESTART, notice.LABELS, {}
    yield 'upgrade', setup.package_progress('1.7.8', '1.7.9', '1.7.8'), ('Cancel',), dict(waiting=True)
    yield 'install', load('native_dialog').Progress().text, ('Cancel',), dict(waiting=True)
    yield 'setup', 'What would you like to do?', ('Continue', 'Cancel'), dict(options=load('native_setup').ACTIONS)
    yield 'signin', work_account.INSTALL_QUESTION, ('Continue', 'Cancel'), dict(options=work_account.CHOICES)
    for provider in provider_defs.external_defs():
        yield ('key-' + provider.id, key_dialog.key_prompt(provider.id),
               (key_dialog.save_label(provider.id), 'Cancel'), dict(key=provider.label))


def prompts(out, dark):
    for name, text, labels, fields in examples():
        ui = load('desktop_prompt').build(text, labels, dark=dark, **fields)
        root = ui.root
        try:
            root.update()
            if 'key' in fields:
                if (not ui.entry['show'] or int(ui.entry['exportselection'])
                        or not ui.actions['accept'].instate(['disabled'])):
                    raise ValueError('Unsafe or unmasked entry')
                ui.entry.bind('<<Paste>>', lambda _: ui.entry.insert(0, 'synthetic-only') or 'break')
                ui.entry.winfo_children()[0].invoke('Paste')
            time.sleep(.2)
            root.update()
            x, y = root.winfo_rootx(), root.winfo_rooty()
            image = ImageGrab.grab((x, y, x + root.winfo_width(), y + root.winfo_height()),
                                   xdisplay='' if sys.platform.startswith('linux') else None).convert('RGB')
            image.save(out / (('dark-' if dark else 'light-') + name + '-confirm.png'))
            check_radio_backgrounds(ui, image)
            if len(image.getcolors(image.width * image.height)) < 24:
                raise ValueError('Unreadable dialog')
            for widget in descendants(root):
                if widget.winfo_class() != 'Menu' and widget.winfo_width() < widget.winfo_reqwidth() - 3:
                    raise ValueError('Clipped dialog content')
            if len(labels) == 2:
                ui.actions['cancel'].invoke()
                if ui.accepted or ui.answer:
                    raise ValueError('Cancel accepted an action')
            if 'options' in fields:
                ui.selection.set(fields['options'][-1][0])
            ui.actions['accept'].invoke()
            if ui.accepted == bool(fields.get('waiting')):
                raise ValueError('Incorrect dialog confirmation for ' + name)
            if 'key' in fields and ui.answer != 'synthetic-only':
                raise ValueError('Wrong key result')
            if 'options' in fields and ui.answer != fields['options'][-1][0]:
                raise ValueError('Wrong selection')
        finally:
            root.destroy()


def dialogs(out, helper=None):
    """Run only on a disposable desktop. These processes have no action handlers."""
    from ai_router import key_dialog
    owner = key_dialog.owner()
    if not (tool := owner.tool()):
        raise RuntimeError('Missing native dialog tool')
    question, labels = load('desktop_channel').question('beta')
    commands = {
        'channel': owner.notice_argv(question, sys.platform, True, labels, tool),
        'key': key_dialog.argv(tool, sys.platform),
        'restart': owner.notice_argv('Restart Codex to finish the update?\n\nFinish active tasks first.',
                                     sys.platform, True, ('Restart Codex', 'Later'), tool),
        'switch': owner.notice_argv('Switch and restart Claude?\n\nCowork tasks stay in their original profile.',
                                    sys.platform, True, ('Switch and restart', 'Cancel'), tool),
    }
    for name, action in [('router-restart', 'router.restart'), ('quit', 'menu.quit')]:
        question, labels = load('desktop_service').question(action, ('codex', 'claude-desktop'))
        commands[name] = owner.notice_argv(question, sys.platform, True, labels, tool)

    def grab():
        background.update()  # Process focus and paint events while the native dialog opens.
        return ImageGrab.grab(xdisplay='' if sys.platform.startswith('linux') else None).convert('RGB')

    with ExitStack() as stack:
        background = tk.Tk()
        stack.callback(background.destroy)
        background.overrideredirect(True)
        background.configure(bg='#436888')
        background.geometry('%dx%d+0+0' % (background.winfo_screenwidth(), background.winfo_screenheight()))
        if helper:
            if sys.platform == 'linux':
                watcher = stack.enter_context(subprocess.Popen(
                    ['/usr/bin/python3', ROOT / 'tools/desktop_linux_host.py'], stdout=subprocess.PIPE))
                stack.callback(watcher.kill)
                if watcher.stdout.readline().strip() != b'ready':
                    raise RuntimeError('No GTK tray host')
            commands['tray'] = [helper, owner.ICON]
        for name, argv in commands.items():
            background.lift()
            background.update()
            popup_shot(out, name, argv, grab)


def popup_shot(out, name, argv, grab):
    time.sleep(.6)
    before = grab()
    check_open = name == 'tray' and sys.platform == 'linux'
    with subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE if check_open else subprocess.DEVNULL,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as popup:
        try:
            if name == 'tray':
                facts = sample()
                facts['update'].update(latest_known_version='1.7.1', required_action='update')
                doc = dict(load('desktop_pages').tray(facts), open_menu=True)
                popup.stdin.write((json.dumps(doc) + '\n').encode())
                popup.stdin.flush()
            for attempt in range(12):
                time.sleep(.5)
                if popup.poll() is not None:
                    raise RuntimeError('Dialog exited early / ' + name)
                image = grab()
                # Exclude desktop bars and small variations around shadows.
                margin = {'darwin': round(image.width / 52), 'win32': 48}.get(sys.platform, 0)
                area = (0, margin, image.width, image.height - margin)
                delta = ImageChops.difference(image.crop(area), before.crop(area)).convert('L')
                box = delta.point(lambda p: 255 if p > 24 else 0).getbbox()
                if box and box[2] - box[0] > (150 if name == 'tray' else 200) and box[3] - box[1] > 85 and attempt >= 3:
                    shot = image.crop(area).crop(box)
                    if shot.width > image.width * .85 or shot.height > image.height * .85:
                        raise ValueError('Cannot isolate dialog / ' + name)
                    shot.save(out / ('tray.png' if name == 'tray' else 'dialog-' + name + '.png'))
                    break
            else:
                raise ValueError(f'No visible dialog / {name} (last change bounds {box})')
        finally:
            popup.kill()
        if check_open and sum(json.loads(line).get('action') == 'app.overview' for line in popup.stdout) != 2:
            raise ValueError('Expected one open command for each of the two tray activations')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--dialogs', action='store_true', help='Only on a disposable desktop with no user data')
    parser.add_argument('--helper', type=Path)
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    for dark in (False, True):
        exercise(out, dark)
        prompts(out, dark)
    if args.dialogs:
        dialogs(out, args.helper)
    tiles = ''.join(f'<figure><figcaption>{escape(p.stem)}</figcaption><img alt="{escape(p.stem)}" '
                    f'src="{escape(p.name)}"></figure>' for p in sorted(out.glob('*.png')))
    (out / 'index.html').write_text('<!doctype html><meta charset=utf-8><title>Softcom Router</title>'
        '<style>body{font:16px system-ui;background:#eee}img{max-width:100%}figure{margin:24px auto;'
        'max-width:980px}figcaption{padding:12px 0;font-weight:bold}</style>'
        f'<h1>Softcom Router · {sys.platform}</h1>{tiles}', encoding='utf-8')

if __name__ == '__main__':
    main()
