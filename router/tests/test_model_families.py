"""Key-scoped latest choices follow the provider without changing saved pins."""
import json
import unittest
from unittest import mock

from ai_router import (availability, catalogue, claude, codex_helpers, codex_route, model_families, model_prompt,
                       model_refresh, providers, registry, request_context)
from ai_router.model_metadata import FAMILIES, LOCAL_FAMILIES, PUBLISHED_FAMILIES
from tests.harness import stub_credentials, tmp_home
from tests.test_availability import _Resp

GROK = '~x-ai/grok-latest'
PIN = 'x-ai/grok-4.7'
QWEN = 'scg/qwen-max'
QWEN_PIN = 'qwen/qwen3.8-max-0902'


def family(alias=GROK, target=PIN, name='SpaceXSI: Grok 4.7'):
    return [{'id': alias, 'name': 'Grok Latest', 'alias_target': {'slug': target, 'name': name}},
            {'id': target, 'name': name, 'context_length': 450000,
             'top_provider': {'max_completion_tokens': 24000},
             'architecture': {'input_modalities': ['text', 'image']},
             'reasoning': {'supported_efforts': ['high', 'medium', 'low']}, 'supported_parameters': ['tools']}]


def release(slug, name, efforts=('low', 'high'), **changes):
    return {'id': slug, 'name': name, 'context_length': 1000000,
            'top_provider': {'max_completion_tokens': 131072},
            'architecture': {'input_modalities': ['text', 'image', 'audio'], 'output_modalities': ['text']},
            'reasoning': {'supported_efforts': list(efforts)}, 'supported_parameters': ['tools'], **changes}


