"""Interactive roster and request contracts for the pinned-model roster."""
import json
import unittest
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from unittest import mock

from ai_router import availability, catalogue, claude, registry, request_context
from ai_router.apply_catalogue import apply
from ai_router.catalogue import RETIRED_SLUGS, merge
from ai_router.clients import models_for
from ai_router.providers import ExternalResponsesProvider, PreparationError, select
from ai_router.registry import MODELS, by_slug

PINNED_CLAUDE = ('anthropic/claude-fable-5.2', 'anthropic/claude-haiku-5.5',
                 'anthropic/claude-opus-5.6', 'anthropic/claude-sonnet-5.6')
RETIRED_LATEST = ('~anthropic/claude-sonnet-latest', '~anthropic/claude-fable-latest',
                  '~anthropic/claude-haiku-latest', '~anthropic/claude-opus-latest',
                  '~google/gemini-flash-latest', '~google/gemini-pro-latest',
                  '~x-ai/grok-latest')

PINNED_DEEPSEEK = (('deepseek/deepseek-v4-pro-0813', 1048576, 384000, ('text',),
                    ('low', 'high', 'max')),
                   ('deepseek/deepseek-v4.1-flash-1214', 1048576, 393216,
                    ('text', 'image'), ('none', 'low', 'high', 'max')))
RETIRED_DEEPSEEK = ('deepseek/deepseek-v4-pro', 'deepseek/deepseek-v4-flash',
                    'deepseek/deepseek-v4.1-flash-1017',
                    'deepseek/deepseek-v4-flash-0731', 'deepseek/deepseek-v4.1-flash',
                    '~deepseek/deepseek-v4-flash-latest',
                    'deepseek/deepseek-v4-flash-vision-exp')

# The pinned roster follows Grok by exact id: 4.7 replaces 4.6, and the
# superseded pin retires the way a superseded alias does.
PINNED_GROK = 'x-ai/grok-4.7'
RETIRED_GROK = 'x-ai/grok-4.6'
PINNED_SONNET = 'anthropic/claude-sonnet-5.6'
RETIRED_SONNET = 'anthropic/claude-sonnet-5'
# Terra leaves the OpenRouter picker with no replacement; the ChatGPT
# subscription row keeps its place.
RETIRED_TERRA, SUBSCRIPTION_TERRA = 'openai/gpt-5.6-terra', 'gpt-5.6-terra'


