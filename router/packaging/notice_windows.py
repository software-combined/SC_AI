"""Windows restart notices: presentation and verified restart are separate facts."""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_payload import load, metadata

FAILED = ('Codex could not restart automatically. Finish active work, then quit and reopen '
          'Codex yourself and start a new chat. Your key and saved chats are unchanged.')
RESTART = ('Restart Codex to load Softcom Router?\n\n'
           'Finish active work before restarting Codex. You can also restart it yourself later.')
LABELS = ('Restart Codex', 'Later')


def present(home, message, labels=('OK',)):
    answer = load('desktop_prompt').show(home, message, labels, require_answer=True)
    if answer is None:
        return load('windows_dialog').show(message, home, len(labels) > 1, labels=labels)
    return answer


def command(home):
    """Use retained code and Python: the updater's extraction is disposable."""
    resources = load('native_resources').current(home)
    doc = metadata(resources)
    worker = resources / 'router/packaging/notice_windows.py'
    if not worker.is_file():
        raise OSError('The restart notice is unavailable')
    return [str(resources / 'runtime' / doc['runtime_exec']), str(worker), '--home', str(home)]


def pending(home):
    path = Path(home) / 'update-notice.json'
    raw = path.read_bytes()
    doc = json.loads(raw)
    if not isinstance(doc, dict) or not isinstance(doc.get('version'), str) or not doc['version']:
        return path, raw, None
    text = load('notice_text')
    if doc.get('completion_selected'):  # Recorded by older setup, which showed its own offer.
        return path, raw, None
    if doc.get('shown'):
        if doc.get('names'):
            text.acknowledge(home, doc['names'])
        return path, raw, None
    state = load('service')._state
    if state.setup_pending(state.read(state.path(home))):
        # A paused key step can outlive the setup window.
        return path, raw, None
    names = doc.get('names')
    if not isinstance(names, list):
        names = text.pending_names(home)
    doc['names'] = [name for name in names if isinstance(name, str) and name]
    return path, raw, doc if (doc['names'] or doc.get('attachment')
                              or doc.get('client_change')) else None


def offer(home, spawn):
    """A worker takes the dialog lock and records presentation only after an answer."""
    try:
        if pending(home)[2] is None:
            return False
        spawn(command(home))
        return True
    except (OSError, ValueError):
        return False


def save(atomic, path, doc, raw):
    updated = (json.dumps(doc, indent=2) + '\n').encode('utf-8')
    atomic.replace_bytes(path, updated, expected=raw)
    return updated


def codex_open():
    """Only a verified desktop window counts. A tray process or CLI is insufficient."""
    try:
        codex = load('windows_codex')
        return codex.visible(codex.identity())
    except (OSError, ValueError, RuntimeError):
        return None


def show(home):
    if os.environ.get('ROUTER_NO_NOTICE') == '1':
        return False
    home = Path(home)
    with load('service').install_lock(home, '.update-notice.lock') as held:
        if not held:
            return False
        path, raw, doc = pending(home)
        if doc is None:
            return False
        text, atomic = load('notice_text'), load('atomic_write')
        clients = text.clients(doc.get('clients'))
        targets_codex = clients in ('codex', 'both')
        opened = codex_open() if targets_codex else False
        restart = opened is True
        has_restart_reason = bool(doc.get('attachment') or doc.get('client_change'))
        if targets_codex and not restart:
            if not doc['names']:
                doc.update(shown=True, restart_pending=False, freshness='unknown',
                           restart_result='unknown' if opened is None else 'not_open')
                save(atomic, path, doc, raw)
                return False
            message = 'New models in Softcom Router\n\n' + '\n'.join(doc['names'])
            if clients == 'both':
                message += '\n\nRestart Claude Code to use them.'
        elif restart and has_restart_reason:
            message = RESTART
            if doc['names']:
                message += '\n\nNew models:\n' + '\n'.join(doc['names'])
        else:
            message = text.message(doc['version'], clients, doc['names'])
            if restart:
                message += '\n\nFinish active work before restarting Codex.'
        answer = present(home, message, LABELS if restart else ('OK',))
        doc.update(shown=True, restart_pending=restart,
                   restart_result=('pending' if answer else 'later') if restart else 'not_required')
        try:
            raw = save(atomic, path, doc, raw)
        except atomic.ConcurrentChange:
            present(home, 'Softcom Router changed while this notice was open. '
                    'Choose Check setup in Softcom Router.' + (
                        ' Finish active work, then quit and reopen Codex yourself.' if restart else ''))
            return True
        if doc['names']:
            text.acknowledge(home, doc['names'])
        if not restart or not answer:
            return True
        opened = codex_open()
        if not opened:
            doc.update(restart_pending=False, restart_result='unknown' if opened is None else 'not_open')
            save(atomic, path, doc, raw)
            return True
        platform = load('claude_desktop_platform')
        app = platform.App('com.openai.codex', ())
        try:
            with load('native_dialog').Progress(
                    'Restarting Codex. This may take a minute.\n\n'
                    'OK only hides this message; the restart will continue.', button='OK', home=home):
                identity = platform.app_identity('win32', app=app)
                if not platform.request_stop('win32', app=app, identity=identity):
                    raise OSError('Codex is still running')
                platform.open_app('win32', app=app, identity=identity)
        except Exception as exc:
            doc['restart_result'] = 'failed'
            load('update_reconcile').log(home, 'restart_notice', 'failed', error=type(exc).__name__)
            try:
                save(atomic, path, doc, raw)
            finally:
                present(home, FAILED)
        else:
            doc.update(restart_pending=False, restart_result='done')
            save(atomic, path, doc, raw)
        return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        show(args.home)
    except (OSError, ValueError, RuntimeError) as exc:
        load('update_reconcile').log(args.home, 'restart_notice', 'unconfirmed', error=type(exc).__name__)
    return 0


if __name__ == '__main__':
    sys.exit(main())
