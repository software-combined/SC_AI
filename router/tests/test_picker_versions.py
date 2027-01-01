"""An auto-updating Crafted family and a ticked version have different lifetimes."""
import json
from unittest import mock

from ai_router import availability, claude, model_prompt, model_refresh, registry
from ai_router.picker import offers, preferences, selection
from tests.test_model_families import GROK, PIN, QWEN, family, release
from tests.picker_fixtures import CHAT, PickerFixture
from tests.test_availability import _Resp, _ok

NEXT = 'x-ai/grok-5'


class VersionTests(PickerFixture):
    def setUp(self):
        super().setUp()
        self.addCleanup(model_refresh.apply, registry.MODELS)

    def publish(self, rows):
        payload = json.dumps({'data': rows}).encode()
        availability.refresh('openrouter', 'provider.invalid', 'test-only', self.home,
                             _urlopen=lambda *a, **k: _Resp(200, payload))

    def view(self, client, allowed=None):
        return selection.view(self.home, client, allowed, availability.current, self.credentials)

    def test_default_checks_resolved_version_once_and_keeps_the_selected_pin(self):
        self.publish(family())
        for client in ('codex', 'claude'):
            view = self.view(client)
            self.assertEqual(view.selected(), {offers.identifier('openrouter', PIN)})
            self.assertNotIn(offers.identifier('openrouter', GROK), view.rows)
            preferences.save(self.home, client, view.preference, True, view.selected())
        self.publish([{'id': PIN}, *family(GROK, NEXT, 'Grok 5')])
        for client in ('claude', 'codex'):
            rows = selection.projection(self.home, client, None, availability.current, self.credentials)
            self.assertEqual([m.slug for m in rows], [PIN])
        self.assertEqual(self.models()[-1]['slug'], PIN)
        self.assertEqual(model_prompt.visible_models(self.home), [(PIN, 'SpaceXAI: Grok 4.7')])
        alias = claude.models_listing(credentials=self.credentials)['data'][0]['id']
        self.assertEqual(claude.resolve(alias), PIN)
        self.choose('codex', None, custom=False)
        self.assertEqual(self.models()[-1]['slug'], GROK)

    def test_saving_crafted_untouched_leaves_first_custom_selection_current(self):
        self.publish(family())
        self.serve()
        for client in ('codex', 'claude'):
            path = '/picker/' + client
            doc = self.call(path)
            checked = [row['id'] for row in doc['models'] if row['checked']]
            self.call(path, dict(custom=False, selected=checked, revision=doc['revision']))
            self.assertFalse(preferences.path(self.home, client).exists())
        self.publish([{'id': PIN}, *family(GROK, NEXT, 'Grok 5')])
        for client in ('codex', 'claude'):
            self.assertEqual(self.view(client).selected(), {offers.identifier('openrouter', NEXT)})

    def test_local_family_upgrade_does_not_move_either_clients_ticks(self):
        chosen = 'qwen/qwen4-max'
        self.publish([release(chosen, 'Qwen: Qwen4 Max', ('none', 'low'))])
        self.assertEqual(self.models()[-1]['slug'], QWEN)
        for client in ('codex', 'claude'):
            view = self.view(client)
            self.assertEqual(view.selected(), {offers.identifier('openrouter', chosen)})
            self.assertFalse(self.view(client, [QWEN]).rows)
            preferences.save(self.home, client, view.preference, True, view.selected())
        self.publish([release(chosen, 'Qwen: Qwen4 Max', ('none', 'low')),
                      release('qwen/qwen5-max', 'Qwen: Qwen5 Max', ('none', 'low'))])
        self.assertEqual(registry.by_slug(QWEN).upstream_id, 'qwen/qwen5-max')
        alias = claude.models_listing(credentials=self.credentials)['data'][0]['id']
        for client, model in (('codex', self.models()[-1]['slug']), ('claude', alias)):
            self.assertEqual(self.route(client, model)[0].row.upstream_id, chosen)

    def test_ticking_a_new_target_never_tracks_a_later_version(self):
        self.publish([{'id': PIN}, *family(GROK, NEXT, 'Grok 5')])
        view = self.view('codex')
        key = offers.identifier('openrouter', NEXT)
        self.assertEqual(view.selected(), {key})
        self.assertIn(offers.identifier('openrouter', PIN), view.rows)
        self.assertEqual(list(self.view('codex', [PIN]).rows), [offers.identifier('openrouter', PIN)])
        preferences.save(self.home, 'codex', view.preference, True, [key])
        availability.sync_catalogue(self.home)
        self.assertEqual(self.models()[-1]['slug'], key)
        self.publish([{'id': NEXT}, *family(GROK, 'x-ai/grok-5.1', 'Grok 5.1')])
        self.assertEqual(self.models()[-1]['slug'], key)
        self.assertEqual(registry.upstream_id_for(self.route('codex', key)[0].row), NEXT)
        self.assertFalse(model_prompt.visible_models(self.home))
        self.publish(family(GROK, 'x-ai/grok-5.1', 'Grok 5.1'))
        self.assertEqual(self.view('codex').document()['unavailable'], 1)
        self.assertEqual([m['slug'] for m in self.models()], ['gpt-6-astra'])

    def test_retired_and_ambiguous_ids_cannot_be_added_back(self):
        self.publish([{'id': name} for name in ('z-ai/glm-5.3', 'meta/muse-ember', GROK,
                                                 'x-image', 'example/new-chat')] +
                     [{'id': 'x-image', 'output_modalities': ['image']}])
        for client in ('codex', 'claude'):
            self.assertEqual([registry.upstream_id_for(row) for row in self.view(client).rows.values()
                              if row.provider == 'openrouter'], [CHAT])

    def test_both_clients_can_distinguish_two_versions_with_identical_names(self):
        ids = ('example/river-small', 'example/river-large')
        self.publish([{'id': value, 'name': 'Example: River'} for value in ids])
        selected = [offers.identifier('openrouter', value) for value in ids]
        for client in ('codex', 'claude'):
            preferences.save(self.home, client, self.view(client).preference, True, selected)
        availability.sync_catalogue(self.home)
        for rows in (self.models()[1:], claude.models_listing(credentials=self.credentials)['data']):
            self.assertEqual({m['display_name'] for m in rows},
                             {f'Example: River [{value}] · OpenRouter · Preview' for value in ids})

    def test_stale_form_cannot_cross_key_change_even_with_same_models(self):
        revision = self.view('codex').revision()
        with mock.patch.object(self.credentials, 'key_for', return_value='changed'):
            for pid, region in [('openrouter', 'global'), ('bedrock', 'us-east-1')]:
                ids = [CHAT, self.known.slug] if pid == 'openrouter' else [CHAT]
                availability.refresh(pid, 'provider.invalid', 'changed', self.home, region, _ok(*ids))
            self.assertNotEqual(revision, self.view('codex').revision())
