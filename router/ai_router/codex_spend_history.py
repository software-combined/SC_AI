"""Read the usage and parent metadata retained by local Codex sessions."""
import json
import os
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from .request_evidence import EFFORTS, identifier, thread_id

MAX_LINE = 2 * 1024 * 1024
MAX_FILES = 4000
MAX_FILE_BYTES = 128 * 1024 * 1024
GENERATION = re.compile(r'gen-[A-Za-z0-9_-]{1,124}')
_OPENAI_RESPONSE = re.compile(r'resp_[A-Za-z0-9_-]{1,123}')


def obj(value):
    return value if isinstance(value, dict) else {}


def _json(line):
    try:
        return obj(json.loads(line))
    except (ValueError, RecursionError):
        return {}


def _records(stream):
    while line := stream.readline(MAX_LINE + 1):
        if len(line) > MAX_LINE:
            while line and not line.endswith(b'\n'):
                line = stream.readline(MAX_LINE + 1)
            continue
        if any(marker in line for marker in (b'"token_usage_record"', b'"turn_context"', b'"token_count"')):
            yield _json(line)


@dataclass(frozen=True)
class Response:
    chat: str
    id: str
    model: str | None
    effort: str | None
    usage: dict
    provider: str | None


def _read(path, chat, metadata):
    contexts, records = {}, []
    provider = identifier(metadata.get('model_provider'))
    last_total = None
    with path.open('rb') as stream:
        if _metadata(stream).get('id') != chat:
            return (), None
        for row in _records(stream):
            kind = row.get('type')
            payload = obj(row.get('payload'))
            turn = identifier(payload.get('turn_id'))
            if kind == 'turn_context' and turn:
                effort = identifier(payload.get('effort'))
                contexts[turn] = identifier(payload.get('model')), effort if effort in EFFORTS else None
            elif kind == 'token_usage_record' and payload.get('thread_id') == chat:
                rid = identifier(payload.get('response_id'))
                model, effort = contexts.get(turn, (None, None))
                if rid and (GENERATION.fullmatch(rid) or _OPENAI_RESPONSE.fullmatch(rid)):
                    usage = obj(payload.get('usage'))
                    counts = {key: usage[key] for key in ('input_tokens', 'output_tokens',
                              'cached_input_tokens', 'cache_write_input_tokens') if type(usage.get(key)) is int}
                    records.append(Response(chat, rid, model, effort, counts, provider))
            elif kind == 'event_msg' and payload.get('type') == 'token_count':
                total = obj(obj(payload.get('info')).get('total_token_usage')).get('total_tokens')
                if type(total) is int and total >= 0:
                    last_total = total
    return tuple(records), last_total


def _metadata(stream):
    row = _json(stream.readline(MAX_LINE + 1))
    return obj(row.get('payload')) if row.get('type') == 'session_meta' else {}


def _roots(home):
    for name in ('sessions', 'archived_sessions'):
        path = home / name
        if path.is_dir() and not path.is_symlink() and not path.is_junction():
            yield path


def _files(home):
    """Read only the normal Codex session trees, never paths supplied by chat metadata."""
    for root in _roots(home):
        for location, dirs, names in os.walk(root):
            base = Path(location)
            dirs[:] = [name for name in dirs if not (base / name).is_junction()]
            for name in sorted(names):
                path = base / name
                if (name.startswith('rollout-') and path.suffix == '.jsonl'
                        and not path.is_symlink() and not path.is_junction()):
                    yield path


def _index(home, parents):
    totals = {}
    path = home / 'state_5.sqlite'
    if not path.is_file() or path.is_symlink() or path.is_junction():
        return totals
    try:
        with closing(sqlite3.connect(path.absolute().as_uri() + '?mode=ro', uri=True, timeout=.2)) as db:
            for chat, tokens in db.execute('SELECT id, tokens_used FROM threads'):
                if thread_id(chat) and type(tokens) is int and tokens > 0:
                    totals[chat] = tokens
            for parent, child in db.execute('SELECT parent_thread_id, child_thread_id FROM thread_spawn_edges'):
                if thread_id(parent) and thread_id(child) and parent != child:
                    parents[child].add(parent)
    except sqlite3.Error:
        pass
    return totals


class History:
    """Cache parsed, content-free records while the local MCP process is alive."""

    def __init__(self, home=None):
        self.home = Path(home if home is not None else os.environ.get('CODEX_HOME') or Path.home() / '.codex')
        self.cache = {}

    def read(self, root=None, linked=()):
        parents = defaultdict(set)
        totals = _index(self.home, parents)
        entries = []
        for n, path in enumerate(_files(self.home)):
            if n >= MAX_FILES:
                break
            try:
                stat = path.stat()
                if stat.st_size > MAX_FILE_BYTES:
                    continue
                with path.open('rb') as stream:
                    metadata = _metadata(stream)
            except OSError:
                continue
            chat = thread_id(metadata.get('id'))
            if chat is None or not path.stem.endswith(chat):
                continue
            parent = thread_id(metadata.get('parent_thread_id'))
            if parent and parent != chat:
                parents[chat].add(parent)
            entries.append((path, (stat.st_size, stat.st_mtime_ns), chat, metadata))
        selected = self._selected(root, linked, parents)
        responses, conflicts, new_cache = {}, set(), {}
        for path, stamp, chat, metadata in entries:
            if root is not None and chat not in selected:
                continue
            try:
                cached = self.cache.get(path)
                if not cached or cached[0] != stamp:
                    cached = (stamp, _read(path, chat, metadata))
            except OSError:
                continue
            new_cache[path] = cached
            records, total = cached[1]
            if total:
                totals[chat] = max(total, totals.get(chat, 0))
            for record in records:
                previous = responses.setdefault(record.id, record)
                if previous != record:
                    conflicts.add(record.id)
        self.cache = new_cache
        return ([row for rid, row in responses.items() if rid not in conflicts],
                {chat: n for chat, n in totals.items() if chat in selected or root is None})

    @staticmethod
    def _selected(root, linked, parents):
        if root is None:
            return set()
        children = defaultdict(set)
        for chat, choices in parents.items():
            if len(choices) == 1:
                children[next(iter(choices))].add(chat)
        selected, pending = set(), [root, *linked]
        while pending:
            chat = pending.pop()
            if chat not in selected:
                selected.add(chat)
                pending.extend(children[chat])
        return selected
