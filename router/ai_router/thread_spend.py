"""Local records of provider-reported charges attributed to Codex chats."""
import os
import re
import sqlite3
import time
from collections import defaultdict
from contextlib import closing
from decimal import Decimal, localcontext
from functools import partial
from pathlib import Path

from . import provider_defs, request_evidence, spend_history_totals, winacl
from .codex_spend_history import GENERATION

_DIR = 'thread-spend'
_FILE = 'attempts.sqlite3'
_OPERATIONS = frozenset(('/responses', '/responses/compact', '/images/generations', '/images/edits'))
_METADATA_COLUMNS = ('route', 'attempt_model', 'requested_effort', 'response_id')
_SCHEMA = ("""
CREATE TABLE IF NOT EXISTS attempts (
    request_id TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    thread_id TEXT NOT NULL,
    parent_thread_id TEXT,
    model TEXT,
    usd TEXT,
    kind TEXT NOT NULL CHECK (kind IN ('reported', 'plan', 'unavailable')),
    route TEXT,
    attempt_model TEXT,
    requested_effort TEXT,
    response_id TEXT,
    PRIMARY KEY (request_id, attempt)
)
""", 'CREATE INDEX IF NOT EXISTS spend_by_thread ON attempts (thread_id, parent_thread_id)',
    'CREATE INDEX IF NOT EXISTS spend_by_parent ON attempts (parent_thread_id)')
_SELECT = """
WITH RECURSIVE chats(id) AS (
    VALUES (?)
    UNION
    SELECT child.thread_id
    FROM chats JOIN attempts AS child ON child.parent_thread_id = chats.id
    WHERE NOT EXISTS (
        SELECT 1 FROM attempts AS other
        WHERE other.thread_id = child.thread_id
          AND other.parent_thread_id <> child.parent_thread_id
    )
)
SELECT attempts.thread_id, kind, model, usd, {metadata}
FROM attempts JOIN chats ON attempts.thread_id = chats.id
"""


def _database(home, *, write=False):
    directory = Path(home) / _DIR
    if write:
        directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or directory.is_junction():
        raise PermissionError('Thread spend directory is a link')
    winacl.require_owner_only(directory)
    path = directory / _FILE
    if path.is_symlink():
        raise PermissionError('Thread spend database is a link')
    if write:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
    winacl.require_owner_only(path)
    mode = 'rw' if write else 'ro'
    return sqlite3.connect(path.absolute().as_uri() + f'?mode={mode}', uri=True, timeout=0.25)


def _columns(db):
    return {row[1] for row in db.execute('PRAGMA table_info(attempts)')}


_BUSY_CODES = frozenset((sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, 261, 262, 517, 518, 773))


def _is_busy(exc):
    code = getattr(exc, 'sqlite_errorcode', None)
    if code is not None:
        return code in _BUSY_CODES
    return str(exc).lower() in ('database is locked', 'database table is locked', 'database schema is locked')


def _with_busy_retry(run, attempts=10, delay=0.05):
    for attempt in range(attempts):
        try:
            run()
            return
        except sqlite3.OperationalError as exc:
            if not _is_busy(exc) or attempt + 1 >= attempts:
                raise
            time.sleep(delay)


