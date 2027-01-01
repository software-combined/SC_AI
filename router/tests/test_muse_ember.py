"""Only Ember 1.1 appears in the picker. Older chats retain their exact route."""
import unittest
from unittest import mock

from ai_router import availability, catalogue, claude, providers
from ai_router.registry import by_slug, upstream_id_for


class MuseEmberTests(unittest.TestCase):
    def test_paid_variant_keeps_its_id_in_both_pickers(self):
        slug = 'meta/muse-ember-1.1'
        model = by_slug(slug)
        self.assertIsNotNone(model)
        self.assertEqual(upstream_id_for(model), slug)
        self.assertFalse(model.web_search)

        stale = {'models': [{'slug': 'meta/muse-ember'}, {'slug': 'z-ai/glm-5.3'}]}
        entries = {row['slug']: row for row in catalogue.merge(stale)['models']}
        self.assertNotIn('meta/muse-ember', entries)
        self.assertNotIn('z-ai/glm-5.3', entries)
        self.assertIn('z-ai/glm-5.3-flash', entries)
        self.assertEqual(entries[slug]['display_name'], 'Meta: Muse Ember 1.1 · OpenRouter')
        with mock.patch.object(availability, 'combined_ids', return_value={slug}):
            self.assertIn(slug, {claude.resolve(row['id']) for row in claude.models_listing()['data']})

    def test_old_route_is_hidden_and_still_respects_policy(self):
        slug = 'meta/muse-ember'
        model = by_slug(slug)
        self.assertIsNotNone(model)
        self.assertEqual(model.display_name, 'Meta: Muse Ember · OpenRouter')
        self.assertEqual((model.tier, model.listed), ('verified', False))
        self.assertIn(slug, catalogue.RETIRED_SLUGS)
        self.assertEqual(model.default_reasoning, 'low')
        self.assertEqual(model.modalities, ('text', 'image', 'audio'))
        self.assertEqual((model.context_window, model.max_output_tokens), (1048576, 943718))
        for other in ('meta/muse-wonder', 'meta/muse-spark-1.3'):
            self.assertIsNotNone(by_slug(other))

        entries = {row['slug']: row for row in catalogue.merge({'models': []})['models']}
        self.assertNotIn(slug, entries)
        self.assertNotIn(slug, {row['slug'] for row in
                                catalogue.merge({'models': []}, allowed=())['models']})
        self.assertNotIn(slug, {row['slug'] for row in
                                catalogue.merge({'models': []}, available=())['models']})
        with mock.patch.object(availability, 'combined_ids', return_value={slug}):
            self.assertNotIn(slug, {claude.resolve(row['id']) for row in claude.models_listing()['data']})
            self.assertNotIn(slug, {claude.resolve(row['id']) for row in claude.models_listing(allowed=())['data']})
        with mock.patch.object(availability, 'combined_ids', return_value=set()):
            self.assertNotIn(slug, {claude.resolve(row['id']) for row in claude.models_listing()['data']})
        self.assertIsInstance(providers.select(slug, '/responses', ()),
                              providers.ExternalResponsesProvider)
        with self.assertRaises(ValueError):
            providers.select(slug, '/responses', (), allowed=())
