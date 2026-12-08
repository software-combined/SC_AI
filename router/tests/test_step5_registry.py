"""List Step 5 and retire the withdrawn preview."""
import unittest
from unittest import mock

from ai_router import availability, claude
from ai_router.catalogue import merge
from ai_router.errors import UnknownModel
from ai_router.registry import by_slug, upstream_id_for


class Step5RegistryTests(unittest.TestCase):
    def test_step5_replaces_withdrawn_preview_in_the_pickers(self):
        slug = 'stepfun/step-5'
        retired = 'stepfun/step-5-preview'
        model = by_slug(slug)
        self.assertIsNotNone(model)
        self.assertEqual(upstream_id_for(model), slug)
        self.assertIsNone(by_slug(retired))
        updated = merge({'models': [{'slug': retired}]})
        entries = {row['slug']: row['display_name'] for row in updated['models']}
        self.assertNotIn(retired, entries)
        self.assertEqual(entries[slug], 'StepFun: Step 5 · OpenRouter')
        with mock.patch.object(availability, 'combined_ids', return_value={slug}):
            listing = claude.models_listing()['data']
        self.assertIn(slug, {claude.resolve(row['id']) for row in listing})

    def test_withdrawn_direct_id_is_rejected_in_claude_subscription_mode(self):
        with self.assertRaises(UnknownModel):
            claude.select('stepfun/step-5-preview', '/v1/messages', anthropic_mode='subscription')
