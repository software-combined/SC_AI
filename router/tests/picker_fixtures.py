"""Synthetic provider keys backed only by test responses and temporary homes."""
import http.client
import json
import os
import unittest
from unittest import mock

from ai_router import availability, protocols, provider_defs, registry, state, subscription_discovery
from ai_router.credentials import Credentials
from ai_router.picker import offers, preferences, selection
from tests.harness import start_server, tmp_home
from tests.test_availability import _ok

CHAT = 'example/new-chat'


class PickerFixture(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(availability, '_SNAPSHOTS', {}))
        self.enterContext(mock.patch.object(availability, '_HAD_SNAPSHOT', set()))
        self.home = tmp_home(self)
        self.state = {'openai_models': ['gpt-6-astra'], 'openai_mode': 'subscription'}
        state.path(self.home).write_text(json.dumps(self.state))
        self.env = {'OPENROUTER_API_KEY': 'test-only', 'BEDROCK_API_KEY': 'other-provider'}
        self.enterContext(mock.patch.dict(os.environ, self.env))
        self.credentials = Credentials(self.state, self.home)
        self.known = next(m for m in registry.MODELS if m.provider == 'openrouter' and m.listed)
        self.refresh()

    def refresh(self):
        for pid, key, region in [('openrouter', 'test-only', 'global'), ('bedrock', 'other-provider', 'us-east-1')]:
            host = provider_defs.host_for(pid, region)
            ids = [CHAT, self.known.slug] if pid == 'openrouter' else [CHAT]
            availability.refresh(pid, host, key, self.home, region, _ok(*ids))

    def choose(self, client, provider, custom=True):
        view = selection.view(self.home, client, None, availability.current, self.credentials)
        selected = [] if provider is None else [offers.identifier(provider, CHAT)]
        preferences.save(self.home, client, view.preference, custom, selected)
        self.assertTrue(availability.sync_catalogue(self.home))

    def models(self):
        return json.loads((self.home / 'mixed-models.json').read_bytes())['models']

    def route(self, client, model):
        path = '/responses' if client == 'codex' else '/v1/messages'
        policy = protocols.select('POST', path)
        return protocols.route(policy, model, path, self.state, 'subscription', {}, {}, None,
                               lambda _: [model], self.credentials)

    def serve(self):
        self.server = start_server(dict(self.state, port=0, token='test'), self.credentials)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.enterContext(mock.patch.object(subscription_discovery, 'fetch_native', return_value=()))

    def call(self, path, data=None, status=200, **headers):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            body = None if data is None else json.dumps(data)
            conn.request('GET' if data is None else 'POST', path, body,
                         {'Authorization': 'Bearer test', 'Content-Type': 'application/json', **headers})
            with conn.getresponse() as response:
                if status is None:
                    return response.status, json.load(response)
                self.assertEqual(response.status, status)
                return json.load(response)
        finally:
            conn.close()
