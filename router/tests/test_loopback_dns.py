"""Check the hosted Mac installer fixture without external name resolution."""
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import loopback_dns


class LoopbackDnsTests(unittest.TestCase):
    def test_only_ipv4_loopback_uses_the_fixture_during_server_creation(self):
        original = socket.gethostbyaddr
        with mock.patch.object(loopback_dns, 'HOSTED_MAC', True), \
                mock.patch.object(loopback_dns, '_lookup') as lookup:
            with loopback_dns.server_names():
                self.assertEqual(socket.getfqdn('127.0.0.1'), 'localhost')
                lookup.assert_not_called()
                socket.gethostbyaddr('192.0.2.1')
                lookup.assert_called_once_with('192.0.2.1')
        self.assertIs(socket.gethostbyaddr, original)

    def test_service_environment_is_opt_in_and_works_outside_the_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = {'HOME': tmp}
            if os.name == 'nt':
                original['SystemRoot'] = os.environ['SystemRoot']
            env = original.copy()
            with mock.patch.object(loopback_dns, 'HOSTED_MAC', False):
                loopback_dns.prepare_service(env, root)
                self.assertEqual(env, original)
                with loopback_dns.server_names():
                    self.assertIs(socket.gethostbyaddr, loopback_dns._lookup)
            with mock.patch.object(loopback_dns, 'HOSTED_MAC', True):
                loopback_dns.prepare_service(env, root)
            result = subprocess.check_output([
                sys.executable, '-c',
                "import socket; print(socket.gethostbyaddr.__module__, socket.getfqdn('127.0.0.1'))"
            ], cwd=root, env=env, text=True)
            self.assertEqual(result.strip(), 'sitecustomize localhost')
