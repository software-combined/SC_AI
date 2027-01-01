"""Synthetic provider keys backed only by test responses and temporary homes."""
import json
import os
import unittest
from unittest import mock

from ai_router import availability, provider_defs, registry, state
from ai_router.credentials import Credentials
from ai_router.picker import offers, preferences, selection
from tests.harness import tmp_home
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
