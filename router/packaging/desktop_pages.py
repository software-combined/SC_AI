"""Desktop content and navigation. All mutations stay with desktop_control."""
from native_payload import load

PAGES = ('Harnesses', 'Providers', 'Services', 'Settings', 'Support', 'About')


def options(client):
    """Choose an explicit target. Never re-select the toggle to change sign-in."""
    if not client.get('selected'):
        return []
    selected = client['selected']
    if client['id'] == 'claude':
        rows = [('subscription', 'Claude subscription', 'Use your existing Claude plan.'),
                ('openrouter', 'OpenRouter', 'Cowork tasks stay in their original profile.')]
    else:
        if selected == 'openrouter':
            selected = ('openrouter_fallback' if client['sign_in_status'] == 'ChatGPT sign-in not used'
                        else 'signed_in')
        rows = [('subscription', 'ChatGPT subscription + external models',
                 'Use your plan for ChatGPT models. External providers bill only for their own models.'),
                ('signed_in', 'External models only · stay signed in',
                 'All requests use external providers. Keep ChatGPT chats and projects. '
                 'ChatGPT limits can still block sending.'),
                ('openrouter_fallback', 'External models only · no ChatGPT sign-in',
                 'All requests use external providers. Projects and settings may be hidden. '
                 'New chats stay separate.')]
    if not any(c['id'] == 'subscription' and c['enabled'] for c in client['choices']):
        rows = [row for row in rows if row[0] == selected]
    return [(client['id'] + '.' + key, label, note, key == selected) for key, label, note in rows]


def paused(facts):
    return facts.get('service_state') in ('stopped', 'interrupted')


def update_state(facts, checked_update):
    """The tray and About must always offer the same verified release and action."""
    model = load('desktop_model')
    latest, available, verified = model.release_status(facts, checked_update)
    update = facts.get('update', {})
    repair = (update.get('required_action') == 'repair' or facts.get('menu_delivery') == 'failed'
              or 'failed' in update.get('component_repairs', {}).values() or bool(verified and verified.get('repair')))
    if paused(facts) or repair or not any(model._version(facts.get('version'))):
        available = None
    return latest, available, verified, repair


def tray(facts, busy=None, checked_update=None):
    item = load('desktop_model').item
    status = busy or facts.get('status', 'Checking setup…')
    if facts.get('preview'):
        status = 'Preview · ' + status
    rows = [item('Softcom AI — ' + status, enabled=False), item('Open Softcom AI', 'app.overview')]
    if facts.get('key_status') in ('needed', 'attention'):
        rows.append(item('Manage providers', 'app.access'))
    _, available, _, _ = update_state(facts, checked_update)
    if available:
        rows.append(item('Update to version ' + available, 'updates.install', enabled=not busy))
    rows.extend([item('About', 'app.updates'), item(''),
                 item('Start', 'router.start', enabled=not busy) if paused(facts) else
                 item('Restart', 'router.restart', enabled=not busy),
                 item('Quit', 'menu.quit', enabled=not busy)])
    return dict(schema=1, status=status, running=facts.get('service_state') == 'running', menu=rows)


