"""Read chat spend over the local Codex MCP transport."""
import json
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URI = 'ui://scg-chat-spend/panel.html'
VERSION = '0.1.3'
PROTOCOLS = {'2025-06-18', '2025-11-25'}
CHAT = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
TOOL = {
    'name': 'open_chat_spend',
    'title': 'Chat spend',
    'description': 'Show tracked spend for this local chat.',
    'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
    'annotations': {'readOnlyHint': True, 'destructiveHint': False, 'openWorldHint': False},
    '_meta': {'ui': {'resourceUri': URI, 'visibility': ['app']},
              'openai/ui': {'entrypoints': [{'type': 'thread'}]}},
}
REFRESH = {
    **TOOL, 'name': 'refresh_chat_spend',
    '_meta': {'ui': {'resourceUri': URI, 'visibility': ['app']}},
}
RESOURCE = {'uri': URI, 'name': 'Chat spend', 'mimeType': 'text/html;profile=mcp-app'}


@contextmanager
def _module_path(release):
    sys.path.insert(0, str(release))
    try:
        yield
    finally:
        sys.path.pop(0)


def router_reader(home):
    """Load the snapshot reader from the active owner-local Router installation."""
    pointer = home / 'current'
    release_root = home.resolve(strict=True) / 'releases'
    if pointer.is_symlink():
        release = pointer.resolve(strict=True)
    else:
        version = pointer.read_text(encoding='utf-8').strip()
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+){2,3}', version):
            raise ValueError('Invalid Router version')
        release = (release_root / version).resolve(strict=True)
    if release.parent != release_root or not (release / 'ai_router/thread_spend.py').is_file():
        raise ValueError('Chat spend requires a compatible Router release')
    with _module_path(release):
        from ai_router import winacl
        winacl.require_owner_only(home)
        from ai_router.thread_spend import read_snapshot
        if (release / 'ai_router/codex_spend_history.py').is_file():
            from ai_router.codex_spend_history import History
            return partial(read_snapshot, history=History())
    return read_snapshot


def reader_for(home):
    """Attempt to open the reader on use so repair remains possible without a restart."""
    reader = None

    def snapshot(chat):
        nonlocal reader
        if reader is None:
            reader = router_reader(home)
        return reader(home, chat)

    return snapshot


def chat_scope(metadata):
    if not isinstance(metadata, dict):
        return None
    camel = metadata.get('threadId')
    snake = metadata.get('thread_id')
    if camel is not None and snake is not None and camel != snake:
        return None
    chat = camel if camel is not None else snake
    return chat if isinstance(chat, str) and CHAT.fullmatch(chat) else None


def app_result(params, read):
    chat = chat_scope(params.get('_meta'))
    if chat is None:
        data = {'status': 'unavailable'}
    else:
        try:
            snapshot = read(chat)
            if snapshot['thread_id'] != chat:
                raise ValueError('Mismatched chat')
            data = {'status': 'ok', 'snapshot': snapshot}
        except (OSError, sqlite3.Error, ImportError, ValueError, ArithmeticError, KeyError):
            data = {'status': 'read_failed'}
    return {'content': [], '_meta': {'chatSpend': data}}


def app_html():
    markup = (ROOT / 'panel.html').read_text(encoding='utf-8')
    script = (ROOT / 'panel.mjs').read_text(encoding='utf-8')
    script += '\nconnect(window, document, makeView(document));'
    return markup.replace('<!-- panel-script -->', '<script type="module">\n' + script + '\n</script>')


def reply(message, read):
    if not isinstance(message, dict) or message.get('id') is None:
        return None
    params = message.get('params', {})
    method = message.get('method')
    response = {'jsonrpc': '2.0', 'id': message['id']}
    if not isinstance(params, dict):
        return {**response, 'error': {'code': -32602, 'message': 'Invalid params'}}
    if method == 'initialize':
        protocol = params.get('protocolVersion')
        if not isinstance(protocol, str) or protocol not in PROTOCOLS:
            protocol = '2025-11-25'
        result = {'protocolVersion': protocol, 'capabilities': {'tools': {}, 'resources': {}},
                  'serverInfo': {'name': 'scg-chat-spend', 'version': VERSION}}
    elif method == 'ping':
        result = {}
    elif method == 'tools/list':
        result = {'tools': [TOOL, REFRESH]}
    elif method == 'resources/list':
        result = {'resources': [RESOURCE]}
    elif method == 'resources/templates/list':
        result = {'resourceTemplates': []}
    elif method == 'resources/read' and params.get('uri') == URI:
        result = {'contents': [{**RESOURCE, 'text': app_html()}]}
    elif method == 'tools/call' and params.get('name') in (TOOL['name'], REFRESH['name']):
        if params.get('arguments', {}) != {}:
            return {**response, 'error': {'code': -32602, 'message': 'This tool takes no arguments'}}
        result = app_result(params, read)
    else:
        return {**response, 'error': {'code': -32601, 'message': 'Method or resource unavailable'}}
    return {**response, 'result': result}


def serve(incoming, outgoing, read):
    for line in incoming:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        result = reply(message, read)
        if result is not None:
            print(json.dumps(result), file=outgoing, flush=True)


def main():
    home = Path(os.environ.get('ROUTER_HOME', Path.home() / '.codex' / 'mixed-model-router'))
    serve(sys.stdin, sys.stdout, reader_for(home))


if __name__ == '__main__':
    main()