def _record(home, request_id, threads, attempts, log_event):
    chat = request_evidence.thread_id(threads.get('thread_id'))
    if home is None or chat is None or not isinstance(request_id, str):
        return
    if not re.fullmatch(r'[0-9a-f]{32}', request_id):
        return
    parent = request_evidence.thread_id(threads.get('parent_thread_id'))
    rows = []
    for attempt, route, charge, *details in attempts:
        attempt_model, effort, subscription, response_id = (details + [None] * 4)[:4]
        model, usd = charge if charge is not None else (None, None)
        kind = ('reported' if charge is not None else
                'plan' if route == provider_defs.OPENAI.id else 'unavailable')
        if kind == 'plan' and subscription is not None:
            model, usd = subscription
        rows.append((request_id, attempt, chat, parent if parent != chat else None,
                     model, str(usd) if usd is not None else None, kind, route,
                     request_evidence.identifier(attempt_model),
                     effort if isinstance(effort, str) and effort in request_evidence.EFFORTS else None,
                     request_evidence.identifier(response_id)))
    if not rows:
        return
    def write():
        with closing(_database(home, write=True)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            for statement in _SCHEMA:
                db.execute(statement)
            columns = _columns(db)
            for name in _METADATA_COLUMNS:
                if name not in columns:
                    db.execute(f'ALTER TABLE attempts ADD COLUMN {name} TEXT')
            db.executemany('''INSERT OR IGNORE INTO attempts (
                request_id, attempt, thread_id, parent_thread_id, model, usd, kind,
                route, attempt_model, requested_effort, response_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', rows)

    try:
        _with_busy_retry(write)
    except (OSError, sqlite3.Error) as exc:
        log_event('thread_spend_write_failed', reason=type(exc).__name__)


def _home(handler):
    server = getattr(handler, 'server', None)
    return getattr(getattr(server, 'credentials', None), 'home', None)


def record_relay(handler, ledger, log_event):
    """Record each dispatched send from a completed relay request."""
    if ledger.operation in _OPERATIONS:
        records = ((entry['attempt'], entry['route'], entry.charge,
                    entry['resolved_model'], entry['requested_effort'], entry.subscription, entry.response_id)
                   for entry in ledger.evidence if entry['phase'] != 'connect')
        _record(_home(handler), ledger.request_id, ledger.client_threads, records, log_event)


def _record_compaction(home, request_id, threads, route, log_event, attempt, charge, model, effort):
    """Record one dispatched compaction summarizer call."""
    _record(home, request_id, threads, ((attempt, route, charge, model, effort),), log_event)


def compaction_recorder(handler, request_id, route, log_event):
    return partial(_record_compaction, _home(handler), request_id,
                   request_evidence.client_threads(handler.headers), route, log_event)


def read_ledger(home, thread_id):
    if not (Path(home) / _DIR / _FILE).exists():
        return [], {}
    with closing(_database(home)) as db:
        db.execute('BEGIN')
        columns = _columns(db)
        metadata = ', '.join(name if name in columns else 'NULL' for name in _METADATA_COLUMNS)
        rows = db.execute(_SELECT.format(metadata=metadata), (thread_id,)).fetchall() if columns else []
        return rows, _recovered(db)


def _recovered(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='recovered_charges'").fetchone():
        return {}
    return {rid: (model, Decimal(usd)) for rid, model, usd in db.execute(
        'SELECT response_id, model, usd FROM recovered_charges')}


def known_openrouter_charges(home):
    """Skip provider lookups for charges already present in either local source."""
    if not (Path(home) / _DIR / _FILE).exists():
        return set()
    with closing(_database(home)) as db:
        known = set(_recovered(db))
        if 'response_id' in _columns(db):
            known.update(rid for rid, in db.execute(
                '''SELECT response_id FROM attempts
                   WHERE route = ? AND kind = 'reported' AND response_id IS NOT NULL''',
                (provider_defs.OPENROUTER.id,)))
        return known


def unpriced_openrouter_ids(home, chat, rows):
    if chat is not None:
        return {rid for _, kind, _, _, route, _, _, rid in rows
                if route == provider_defs.OPENROUTER.id and kind != 'reported' and rid and GENERATION.fullmatch(rid)}
    if not (Path(home) / _DIR / _FILE).exists():
        return set()
    with closing(_database(home)) as db:
        if 'response_id' not in _columns(db):
            return set()
        return {rid for rid, in db.execute(
            "SELECT response_id FROM attempts WHERE route = ? AND kind = 'unavailable' AND response_id IS NOT NULL",
            (provider_defs.OPENROUTER.id,)) if GENERATION.fullmatch(rid)}


def recovered_charges(home):
    if not (Path(home) / _DIR / _FILE).exists():
        return {}
    with closing(_database(home)) as db:
        return _recovered(db)


def save_recovered_charge(home, response_id, model, amount):
    def write():
        with closing(_database(home, write=True)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS recovered_charges ('
                       'response_id TEXT PRIMARY KEY, model TEXT NOT NULL, usd TEXT NOT NULL)')
            db.execute('INSERT OR IGNORE INTO recovered_charges VALUES (?, ?, ?)', (response_id, model, str(amount)))

    _with_busy_retry(write)


def read_snapshot(home, thread_id, history=None):
    """Return reported charges, historical evidence, and coverage for a chat tree."""
    if request_evidence.thread_id(thread_id) is None:
        raise ValueError('Thread ID must be a canonical UUID')
    total = spend_history_totals.Spend()
    subagents = defaultdict(spend_history_totals.Spend)
    with localcontext(prec=700):
        rows, recovered = read_ledger(home, thread_id)
        historic = {}
        if history is not None:
            responses, tokens = history.read(thread_id, {row[0] for row in rows})
            rows, historic = spend_history_totals.merge(rows, responses, recovered, tokens)
        elif recovered:
            rows, historic = spend_history_totals.merge(rows, (), recovered, {})
        for chat, kind, model, usd, route, attempt_model, effort, _ in rows:
            amount = Decimal(usd) if usd is not None else None
            total.add(kind, model, amount, route, attempt_model, effort)
            if chat != thread_id:
                subagents[chat].add(kind, model, amount, route, attempt_model, effort)
        return {'thread_id': thread_id, **total.snapshot(), **historic,
                'subagents': [{'thread_id': chat, **direct.snapshot()}
                              for chat, direct in sorted(subagents.items())],
                'human_prompt_count': None}
