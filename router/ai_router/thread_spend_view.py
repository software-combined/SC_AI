"""Serve a live, read-only spend view for one local Codex chat."""
import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import sqlite3

from . import request_evidence
from .state import default_home
from .thread_spend import read_snapshot

ASSET_ROOT = Path(__file__).with_name('thread_spend_ui')
ASSETS = {
    '': ('index.html', 'text/html; charset=utf-8'),
    'style.css': ('style.css', 'text/css; charset=utf-8'),
    'app.mjs': ('app.mjs', 'text/javascript; charset=utf-8'),
}
SNAPSHOT_FIELDS = ('thread_id', 'total_usd', 'reported_calls', 'plan_calls', 'unavailable_calls')
SECURITY_HEADERS = {
    'Cache-Control': 'no-store',
    'Content-Security-Policy': ("default-src 'none'; script-src 'self'; style-src 'self'; "
                                "connect-src 'self'; frame-ancestors 'none'; "
                                "base-uri 'none'; form-action 'none'"),
    'Cross-Origin-Resource-Policy': 'same-origin',
    'Referrer-Policy': 'no-referrer',
    'X-Content-Type-Options': 'nosniff',
}


class SpendViewServer(ThreadingHTTPServer):
    def __init__(self, snapshot, *, asset_root=ASSET_ROOT, demo=False):
        self.capability_path = '/' + secrets.token_urlsafe(24) + '/'
        self.routes = {self.capability_path + suffix: asset for suffix, asset in ASSETS.items()}
        self.snapshot = snapshot
        self.asset_root = asset_root
        self.demo = demo
        super().__init__(('127.0.0.1', 0), SpendViewHandler)
        self.host = f'127.0.0.1:{self.server_port}'
        self.url = 'http://' + self.host + self.capability_path

    def handle_error(self, request, client_address):
        # socketserver's default traceback may disclose local state.
        pass


class SpendViewHandler(BaseHTTPRequestHandler):
    server_version = 'SCG-Spend-Viewer'
    sys_version = ''

    def log_message(self, format, *args):
        # The request line contains the view capability.
        pass

    def _respond(self, status, body, content_type='text/plain; charset=utf-8'):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_snapshot(self):
        try:
            source = self.server.snapshot()
            data = {key: source[key] for key in SNAPSHOT_FIELDS}
            data['models'] = [{'model': row['model'], 'usd': row['usd']} for row in source['models']]
            if self.server.demo:
                data['demo'] = True
            body = json.dumps(data, allow_nan=False).encode('utf-8')
        except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
            return self._respond(503, b'Spend data unavailable.\n')
        self._respond(200, body, 'application/json; charset=utf-8')

    def do_GET(self):
        if self.headers.get_all('Host') != [self.server.host]:
            return self._respond(404, b'Not found.\n')
        # BaseHTTPRequestHandler normalizes leading slashes before exposing self.path.
        target = self.requestline.split()[1]
        if target == self.server.capability_path + 'snapshot.json':
            return self._send_snapshot()
        route = self.server.routes.get(target)
        if route is None:
            return self._respond(404, b'Not found.\n')
        name, content_type = route
        try:
            body = (self.server.asset_root / name).read_bytes()
        except OSError:
            return self._respond(503, b'Spend viewer assets unavailable.\n')
        self._respond(200, body, content_type)


def _demo_snapshot():
    return {
        'thread_id': '00000000-0000-4000-8000-000000000000',
        'total_usd': '0.1536',
        'models': [{'model': 'Example Model A', 'usd': '0.1024'},
                   {'model': 'Example Model B', 'usd': '0.0512'}],
        'reported_calls': 5,
        'plan_calls': 2,
        'unavailable_calls': 1,
    }


def _snapshot_source(args, parser):
    if args.demo:
        return _demo_snapshot
    selected = (os.environ.get('CODEX_THREAD_ID', '') if args.thread is None
                else args.thread.removeprefix('codex://threads/'))
    thread = request_evidence.thread_id(selected.lower())
    if thread is None:
        parser.error('pass --thread with a Codex chat UUID or its copied deep link')
    return partial(read_snapshot, default_home(), thread)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     epilog='Open the printed URL. Press Ctrl+C to stop.')
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--thread', help='chat UUID or codex://threads/<UUID>')
    selection.add_argument('--demo', action='store_true', help='show synthetic spend')
    args = parser.parse_args(argv)
    snapshot = _snapshot_source(args, parser)
    try:
        with SpendViewServer(snapshot, demo=args.demo) as server:
            print(server.url, flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return
    except OSError:
        parser.exit(1, 'Could not start the local spend viewer.\n')


if __name__ == '__main__':
    main()
