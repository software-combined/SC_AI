"""Key-scoped latest choices follow the provider without changing saved pins."""
import json
import unittest
from unittest import mock

from ai_router import (availability, catalogue, claude, codex_helpers, codex_route, model_prompt,
                       model_refresh, providers, registry, request_context)
from ai_router.model_metadata import FAMILIES
from tests.harness import stub_credentials, tmp_home
from tests.test_availability import _Resp

GROK = '~x-ai/grok-latest'
PIN = 'x-ai/grok-4.7'


def family(alias=GROK, target=PIN, name='SpaceXSI: Grok 4.7'):
    return [{'id': alias, 'name': 'Grok Latest', 'alias_target': {'slug': target, 'name': name}},
            {'id': target, 'name': name, 'context_length': 450000,
             'top_provider': {'max_completion_tokens': 24000},
             'architecture': {'input_modalities': ['text', 'image']},
             'reasoning': {'supported_efforts': ['high', 'medium', 'low']}, 'supported_parameters': ['tools']}]


class FamilyTests(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.enterContext(mock.patch.object(availability, '_SNAPSHOTS', {}))
        self.enterContext(mock.patch.object(availability, '_HAD_SNAPSHOT', set()))
        self.addCleanup(model_refresh.apply, registry.MODELS)

    def refresh(self, rows, provider='openrouter'):
        body = json.dumps({'data': rows}).encode()
        return availability.refresh(provider, 'provider.invalid', 'synthetic', self.home,
                                    _urlopen=lambda *a, **kw: _Resp(200, body))

    def picker(self, filename='mixed-models.json'):
        return {r['slug']: r for r in json.loads((self.home / filename).read_text())['models']}

    def test_both_pickers_and_both_wires_move_together_but_saved_pins_do_not(self):
        self.refresh(family())
        self.assertIn(GROK, self.picker())
        self.assertEqual(model_prompt.pending(self.home), [])
        old = request_context.capture()
        self.refresh([{'id': PIN}, *family(GROK, 'x-ai/grok-5', 'SpaceXSI: Grok 5')])
        self.assertEqual(model_prompt.pending(self.home), [('x-ai/grok-5', 'SpaceXAI: Grok 5')])
        model_prompt.acknowledge(self.home, displayed=['x-ai/grok-5'])
        self.assertEqual(model_prompt.pending(self.home), [])
        for filename in ('mixed-models.json', 'routed-models.json'):
            rows = self.picker(filename)
            self.assertNotIn(PIN, rows)
            self.assertEqual(rows[GROK]['display_name'], 'SpaceXAI: Grok 5 · OpenRouter')
            self.assertEqual(rows[GROK]['context_window'], 450000)
            self.assertNotIn('Latest', rows[GROK]['description'])
        listing = claude.models_listing()['data']
        self.assertEqual([row['display_name'] for row in listing], ['SpaceXAI: Grok 5 · OpenRouter'])
        self.assertEqual(claude.resolve(listing[0]['id']), GROK)
        for slug, generation, target in ((GROK, old, PIN), (PIN, request_context.capture(), PIN),
                                         (GROK, request_context.capture(), 'x-ai/grok-5')):
            context = request_context.resolve(slug, generation)
            for adapter, path, content in ((providers, '/responses', {'input': 'test'}),
                                           (claude, '/v1/messages', {'messages': []})):
                payload = {'model': slug, **content}
                route = adapter.select(slug, path, catalogue=generation)
                prepared = route.prepare(slug, path, payload, json.dumps(payload).encode(),
                                         {}, stub_credentials(), context=context)
                self.assertEqual(json.loads(prepared.body)['model'], target)

    def test_open_notice_cannot_acknowledge_a_later_release(self):
        self.refresh(family())
        model_prompt.pending(self.home)
        self.refresh(family(GROK, 'x-ai/grok-5', 'Grok 5'))
        nonce, _ = model_prompt.notice(self.home)
        shown = model_prompt.check_notice(self.home, 'codex', nonce)
        self.refresh(family(GROK, 'x-ai/grok-5.1', 'Grok 5.1'))
        model_prompt.acknowledge(self.home, displayed=[slug for slug, _ in shown])
        self.assertEqual(model_prompt.pending(self.home), [('x-ai/grok-5.1', 'SpaceXAI: Grok 5.1')])
        self.assertEqual(model_prompt.visible_models(self.home), [(GROK, 'SpaceXAI: Grok 5.1')])

    def test_worker_cannot_revert_a_live_refresh_if_persistence_failed(self):
        self.refresh(family())
        with mock.patch.object(availability.snapshot_store, 'write', return_value=False):
            self.refresh(family(GROK, 'x-ai/grok-5', 'Grok 5'))
        with mock.patch.object(availability.threading, 'Thread'):
            availability.start('openrouter', lambda: 'provider.invalid', lambda: 'synthetic', self.home)
        self.assertEqual(registry.by_slug(GROK).upstream_id, 'x-ai/grok-5')
        self.assertEqual(self.picker()[GROK]['display_name'], 'SpaceXAI: Grok 5 · OpenRouter')

    def test_access_to_a_pin_does_not_grant_access_to_a_family(self):
        snap = self.refresh(family())
        for allowed, expected in (([PIN], {PIN}), ([GROK], {GROK}), ([], set())):
            rows = catalogue.merge({'models': []}, allowed=allowed, available=snap['models'])
            self.assertEqual({r['slug'] for r in rows['models']}, expected)
            self.assertEqual({claude.resolve(r['id']) for r in claude.models_listing(allowed)['data']}, expected)
        with self.assertRaises(ValueError):
            providers.select(GROK, '/responses', allowed=[PIN])
        with self.assertRaises(ValueError):
            claude.select(claude.claude_alias(GROK), '/v1/messages', allowed=[PIN])

    def test_stale_cache_and_other_providers_cannot_change_a_family(self):
        self.refresh(family(GROK, 'x-ai/grok-5', 'Grok 5'))
        self.refresh(family(), provider='bedrock')
        model_refresh.apply_fetched(model_refresh.BUNDLED)
        self.assertEqual(registry.by_slug(GROK).upstream_id, 'x-ai/grok-5')
        model_refresh.apply(model_refresh.BUNDLED)
        availability._SNAPSHOTS.clear()
        self.assertIsNone(availability.restore(self.home, 'openrouter', 'wrong'))
        self.assertIsNone(availability.restore(self.home, 'openrouter', 'synthetic', 'eu'))
        self.assertIsNone(registry.by_slug(GROK))
        availability.restore(self.home, 'openrouter', 'synthetic')
        self.assertEqual(registry.by_slug(GROK).upstream_id, 'x-ai/grok-5')
        self.assertTrue(catalogue.check(self.home / 'mixed-models.json', available=availability.combined_ids()))

    def test_live_target_requires_a_concrete_match_and_an_established_profile(self):
        for rows in (family()[:1], family() + family(), family(GROK, 'x-ai/grok-4.6', 'Grok 4.6'),
                     family(GROK, 'x-ai/grok-5', 'Grok Latest'), family(GROK, 'x-ai/grok-5', 'Grok 4.7'),
                     family(GROK, 'x-ai/grok-5:free', 'Grok 5'), family(GROK, 'other/grok-5', 'Grok 5'),
                     family(GROK, 'x-ai/grok-5-mini', 'Grok 5 Mini'),
                     family(GROK, 'x-ai/grok-5', 'Grok 5') + [{'id': 'x-ai/grok-5'}]):
            with self.subTest(target=rows[0]['alias_target']):
                self.refresh(family())
                self.refresh([{'id': PIN}, *rows])
                self.assertEqual(set(self.picker()), {PIN})
                self.assertIsNone(registry.by_slug(GROK))
                with self.assertRaises(ValueError):
                    claude.select(GROK, '/v1/messages')

    def test_luna_keeps_hidden_helpers_and_the_native_subscription_choice(self):
        alias = '~openai/gpt-luna-latest'
        snap = self.refresh(family(alias, codex_helpers.LUNA_TWIN, 'OpenAI: GPT-6 Luna'))
        rows = self.picker('routed-models.json')
        self.assertIn(alias, rows)
        for slug in codex_helpers.ALIASES:
            self.assertEqual(rows[slug]['visibility'], 'hide')
        self.assertTrue(codex_route.ready(self.home))
        merged = catalogue.merge({'models': []}, roster=['gpt-6-luna'], available=snap['models'])
        self.assertEqual([row['slug'] for row in merged['models']], ['gpt-6-luna', alias])

    def test_alias_profiles_stay_distinct_and_never_promote_unsupported_capabilities(self):
        self.assertEqual(len(FAMILIES), len(set(FAMILIES.values())))
        for alias, pin in FAMILIES.items():
            row = registry.by_slug(pin)
            with self.subTest(alias=alias):
                self.assertEqual((row.provider, row.listed, row.tier), ('openrouter', True, 'verified'))
                self.refresh(family(alias, pin, catalogue.catalog_name(row)))
                self.assertEqual(set(self.picker()), {alias})
                self.assertEqual(self.picker()[alias]['display_name'], row.display_name)
        alias = '~deepseek/deepseek-flash-latest'
        self.refresh(family(alias, 'deepseek/deepseek-v5-flash-0102', 'DeepSeek: DeepSeek V5 Flash 0102'))
        model = registry.by_slug(alias)
        self.assertEqual((model.observed_item_types, model.apply_patch), ((), 'none'))
        self.assertEqual(model.reasoning, ('low', 'high'))