def harnesses(ui, facts):
    clients = {c['id']: c for c in facts.get('clients', [])}
    detected = facts.get('detected', {})
    if facts.get('checked_harnesses') and not ui.busy:
        results = ['Checked at ' + facts['checked_harnesses']]
        for name, label in (('codex', 'Codex'), ('claude', 'Claude desktop')):
            found = detected.get(name)
            results.append(label + (' found' if found else ' not found' if found is False else ' not verified'))
        ui.text(ui.body, '  ·  '.join(results), 10, muted=True)
    if paused(facts):
        ui.row('Routing unavailable', 'Start the service to use these connections.', 'Settings', 'app.settings')
    elif facts.get('status') in ('Needs attention', 'Router is not running', 'Status unknown'):
        ui.row('Check your installation', 'Showing last known settings.', 'Support', 'app.support')
    for name, label in (('codex', 'Codex'), ('claude', 'Claude')):
        client = clients.get(name)
        desktop = detected.get(name)
        cli = detected.get(name + '_cli')
        choices = options(client) if client else []
        current = next((r[1] for r in choices if r[-1]), None)
        if desktop is None or (not desktop and client):
            status, detail = 'Couldn’t verify', 'Check the desktop installation, then choose Check again.'
        elif not desktop and cli:
            status, detail = 'Desktop not found', 'Only the command-line tool was found.'
        elif not desktop:
            status, detail = 'Not detected', 'If ' + label + ' is already installed, choose Check again.'
        elif not client:
            status, detail = 'Not connected', 'Connect to use Softcom AI with ' + label + '.'
        elif not current:
            status, detail = 'Needs attention', 'Check the saved connection in Support.'
        else:
            status, detail = 'Enabled', current
        panel = ui.panel()
        heading = ui.group(panel, gap=0)
        badge = panel if ui.narrow else ui.group_right(heading)
        ui.harness_title(heading, name, label)
        ui.text(badge, '●  ' + status, 10, bold=True, wrap=False,
                color=ui.good if status == 'Enabled' else ui.accent if status == 'Not connected' else ui.muted)
        ui.text(panel, detail, muted=True)
        if name == 'claude' and (cli or facts.get('terminal')):
            terminal = ('Not detected' if not cli else 'Enabled · Choose models with /model'
                        if facts.get('terminal') else 'Not enabled')
            ui.text(panel, 'Claude Code  ·  ' + terminal, 10, muted=True)
        if name == 'codex' and cli and not desktop:
            state = 'Enabled · ' + current if current else 'Needs attention' if client else 'Not enabled'
            ui.text(panel, 'Codex CLI  ·  ' + state, 10, muted=True)
        if paused(facts):
            continue
        terminal_enabled = client if name == 'codex' else facts.get('terminal')
        if client or terminal_enabled:
            controls = ui.group(panel, gap=3)
            if desktop and current:
                ui.button(controls, 'Open ' + label, name + '.open', primary=True)
                if len(choices) > 1:
                    ui.button(controls, 'Change connection', 'app.' + name)
            ui.button(controls, 'Models', 'app.models_' + name)
            ui.button(controls, 'Remove connection', name + '.disconnect')
            ui.wrap(controls, 1)
        if (desktop and not client) or (cli and not terminal_enabled):
            actions = ui.group(panel, gap=3)
            ui.button(actions, 'Connect ' + label, name + '.connect', primary=True)
            if not (client or terminal_enabled):
                ui.button(actions, 'Models', 'app.models_' + name)


def providers(ui, facts, adding):
    inventory = facts.get('providers', [])
    saved = [p for p in inventory if p['state'] in ('saved', 'attention')]
    available = [p for p in inventory if p['state'] == 'needed']
    if adding:
        ui.text(ui.body, 'Choose a provider to set up its key.', muted=True)
        for p in available:
            note = ('Use the key for your configured AWS region. The first request checks it.'
                    if p['regional'] else 'Use Microsoft work sign-in or enter your OpenRouter API key.'
                    if p['action'] == 'setup.key'
                    else 'Use your own key with organisation approval.')
            ui.row(p['label'], note, 'Set up', p['action'])
        if not available:
            ui.text(ui.body, 'No more providers available.')
        ui.button(ui.group(ui.body), 'Back to providers', 'app.access')
        return
    ui.text(ui.body, 'API keys', 14, bold=True)
    if facts.get('key_status') == 'needed':
        ui.text(ui.body, 'Choose Add provider to set up your OpenRouter key.', muted=True)
    if not saved:
        ui.text(ui.body, 'No providers connected yet.' if available else 'Provider status unavailable.', muted=True)
    for p in saved:
        ok = p['state'] == 'saved'
        ui.row(p['label'], '•••• •••• ••••    Key saved' if ok else 'Key needs attention',
               'Manage key' if p['action'] == 'setup.key' else 'Check setup',
               p['action'] if p['action'] == 'setup.key' else 'setup.status')
    if available:
        ui.button(ui.group(ui.body), '+  Add provider', 'app.add', True)
    ui.text(ui.body, 'Saved keys are masked. Providers bill separately from your subscriptions.', 10, muted=True)