class ModelRosterTests(unittest.TestCase):
    def test_ergo_pickers_keep_documented_efforts_when_openrouter_omits_them(self):
        slug = 'amazon/ergo-1.0'
        catalog = merge({'models': []}, available={slug})
        refreshed = apply(catalog, {slug: {'reasoning': {'mandatory': True}}})
        ergo = next(row for row in refreshed['models'] if row['slug'] == slug)
        self.assertEqual(ergo['display_name'], 'Amazon: Ergo · OpenRouter')
        self.assertEqual(ergo['default_reasoning_level'], 'low')
        self.assertEqual([row['effort'] for row in ergo['supported_reasoning_levels']],
                         ['low', 'medium', 'high', 'xhigh', 'max'])
        with mock.patch.object(availability, 'combined_ids', return_value={slug}):
            self.assertIn(slug, {claude.resolve(row['id']) for row in claude.models_listing()['data']})

    def test_neon_is_optional_in_both_client_pickers(self):
        slug = 'google/gemini-4-neon'
        base = {'models': [{'slug': 'gpt-6-astra', 'default_reasoning_level': 'high'}]}
        models = merge(base, roster=['gpt-6-astra'], available={slug})['models']
        self.assertEqual(models[0]['slug'], 'gpt-6-astra')
        self.assertEqual(models[0]['default_reasoning_level'], 'high')
        neon = next(row for row in models if row['slug'] == slug)
        self.assertEqual(neon['display_name'], 'Google: Gemini 4 Neon · OpenRouter')
        self.assertEqual(neon['default_reasoning_level'], 'low')
        self.assertEqual([row['effort'] for row in neon['supported_reasoning_levels']],
                         ['low', 'medium', 'high', 'xhigh'])
        with mock.patch.object(availability, 'combined_ids', return_value={slug}):
            self.assertIn(slug, {claude.resolve(row['id']) for row in claude.models_listing()['data']})

    def test_hydrogen_pins_public_metadata_and_qualified_status(self):
        model = by_slug('google/gemini-4-hydrogen')
        self.assertIsNotNone(model)
        self.assertEqual((model.provider, model.upstream_id, model.vendor), ('openrouter', '', 'Google'))
        self.assertEqual(model.display_name, 'Google: Gemini 4 Hydrogen · OpenRouter')
        self.assertEqual(model.reasoning, ('low', 'medium', 'high', 'xhigh'))
        self.assertEqual(model.default_reasoning, 'low')
        self.assertEqual((model.context_window, model.max_output_tokens), (1048576, 943718))
        self.assertEqual(model.modalities, ('text', 'image', 'audio'))
        self.assertEqual((model.schema_mode, model.history_mode), ('native', 'native'))
        self.assertEqual((model.tier, model.listed, model.apply_patch), ('verified', True, 'none'))
        self.assertFalse(model.drop_images)
        self.assertNotIn(model.slug, RETIRED_SLUGS)

    def test_hydrogen_is_visible_to_both_clients_and_routes_on_both_protocols(self):
        from tests.harness import stub_credentials
        slug = 'google/gemini-4-hydrogen'
        model = by_slug(slug)
        for client in ('codex', 'claude'):
            self.assertIn(model, models_for(MODELS, client))
        with mock.patch.object(availability, 'combined_ids', return_value={slug}):
            self.assertIn(slug, {claude.resolve(row['id']) for row in claude.models_listing()['data']})
        context = request_context.resolve(slug, request_context.capture())
        for selector, path, content in (
                (select, '/responses', {'input': 'Synthetic routing check.'}),
                (claude.select, '/v1/messages', {'messages': [
                    {'role': 'user', 'content': 'Synthetic routing check.'}]})):
            with self.subTest(path=path):
                payload = {'model': slug, **content}
                adapter = selector(slug, path, catalogue=context.catalogue)
                prepared = adapter.prepare(slug, path, payload, json.dumps(payload).encode(),
                                           {}, stub_credentials(), context=context)
                self.assertEqual(json.loads(prepared.body)['model'], slug)
                self.assertEqual(prepared.provider, 'openrouter')

    def test_hydrogen_picker_projection_preserves_access_and_unlisted_filters(self):
        slug = 'google/gemini-4-hydrogen'
        qualified = by_slug(slug)
        with mock.patch.object(availability, 'combined_ids', return_value={slug}):
            for client in ('codex', 'claude'):
                self.assertIn(qualified, models_for(MODELS, client))
            projected = merge({'models': []}, available={slug})
            entry = next(row for row in projected['models'] if row['slug'] == slug)
            self.assertEqual(entry['display_name'], qualified.display_name)
            self.assertEqual(entry['input_modalities'], ['text', 'image', 'audio'])
            self.assertEqual(entry['context_window'], 1048576)
            self.assertEqual([row['effort'] for row in entry['supported_reasoning_levels']],
                             ['low', 'medium', 'high', 'xhigh'])
            listing = claude.models_listing()['data']
            self.assertEqual(next(row for row in listing if claude.resolve(row['id']) == slug)['display_name'],
                             qualified.display_name)
            self.assertNotIn(slug, {claude.resolve(row['id']) for row in claude.models_listing(allowed=[])['data']})
            self.assertNotIn(slug, {row['slug'] for row in merge({'models': []}, available=set())['models']})
            hidden = replace(qualified, tier='preview', listed=False)
            for client in ('codex', 'claude'):
                self.assertNotIn(hidden, models_for((hidden,), client))
            with mock.patch.object(registry, 'MODELS', (hidden,)):
                self.assertEqual(claude.models_listing()['data'], [])

    def test_hydrogen_preserves_subscription_picker_and_owner_choice(self):
        slug = 'google/gemini-4-hydrogen'
        original = {'models': [{'slug': 'gpt-6-astra', 'default_reasoning_level': 'high',
                               'model_messages': {'instructions_template': 'Owner instructions'}}]}
        without = tuple(row for row in MODELS if row.slug != slug)
        with mock.patch.object(catalogue, 'MODELS', without):
            before = merge(deepcopy(original), roster=['gpt-6-astra'])
        after = merge(deepcopy(original), roster=['gpt-6-astra'])
        self.assertEqual(after['models'][0], before['models'][0])
        self.assertEqual(after['models'][0]['slug'], 'gpt-6-astra')
        self.assertEqual(after['models'][0]['default_reasoning_level'], 'high')
        self.assertIn(slug, {row['slug'] for row in after['models']})

    def test_only_four_pinned_claude_rows_reach_picker_and_router_after_upgrade(self):
        base = {'models': [{'slug': '~anthropic/claude-opus-latest'},
                           {'slug': '~google/gemini-pro-latest'},
                           {'slug': 'gpt-6-astra'}]}
        entries = {m['slug']: m for m in merge(base)['models']}
        self.assertEqual(entries['gpt-6-astra']['slug'], 'gpt-6-astra')
        self.assertEqual(entries['gpt-6-astra']['display_name'], 'GPT-6-Astra')
        self.assertEqual({s for s in entries if 'claude-' in s}, set(PINNED_CLAUDE))
        for slug in PINNED_CLAUDE:
            with self.subTest(slug=slug):
                self.assertIsInstance(select(slug, '/responses', []), ExternalResponsesProvider)
                self.assertIn('Anthropic', entries[slug]['description'])

    def test_stale_aliases_cannot_appear_without_live_targets(self):
        self.assertEqual([m.slug for m in MODELS if m.slug.startswith('~')], [])
        stale = [{'slug': slug} for slug in RETIRED_LATEST]
        merged = {m['slug'] for m in merge({'models': stale})['models']}
        for slug in RETIRED_LATEST:
            with self.subTest(slug=slug):
                self.assertIsNone(by_slug(slug))
                self.assertNotIn(slug, merged)
        for slug in PINNED_CLAUDE:
            with self.subTest(pinned=slug):
                self.assertIn(slug, merged)

    def test_pinned_deepseek_metadata_and_verified_status(self):
        for slug, context, output, modalities, reasoning in PINNED_DEEPSEEK:
            model = by_slug(slug)
            with self.subTest(slug=slug):
                self.assertIsNotNone(model)
                self.assertEqual(model.reasoning, reasoning)
                self.assertEqual(model.context_window, context)
                self.assertEqual(model.max_output_tokens, output)
                self.assertEqual(model.modalities, modalities)
                self.assertEqual(model.tier, 'verified')
        # Old snapshots leave the picker; saved Flash sessions keep a hidden route.
        for slug in RETIRED_DEEPSEEK:
            with self.subTest(slug=slug):
                if slug in ('deepseek/deepseek-v4.1-flash', 'deepseek/deepseek-v4.1-flash-1017'):
                    self.assertFalse(by_slug(slug).listed)
                else:
                    self.assertIsNone(by_slug(slug))
                self.assertIn(slug, RETIRED_SLUGS)

    def test_retired_deepseek_snapshots_drop_from_merged_catalogue(self):
        stale = [{'slug': slug} for slug in RETIRED_DEEPSEEK]
        merged = merge({'models': stale})
        slugs = {m['slug'] for m in merged['models']}
        for slug in RETIRED_DEEPSEEK:
            self.assertNotIn(slug, slugs)
        self.assertIn('deepseek/deepseek-v4.1-flash-1214', slugs)

    def test_superseded_pinned_grok_id_retires_on_upgrade(self):
        # A machine whose catalogue still carries the superseded pin must
        # drop it rather than keep offering a row the roster retired.
        grok = by_slug(PINNED_GROK)
        self.assertEqual(grok.tier, 'verified')
        self.assertEqual(grok.schema_mode, 'json_text_root')
        self.assertEqual(grok.max_tools, 350)
        self.assertTrue(grok.drop_images)
        self.assertIsNone(by_slug(RETIRED_GROK))
        self.assertIn(RETIRED_GROK, RETIRED_SLUGS)
        merged = {m['slug'] for m in merge({'models': [{'slug': RETIRED_GROK}]})['models']}
        self.assertNotIn(RETIRED_GROK, merged)
        self.assertIn(PINNED_GROK, merged)

    def test_superseded_pinned_sonnet_id_retires_on_upgrade(self):
        sonnet = by_slug(PINNED_SONNET)
        self.assertEqual((sonnet.tier, sonnet.listed), ('verified', True))
        self.assertEqual(sonnet.display_name, 'Anthropic: Claude Sonnet 5.6 · OpenRouter')
        self.assertIsNone(by_slug(RETIRED_SONNET))
        self.assertIn(RETIRED_SONNET, RETIRED_SLUGS)
        merged = {m['slug'] for m in merge({'models': [{'slug': RETIRED_SONNET}]})['models']}
        self.assertNotIn(RETIRED_SONNET, merged)
        self.assertIn(PINNED_SONNET, merged)

    def test_superseded_pins_stay_routable_but_cannot_return_from_an_old_feed(self):
        old = ('anthropic/claude-opus-5.5', 'anthropic/claude-sonnet-5.5',
               'google/gemini-3.8-flash', 'meta/muse-ember', 'z-ai/glm-5.3')
        from ai_router import model_refresh
        stale = [replace(by_slug(slug), listed=True) for slug in old]
        merged = {r.slug: r for r in model_refresh.overlay(MODELS, stale)}
        for slug in old:
            self.assertIn(slug, RETIRED_SLUGS)
            self.assertFalse(merged[slug].listed)
            self.assertEqual(registry.upstream_id_for(merged[slug]), slug)

    def test_retired_openrouter_terra_drops_on_upgrade_and_the_subscription_row_stays(self):
        # A picker file that still lists the OpenRouter row drops it at the next
        # merge; the subscription row of the same name is untouched.
        self.assertIsNone(by_slug(RETIRED_TERRA))
        self.assertIn(RETIRED_TERRA, RETIRED_SLUGS)
        stale = {'models': [{'slug': RETIRED_TERRA}, {'slug': SUBSCRIPTION_TERRA}]}
        merged = {m['slug'] for m in merge(stale)['models']}
        self.assertNotIn(RETIRED_TERRA, merged)
        self.assertIn(SUBSCRIPTION_TERRA, merged)

    def test_fable_replacement_removes_stale_picker_and_preserves_tool_profile(self):
        slug, retired = 'anthropic/claude-fable-5.2', 'anthropic/claude-fable-5.1'
        fable = by_slug(slug)
        self.assertEqual(fable.display_name, 'Anthropic: Claude Fable 5.2 · OpenRouter')
        self.assertEqual((fable.context_window, fable.max_output_tokens), (1000000, 128000))
        self.assertEqual(fable.reasoning, ('low', 'medium', 'high', 'xhigh', 'max'))
        self.assertEqual((fable.schema_mode, fable.history_mode, fable.apply_patch),
                         ('json_text_composition', 'native', 'freeform'))
        compatibility = by_slug(retired)
        self.assertFalse(compatibility.listed)
        self.assertEqual(compatibility.upstream_id or compatibility.slug, retired)
        self.assertIn(retired, RETIRED_SLUGS)
        merged = merge({'models': [{'slug': retired}, {'slug': 'gpt-6-astra'}]})
        entries = {row['slug']: row for row in merged['models']}
        self.assertNotIn(retired, entries)
        self.assertIn(slug, entries)
        self.assertIn('gpt-6-astra', entries)

    def test_saved_fable_chats_keep_their_exact_external_model_on_both_routes(self):
        from ai_router import claude, request_context
        from tests.harness import stub_credentials
        slug = 'anthropic/claude-fable-5.1'
        context = request_context.resolve(slug, request_context.capture())
        for selector, path, content in (
                (select, '/responses', {'input': 'Continue the saved task.'}),
                (claude.select, '/v1/messages', {'messages': [
                    {'role': 'user', 'content': 'Continue the saved task.'}]})):
            with self.subTest(path=path):
                payload = {'model': slug, **content}
                adapter = selector(slug, path, catalogue=context.catalogue)
                prepared = adapter.prepare(slug, path, payload, json.dumps(payload).encode(),
                                           {}, stub_credentials(), context=context)
                self.assertEqual(json.loads(prepared.body)['model'], slug)
                self.assertEqual(prepared.provider, 'openrouter')

    def test_haiku_replacement_retires_stale_picker_row_and_preserves_reasoning(self):
        slug, retired = 'anthropic/claude-haiku-5.5', 'anthropic/claude-haiku-4.5'
        haiku = by_slug(slug)
        self.assertEqual((haiku.tier, haiku.listed), ('verified', True))
        self.assertEqual((haiku.context_window, haiku.max_output_tokens), (1000000, 128000))
        self.assertEqual(haiku.modalities, ('text', 'image'))
        self.assertIsNone(by_slug(retired))
        self.assertIn(retired, RETIRED_SLUGS)
        entries = apply(merge({'models': [{'slug': retired}]}),
                        {slug: {'reasoning': {'supported_efforts': list(haiku.reasoning)}}})
        self.assertNotIn(retired, {m['slug'] for m in entries['models']})
        entry = next(m for m in entries['models'] if m['slug'] == slug)
        self.assertEqual([r['effort'] for r in entry['supported_reasoning_levels']],
                         ['low', 'medium', 'high', 'xhigh', 'max'])
        self.assertEqual(entry['default_reasoning_level'], 'low')
        provider = select(slug, '/responses', [])
        payload = {'model': slug, 'input': [], 'reasoning': {'effort': 'low'}}
        prepared = provider.prepare(slug, '/responses', payload, b'',
                                    {'Authorization': 'Bearer subscription-test'},
                                    SimpleNamespace(key_for=lambda _pid=None: 'router-test'))
        self.assertEqual(json.loads(prepared.body)['reasoning'], {'effort': 'low'})
        self.assertEqual(prepared.headers['Authorization'], 'Bearer router-test')
        payload['reasoning']['effort'] = 'none'
        with self.assertRaises(PreparationError):
            provider.prepare(slug, '/responses', payload, b'', {}, None)