class FamilyTests(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.enterContext(mock.patch.object(availability, 'current_key', return_value='synthetic'))
        self.enterContext(mock.patch.object(availability, '_SNAPSHOTS', {}))
        self.enterContext(mock.patch.object(availability, '_HAD_SNAPSHOT', set()))
        self.addCleanup(model_refresh.apply, registry.MODELS)

    def refresh(self, rows, provider='openrouter'):
        body = json.dumps({'data': rows}).encode()
        return availability.refresh(provider, 'provider.invalid', 'synthetic', self.home,
                                    _urlopen=lambda *a, **kw: _Resp(200, body))

    def picker(self, filename='mixed-models.json'):
        return {r['slug']: r for r in json.loads((self.home / filename).read_text())['models']}

    def assert_routes(self, slug, generation, target):
        context = request_context.resolve(slug, generation)
        for adapter, path, content in ((providers, '/responses', {'input': 'test'}),
                                       (claude, '/v1/messages', {'messages': []})):
            payload = {'model': slug, **content}
            route = adapter.select(slug, path, catalogue=generation)
            prepared = route.prepare(slug, path, payload, json.dumps(payload).encode(),
                                     {}, stub_credentials(), context=context)
            self.assertEqual(json.loads(prepared.body)['model'], target)

    def test_local_family_tracks_a_new_release_on_both_wires_and_keeps_exact_chats(self):
        pinned = release(QWEN_PIN, 'Qwen: Qwen3.8 Max (0902)')
        self.refresh([pinned])
        self.assertIn(QWEN, self.picker())
        old = request_context.capture()
        model_prompt.pending(self.home)
        current = release('qwen/qwen4-max', 'Qwen: Qwen4 Max', ('none', 'low', 'high', 'xhigh'))
        snap = self.refresh([pinned, current])
        self.assertEqual(model_prompt.pending(self.home), [('qwen/qwen4-max', 'Qwen: Qwen4 Max')])
        for filename in ('mixed-models.json', 'routed-models.json'):
            rows = self.picker(filename)
            self.assertEqual(set(rows), {QWEN})
            self.assertEqual(rows[QWEN]['display_name'], 'Qwen: Qwen4 Max · OpenRouter')
        self.assertEqual(registry.by_slug(QWEN).reasoning, ('low', 'high', 'xhigh'))
        listing = claude.models_listing()['data']
        self.assertEqual([claude.resolve(r['id']) for r in listing], [QWEN])
        self.assert_routes(QWEN, old, QWEN_PIN)
        self.assert_routes(QWEN_PIN, request_context.capture(), QWEN_PIN)
        self.assert_routes(QWEN, request_context.capture(), current['id'])
        rows = catalogue.merge({'models': []}, allowed=[QWEN_PIN], available=snap['models'])
        self.assertEqual([r['slug'] for r in rows['models']], [QWEN_PIN])
        with self.assertRaises(ValueError):
            providers.select(QWEN, '/responses', allowed=[QWEN_PIN])
        self.refresh([current])
        self.assertEqual(set(self.picker()), {QWEN})
        self.assertNotIn(QWEN_PIN, availability.combined_ids())
        self.refresh([])
        self.assertNotIn(QWEN, self.picker())
        self.assertIsNone(registry.by_slug(QWEN))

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
        self.assert_routes(GROK, old, PIN)
        self.assert_routes(PIN, request_context.capture(), PIN)
        self.assert_routes(GROK, request_context.capture(), 'x-ai/grok-5')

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
        for alias, pin in PUBLISHED_FAMILIES.items():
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

    def test_each_local_family_follows_only_its_own_line(self):
        successors = {
            'scg/amazon-ergo': ('amazon/ergo-2.0', 'Amazon: Ergo 2.0'),
            'scg/gemini-pro-preview': ('google/gemini-4-pro-preview', 'Google: Gemini 4 Pro Preview'),
            'scg/gemini-argon': ('google/gemini-5-argon', 'Google: Gemini 5 Argon'),
            'scg/gemini-hydrogen': ('google/gemini-5-hydrogen', 'Google: Gemini 5 Hydrogen'),
            'scg/muse-ember': ('meta/muse-ember-1.2', 'Meta: Muse Ember 1.2'),
            'scg/muse-spark': ('meta/muse-spark-1.4', 'Meta: Muse Spark 1.4'),
            'scg/muse-wonder': ('meta/muse-wonder-1.1', 'Meta: Muse Wonder 1.1'),
            'scg/minimax-m': ('minimax/minimax-m5', 'MiniMax: MiniMax M5'),
            'scg/mistral-flash': ('mistralai/mistral-6-flash', 'Mistral: Mistral 6 Flash'),
            'scg/mistral-nano': ('mistralai/mistral-6-nano', 'Mistral: Mistral 6 Nano'),
            'scg/kimi-flash': ('moonshotai/kimi-k3.3-flash', 'MoonshotAI: Kimi K3.3 Flash'),
            QWEN: ('qwen/qwen4-max', 'Qwen: Qwen4 Max'),
            'scg/step': ('stepfun/step-6', 'StepFun: Step 6'),
            'scg/mimo-flash': ('xiaomi/mimo-v3-flash', 'Xiaomi: MiMo-V3-Flash'),
            'scg/mimo-pro': ('xiaomi/mimo-v3-pro', 'Xiaomi: MiMo-V3-Pro'),
        }
        self.assertEqual(set(successors), set(LOCAL_FAMILIES))
        rows = [release(slug, name, ('none', 'low')) for slug, name in successors.values()]
        rows.append(release('moonshotai/kimi-k4-pro', 'MoonshotAI: Kimi K4 Pro'))
        self.refresh(rows)
        self.assertEqual(set(self.picker()), set(successors))
        for alias, (slug, name) in successors.items():
            with self.subTest(alias=alias):
                self.assertEqual(registry.by_slug(alias).upstream_id, slug)
                self.assertNotIn('latest', self.picker()[alias]['display_name'].lower())

    def test_compatibility_and_numeric_order_precede_snapshot_and_catalogue_order(self):
        good = release('qwen/qwen3.10-max-0201', 'Qwen: Qwen3.10 Max (0201)')
        duplicate = release('qwen/qwen5-max', 'Qwen: Qwen5 Max')
        rows = [
            good, release('qwen/qwen3.10-max-0101', 'Qwen: Qwen3.10 Max (0101)'),
            release('qwen/qwen3.9-max-1231', 'Qwen: Qwen3.9 Max (1231)'),
            release('qwen/qwen4-max', 'Qwen4 Max', ('high',)), duplicate, duplicate,
            release('qwen/qwen6-max', 'Qwen6 Max', supported_parameters=[]),
            release('qwen/qwen7-max', 'Qwen7 Max', architecture={'input_modalities': ['text']}),
            release('qwen/qwen8-max', 'Qwen8 Max', context_length=True),
            release('qwen/qwen9-max', 'Qwen9 Flash'), release('qwen/qwen10-max', 'Qwen9 Max'),
            release('qwen/qwen11-max', 'Qwen11 Max', alias_target={'slug': QWEN_PIN}),
            release('qwen/qwen12-max-prime', 'Qwen12 Max Prime'), release('qwen/qwen13-max:free', 'Qwen13 Max'),
            release('other/qwen14-max', 'Qwen14 Max'), release('qwen/qwen15-max', 'Qwen15 Latest'),
        ]
        for order in (rows, reversed(rows)):
            self.assertEqual(model_families.targets(order)[QWEN]['slug'], good['id'])
        self.assertEqual(model_families.targets([release('qwen/qwen3.7-max', 'Qwen3.7 Max'),
                                                 release('meta/muse-ember', 'Muse Ember')]), {})

    def test_missing_efforts_do_not_give_a_successor_the_old_profile(self):
        self.refresh([
            release('amazon/ergo-1.0', 'Amazon Ergo', reasoning={'mandatory': True}),
            release('amazon/ergo-2.0', 'Amazon Ergo 2.0', reasoning={'mandatory': True}),
            release('xiaomi/mimo-v2.6-pro', 'Xiaomi: MiMo-V2.6-Pro', reasoning={'mandatory': False}),
            release('xiaomi/mimo-v3-pro', 'Xiaomi: MiMo-V3-Pro', reasoning={'mandatory': False}),
        ])
        self.assertEqual(registry.by_slug('scg/amazon-ergo').upstream_id, 'amazon/ergo-1.0')
        self.assertEqual(self.picker()['scg/amazon-ergo']['display_name'], 'Amazon: Ergo 1.0 · OpenRouter')
        self.assertEqual(registry.by_slug('scg/mimo-pro').reasoning, ('none',))
        self.assertEqual(registry.by_slug('scg/mimo-pro').auto_compact_token_limit, 400000)

    def test_local_upgrades_keep_inputs_compaction_and_the_default_reasoning_mode(self):
        rows = [
            release('qwen/qwen4-max', 'Qwen4 Max'),
            release('qwen/qwen5-max', 'Qwen5 Max',
                    architecture={'input_modalities': ['text'], 'output_modalities': ['text']}),
            release('xiaomi/mimo-v3-pro', 'MiMo V3 Pro', ('none',), context_length=64000),
            release('xiaomi/mimo-v4-pro', 'MiMo V4 Pro',
                    reasoning={'mandatory': True, 'supported_efforts': ['none', 'high']}),
            release('amazon/ergo-2.0', 'Amazon Ergo'),
        ]
        self.refresh(rows)
        self.assertEqual(registry.by_slug(QWEN).upstream_id, 'qwen/qwen4-max')
        self.assertIsNone(registry.by_slug('scg/mimo-pro'))
        self.assertEqual(self.picker()['scg/amazon-ergo']['display_name'], 'Amazon: Ergo 2.0 · OpenRouter')

    def test_local_cache_cannot_override_the_family_or_floor(self):
        self.refresh([release('qwen/qwen4-max', 'Qwen4 Max')])
        model_refresh.apply(model_refresh.BUNDLED)
        availability._SNAPSHOTS.clear()
        self.assertIsNone(availability.restore(self.home, 'openrouter', 'other'))
        availability.restore(self.home, 'openrouter', 'synthetic')
        model_refresh.apply_fetched(model_refresh.BUNDLED)
        self.assertEqual(registry.by_slug(QWEN).upstream_id, 'qwen/qwen4-max')
        path = self.home / 'models-availability.json'
        cache = json.loads(path.read_text())
        for slug, name in [('qwen/qwen4-flash', 'Qwen4 Flash'), ('qwen/qwen3-max', 'Qwen3 Max')]:
            cache['targets'][QWEN].update(slug=slug, name=name)
            path.write_text(json.dumps(cache))
            restored = availability.restore(self.home, 'openrouter', 'synthetic')
            self.assertNotIn(QWEN, restored['models'])
            self.assertIsNone(registry.by_slug(QWEN))