WORLDS = {
    'absent': ('Not installed', 'Worlds is a small 3D office that you open on your phone. Your Codex and Claude '
               'agents are characters in it. Pick one, give it a job and watch it work. It asks you when '
               'it needs a decision.\nThe work itself happens on this computer.'),
    'setup': ('Not set up', 'Next, connect Worlds to your server and choose the folder your agents work in.'),
    'off': ('Off', 'No agents are running. Turn Worlds on, then pair your phone.'),
    'connected': ('On', 'Connected to {server}'),
    'waiting': ('Connecting', 'Trying to reach {server}. Agents keep working.'),
    'refused': ('Needs attention', '{server} refused this computer. Change the set-up and enter its access token.'),
    'offline': ('Needs attention', 'Worlds is on but not answering. Turn it off and on again.'),
}


def _next_step(devices, detected):
    """What a person does once Worlds is on. Their first guess is to open Codex or Claude, which shows nothing."""
    if not devices:
        return 'Next: pair your phone', 'Choose Pair a device and scan the code with your phone’s camera.'
    names = [name for name, program in (('Mira (Codex)', 'codex_cli'), ('Theo (Claude)', 'claude_cli'))
             if detected.get(program) is not False]
    if not names:
        return None
    return 'Give an agent a job', (
        'Open Worlds on your phone, tap ' + ' or '.join(names) + ' and say what you need. '
        'You don’t start a chat in Codex or Claude, and the work shows in Worlds, not in those apps.')


def services(ui, facts):
    worlds = facts.get('worlds', {})
    state = worlds.get('state', 'absent')
    status, detail = WORLDS[state]
    panel = ui.panel()
    heading = ui.group(panel, gap=0)
    badge = panel if ui.narrow else ui.group_right(heading)
    ui.text(heading, 'Worlds', 15, bold=True)
    ui.text(badge, '●  ' + status, 10, bold=True, wrap=False,
            color=ui.good if status == 'On' else ui.accent if status in ('Needs attention', 'Not set up') else ui.muted)
    ui.text(panel, detail.format(**worlds), muted=True)
    if state == 'absent':
        ui.button(ui.group(panel, gap=3), 'Install', 'worlds.install', True)
        return
    on = state not in ('setup', 'off')
    if worlds.get('project'):
        devices = worlds.get('devices', 0)
        paired = '  ·  %s paired' % ('1 device' if devices == 1 else '%d devices' % devices) if on else ''
        ui.text(panel, 'Agents start in  ·  ' + worlds['project'] + paired, 10, muted=True)
    detected = facts.get('detected', {})
    missing = [label for name, label in (('codex', 'Codex'), ('claude', 'Claude Code'))
               if detected.get(name + '_cli') is False]
    controls = ui.group(panel, gap=3)
    if state == 'setup':
        ui.button(controls, 'Set up', 'worlds.setup', True)
    elif on:
        if state == 'connected':  # A new device reaches this computer through the server.
            ui.button(controls, 'Pair a device', 'worlds.pair', True)
        if state != 'offline':
            ui.button(controls, 'Devices', 'worlds.devices')
        ui.button(controls, 'Turn off', 'worlds.disable')
    else:
        ui.button(controls, 'Turn on', 'worlds.enable', True)
    if state != 'setup':
        ui.button(controls, 'Change set-up', 'worlds.setup', state == 'refused')
    ui.button(controls, 'Remove', 'worlds.remove')
    ui.wrap(controls, 2)
    if missing:
        names = ' and '.join(missing)
        ui.row(names + ' not found', 'Worlds runs the command-line version, not the desktop app. Install '
               + names + ' on this computer and sign in, so ' + ('its agent' if len(missing) == 1 else 'the agents')
               + ' can work.')
    step = _next_step(worlds.get('devices', 0), detected) if state == 'connected' else None
    if step:
        ui.row(*step)
    if worlds.get('update'):
        ui.row('Worlds update ready', 'This version of Softcom AI includes a newer Worlds.', 'Update', 'worlds.update')


