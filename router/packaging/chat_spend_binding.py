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
