"""Keep hosted Mac installer servers off the runner's slow reverse DNS path."""
import contextlib
import os
import shutil
import socket
import sys

# Capture this before fixtures clear the environment. HTTPServer asks for a
# name between bind and listen, which costs 35 seconds per fresh interpreter.
HOSTED_MAC = (sys.platform == 'darwin' and os.environ.get('GITHUB_ACTIONS') == 'true'
              and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted')
_lookup = socket.gethostbyaddr


def _host_by_address(address):
    if address == '127.0.0.1':
        return 'localhost', [], [address]
    return _lookup(address)


def server_names():
    if not HOSTED_MAC:
        return contextlib.nullcontext()
    from unittest import mock
    return mock.patch.object(socket, 'gethostbyaddr', _host_by_address)


def prepare_service(env, root):
    if HOSTED_MAC:
        # Give only these children the same fixture. Keep the real -m and
        # installed launcher commands and the release contents intact.
        directory = root / 'service-dns'
        directory.mkdir()
        shutil.copyfile(__file__, directory / 'sitecustomize.py')
        env['PYTHONPATH'] = str(directory)


if __name__ == 'sitecustomize':
    socket.gethostbyaddr = _host_by_address
