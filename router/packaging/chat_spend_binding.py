"""Bind the bundled Chat spend server to this Router installation."""
import json
from pathlib import Path


def bind(staging, router_home, python):
    config = staging / 'codex-mcp.json'
    doc = json.loads(config.read_text(encoding='utf-8'))
    server = doc['mcpServers']['scg_chat_spend']
    if not isinstance(python, (str, Path)) or not str(python).strip():
        raise ValueError('Chat spend needs an absolute existing Python interpreter')
    runtime = Path(python)
    if runtime.name.casefold() == 'pythonw.exe':
        runtime = runtime.with_name('python.exe')
    if not runtime.is_absolute() or not runtime.is_file():
        raise ValueError('Chat spend needs an absolute existing Python interpreter')
    server['command'] = str(runtime)
    server['env'] = {'ROUTER_HOME': str(Path(router_home).absolute())}
    config.write_text(json.dumps(doc, indent=2) + '\n', encoding='utf-8')


def refresh_cached(source, cache):
    """Replace only the generated runtime command without removing a live MCP server."""
    import atomic_write

    target = cache / 'codex-mcp.json'
    try:
        if target.resolve() != target.absolute() or not target.is_file():
            return False
        before = target.read_bytes()
        after = (source / target.name).read_bytes()
        old, new = json.loads(before), json.loads(after)
        previous = old['mcpServers']['scg_chat_spend']
        command = new['mcpServers']['scg_chat_spend']['command']
        if not isinstance(previous['command'], str) or not Path(command).is_absolute() or not Path(command).is_file():
            return False
        previous['command'] = command
        if old != new:
            return False
        atomic_write.replace_bytes(target, after, expected=before, stale_tmp='refuse')
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False
