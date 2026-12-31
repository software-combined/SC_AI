"""Sample states and questions for the optional Worlds service."""
from desktop_preview import load, sample_code


def exercise(ui, facts, sent, shot):
    """Each state offers only what can work in it."""
    worlds = dict(server='worlds.example', project='sample-project', devices=2)
    states = dict(absent={'install'}, setup={'setup', 'remove'}, off={'enable', 'setup', 'remove'},
                  connected={'pair', 'devices', 'disable', 'setup', 'remove'},
                  waiting={'devices', 'disable', 'setup', 'remove'},
                  refused={'devices', 'disable', 'setup', 'remove'}, offline={'disable', 'setup', 'remove'})
    ui.show('Services')
    for state, expected in states.items():
        facts['worlds'] = dict(worlds, state=state, update=state == 'connected')
        facts['detected'].update(codex_cli=True, claude_cli=state != 'off')
        shot('worlds-' + state)
        offered = {name.split('.')[1] for name in ui.actions if name.startswith('worlds.')}
        if offered != expected | ({'update'} if state == 'connected' else set()):
            raise ValueError('Wrong Worlds controls when ' + state)
    ui.actions['worlds.disable'].invoke()
    if sent[-1] != 'worlds.disable':
        raise ValueError('Wrong Worlds action')


def _typed(fields):
    return 'entry' in fields and not fields.get('sample')


def fill(ui, fields):
    if _typed(fields):
        masked = bool(ui.entry['show'])
        if not ui.actions['accept'].instate(['disabled']) or masked != bool(fields.get('masked')):
            raise ValueError('Empty answer accepted, or a token shown')
        ui.entry.insert(0, 'synthetic-only')
    if 'toggle' in fields:
        if ui.flag.get():
            raise ValueError('An optional extra must start switched off')
        ui.switch.invoke()


def check(ui, fields):
    if _typed(fields) and ui.answer != 'synthetic-only' or 'toggle' in fields and ui.answer is not True:
        raise ValueError('Wrong answer')


def examples():
    worlds = load('worlds_service')
    yield 'worlds-offer', worlds.OFFER, ('Continue',), dict(toggle='Also install Worlds')
    yield 'worlds-install', worlds.INSTALL, ('Install', 'Cancel'), {}
    yield 'worlds-enable', worlds.consent('worlds.example'), ('Turn on', 'Cancel'), {}
    yield 'worlds-server', worlds.SERVER, ('Continue', 'Cancel'), dict(entry='Server address')
    yield 'worlds-token', worlds.TOKEN, ('Continue', 'Cancel'), dict(entry='Access token', masked=True)
    yield 'worlds-folder', worlds.FOLDER, ('Choose folder', 'Cancel'), {}
    yield 'worlds-pair', worlds.PAIR, ('Done',), dict(
        code=sample_code(), entry='Link', value='https://worlds.example/#pair=sample', sample=True)