def about(ui, facts, checked):
    update = facts.get('update', {})
    version = facts.get('version', 'Unknown')
    channel = update.get('channel', 'stable')
    ui.row('Softcom AI', 'Version ' + version + '   ·   Software Combined Group\n'
           'Manage Codex, Claude and Worlds in one place.', 'View on GitHub', 'help.github')
    ui.caption('Software updates')
    latest, available, verified, repair = update_state(facts, checked)
    last = 'Last checked: ' + (verified['at'] if verified else update.get('last_successful_check', 'Unknown'))
    running = facts.get('running_version')
    if update.get('pinned'):
        ui.row('Update channel', 'Managed by a custom update source.')
    else:
        load('desktop_theme').selector(ui, 'Update channel', [('stable', 'Main'), ('beta', 'Beta')],
                                       channel, 'channel.', 'Beta includes early releases.')
    if paused(facts):
        ui.row('Automatic updates paused', 'Start the service to resume updates.', 'Settings', 'app.settings')
        return
    if ui.installing:
        ui.row('Installing the update', ui.installing)
        return  # An offer to update again would only confuse.
    if update.get('retry_pending'):
        ui.row('Softcom AI has not updated yet', '%s You still have version %s, and it keeps working.\n'
               'It tries again by itself within 4 hours.   ·   %s' % (
                   update.get('problem') or 'The last update did not finish.', version, last),
               'Check now', 'updates.review')
    else:
        ui.row('Automatic checks every 4 hours', last, 'Check now', 'updates.review')
    if repair:
        ui.row('Setup needs attention', 'Open Support to repair your installation.', 'Support', 'app.support')
    elif available:
        ui.row('Version ' + available + ' available', 'Your current version is ' + version + '.',
               'Update', 'updates.install', True)
    elif running and running not in ('Unknown', version) and version != 'Unknown':
        ui.row('Restart to finish updating', 'Start version ' + version + '.', 'Restart', 'router.restart')
    elif latest != 'Unknown' and load('desktop_model')._version(latest) < load('desktop_model')._version(version):
        ui.text(ui.body, 'Your installed version is newer. It will stay installed until the next update.', muted=True)
    elif latest == version and version != 'Unknown' and not update.get('retry_pending'):
        ui.text(ui.body, 'You’re up to date.', color=ui.good)


def render(ui, facts, page, checked):
    if page == 'Harnesses':
        harnesses(ui, facts)
    elif page in ('Codex models', 'Claude models'):
        load('desktop_picker').render(ui, facts, 'codex' if page == 'Codex models' else 'claude')
    elif page in ('Providers', 'add'):
        providers(ui, facts, page == 'add')
    elif page == 'Services':
        services(ui, facts)
    elif page == 'About':
        about(ui, facts, checked)
    elif page == 'Settings':
        load('desktop_theme').selector(ui, 'Appearance', [('system', 'System'), ('light', 'Light'),
                                                          ('dark', 'Dark')], ui.appearance, 'appearance.')
        state = facts.get('service_state')
        if state == 'running':
            panel = ui.panel()
            buttons = ui.group_right(panel) if not ui.narrow else ui.group(panel)
            ui.button(buttons, 'Restart', 'router.restart')
            ui.button(buttons, 'Stop', 'router.stop')
            ui.text(panel, 'Background service', 12, bold=True)
            ui.text(panel, 'Routing continues when you quit the app.', 10, muted=True)
        elif state in ('stopped', 'interrupted', 'offline'):
            detail = {'stopped': 'Stopped  ·  Automatic updates paused.', 'offline': 'Not running.',
                      'interrupted': 'Status uncertain. Start to restore routing and updates.'}
            ui.row('Background service', detail[state], 'Start', 'router.start', True)
        else:
            ui.row('Background service', 'Status unknown. Check setup in Support.', 'Support', 'app.support')
        ui.toggle('Animate honeycomb', ui.animate, 'motion.toggle')
        ui.toggle('Show the menu at sign-in', facts.get('autostart', False), 'startup.toggle')
        ui.text(ui.body, 'Open the app from the menu bar or system tray.', 10, muted=True)
        ui.row('Remove Softcom AI', 'Restore harness settings. Saved keys stay on this computer.',
               'Remove', 'setup.remove')
    elif page == 'Support':
        ui.row('Check setup', 'Review your installation and harnesses.', 'Check setup', 'setup.status')
        ui.row('Repair', 'Restore harness connections and the service. This may update Softcom AI.',
               'Repair', 'setup.resume')
        ui.row('Troubleshooting', 'Open the support guide.', 'Open guide', 'help.guide')
        ui.row('Support bundle', 'Save redacted diagnostics and open their folder.', 'Create bundle', 'help.support')
    else:
        client = next((c for c in facts['clients'] if c['id'] == page), None)
        if client and facts.get('detected', {}).get(page) and len(options(client)) > 1:
            ui.connection(client['label'], options(client))
        else:
            ui.text(ui.body, 'Connection unavailable. Check setup in Support.')
