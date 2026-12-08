"""Keep the withdrawn Step 5 Preview out of cached pickers."""
import unittest

from ai_router.catalogue import merge
from ai_router.claude import select
from ai_router.errors import UnknownModel
from ai_router.registry import by_slug


class Step5RegistryTests(unittest.TestCase):
    def test_withdrawn_preview_is_removed_from_cached_codex_catalogue(self):
        slug = 'stepfun/step-5-preview'
        self.assertIsNone(by_slug(slug))
        updated = merge({'models': [{'slug': slug}]})
        self.assertNotIn(slug, {row['slug'] for row in updated['models']})

    def test_withdrawn_direct_id_is_rejected_in_claude_subscription_mode(self):
        with self.assertRaises(UnknownModel):
            select('stepfun/step-5-preview', '/v1/messages', anthropic_mode='subscription')
