"""Custom chat choices stay separate from the shipped roster and raw provider data."""
import json
import os
import stat
import unittest
from unittest import mock

from ai_router import availability, registry, snapshot_store
from ai_router.picker import offers
from ai_router.retired_slugs import EXTERNAL
from tests.harness import tmp_home
from tests.test_availability import _Resp


class OfferTests(unittest.TestCase):
    def test_only_chat_metadata_can_create_a_preview(self):
        facts = {'id': 'example/chat:free', 'name': 'Example: Example Chat',
                 'context_length': 64000, 'top_provider': {'max_completion_tokens': 8192},
                 'architecture': {'input_modalities': ['text', 'image'], 'output_modalities': ['text']},
                 'protocols': ['messages', 'other'], 'listed': True, 'tier': 'verified'}
        record, = offers.parse([facts, dict(facts), {'id': 'audio', 'output_modalities': ['audio']},
                                {'id': 'movie', 'architecture': {'modality': 'text->video'}},
                                {'id': 'embedding', 'type': 'embedding'}, {'id': 'image', 'media_kind': 'image'},
                                {'id': 'conflicting'}, {'id': 'conflicting', 'name': 'Other'}, None,
                                {'id': next(iter(EXTERNAL))}, {'id': 'bad\nname'}, {'id': 'not-chat', 'protocols': []}])
        first, second = (record.preview(pid) for pid in ('openrouter', 'refuseless'))
        self.assertNotEqual(first.slug, second.slug)
        self.assertTrue(offers.reserved(first.slug))
        self.assertIsNone(registry.by_slug(first.slug))
        self.assertFalse(first.listed)
        self.assertEqual(first.tier, 'preview')
        self.assertEqual(first.display_name, 'Example: Chat · OpenRouter')
        self.assertEqual(first.modalities, ('text', 'image'))
        self.assertEqual(first.context_window, 64000)
        self.assertEqual(first.max_output_tokens, 8192)
        self.assertTrue(registry.row_serves(first, 'messages'))
        self.assertFalse(registry.row_serves(first, 'responses'))
        self.assertEqual(registry.upstream_id_for(first), facts['id'])

    def test_id_only_and_unusual_labels_do_not_break_other_choices(self):
        for row in offers.parse([{'id': 's/model', 'name': 's: text generation'},
                                 {'id': '-/chat', 'name': 'Test model'}, {'id': 'chat'}]):
            preview = row.preview('bedrock')
            self.assertTrue(preview.vendor)
            self.assertEqual(preview.modalities, ('text',))
            self.assertFalse(preview.web_search)

    def test_provider_cache_retains_choices_only_for_the_matching_key_and_region(self):
        self.enterContext(mock.patch.object(availability, '_SNAPSHOTS', {}))
        self.enterContext(mock.patch.object(availability, '_HAD_SNAPSHOT', set()))
        home = tmp_home(self)
        data = [{'id': 'new/model', 'description': 'discard-this', 'provider': 'other',
                 'unknown': {'token': 'discard-this'}, 'name': 'New model', 'context_length': True}]
        result = availability.refresh('openrouter', 'openrouter.ai', 'test-only', home,
                                      _urlopen=lambda *a, **k: _Resp(200, json.dumps({'data': data}).encode()))
        self.assertFalse(result['models'])
        self.assertEqual([item.id for item in result['offers']], ['new/model'])
        path = snapshot_store.path(home)
        self.assertNotIn('discard-this', path.read_text())
        self.assertNotIn('test-only', path.read_text())
        if os.name != 'nt':
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        availability._SNAPSHOTS.clear()
        self.assertIsNone(availability.restore(home, 'openrouter', 'rotated'))
        self.assertIsNone(availability.restore(home, 'openrouter', 'test-only', 'eu'))
        self.assertEqual(availability.restore(home, 'openrouter', 'test-only')['offers'], result['offers'])
