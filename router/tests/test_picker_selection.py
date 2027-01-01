"""Local preferences survive restarts, access changes and interrupted writes."""
import json
import os
import stat
from unittest import mock

from ai_router import atomic_write, availability, model_refresh, registry
from ai_router.picker import offers, preferences, selection
from tests._platform import unix_only
from tests.picker_fixtures import CHAT, PickerFixture
from tests.test_availability import _ok, _Resp
from tests.test_model_families import GROK, PIN, family
from tests.test_model_prompt import _write_policy
from tests.test_model_refresh import _row


class SelectionTests(PickerFixture):
    def view(self, client='codex', policy=None):
        return selection.view(self.home, client, policy, availability.current, self.credentials)

    def test_missing_is_crafted_and_empty_custom_is_a_deliberate_choice(self):
        self.assertIsNone(selection.projection(self.home, 'codex', None))
        self.assertEqual(self.view().selected(), {offers.identifier('openrouter', self.known.slug)})
        self.choose('codex', None)
        self.assertEqual(selection.projection(self.home, 'codex', None), ())
        self.assertIsNone(selection.projection(self.home, 'claude', None))

    def test_choices_with_the_same_provider_and_name_show_the_exact_id(self):
        ids = ['example/river-small', 'example/river-large']
        data = [{'id': value, 'name': 'Example: River'} for value in ids]
        body = json.dumps({'data': data}).encode()
        availability.refresh('openrouter', 'provider.invalid', 'test-only', self.home,
                             _urlopen=lambda *a, **k: _Resp(200, body))
        rows = self.view().document()['models']
        self.assertEqual({row['name'] for row in rows if row['upstream'] in ids},
                         {f'Example: River [{value}] · OpenRouter' for value in ids})

    def test_requests_only_build_previews_for_selected_models(self):
        self.choose('codex', 'bedrock')
        with mock.patch.object(offers.Offer, 'preview', autospec=True, side_effect=offers.Offer.preview) as build:
            row, = selection.projection(self.home, 'codex', None, availability.current, self.credentials)
        self.assertEqual(row.provider, 'bedrock')
        self.assertEqual(build.call_count, 1)

    def test_only_save_opaque_choices_and_never_return_key_material(self):
        revision = self.view().revision()
        self.choose('claude', 'bedrock')
        file = preferences.path(self.home, 'claude')
        if os.name != 'nt':
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
        contents = file.read_text()
        self.assertEqual(set(json.loads(contents)), {'custom', 'selected'})
        self.assertNotIn(CHAT, contents)
        for pid, key in (('openrouter', 'test-only'), ('bedrock', 'other-provider')):
            for secret in (key, availability.current(pid)['key']):
                self.assertNotIn(secret, contents + json.dumps(self.view('claude').document()))
        self.assertEqual(self.view().revision(), revision)
        model, = selection.projection(self.home, 'claude', None)
        self.assertEqual((model.provider, registry.upstream_id_for(model)), ('bedrock', CHAT))

    def test_edit_conflict_and_write_failure_preserve_the_whole_file(self):
        old = self.view().preference
        self.choose('codex', 'openrouter')
        current = self.view().preference
        with self.assertRaises(atomic_write.ConcurrentChange):
            preferences.save(self.home, 'codex', old, True, [])
        with mock.patch.object(atomic_write, '_replace', side_effect=PermissionError('busy')):
            with self.assertRaises(PermissionError):
                preferences.save(self.home, 'codex', current, False, [])
        self.assertEqual(self.view().preference, current)

    def test_damaged_file_hides_choices_and_can_be_replaced_explicitly(self):
        file = preferences.path(self.home, 'codex')
        for contents in (b'{', b'[' * 1400, b'{"custom": true, "selected":["scg-custom/wrong"]}', b'\xff'):
            with self.subTest(contents=contents[:12]):
                file.write_bytes(contents)
                self.assertEqual(selection.projection(self.home, 'codex', None), ())
                view = self.view()
                self.assertTrue(view.document()['damaged'])
                self.assertFalse(view.selected())
                self.assertEqual(file.read_bytes(), contents)
                preferences.save(self.home, 'codex', view.preference, False, [])
                self.assertIsNone(selection.projection(self.home, 'codex', None))

    def test_newer_settings_are_neither_applied_nor_replaced(self):
        self.choose('codex', 'openrouter')
        file = preferences.path(self.home, 'codex')
        future = dict(json.loads(file.read_bytes()), version=2, groups=['example'])
        before = json.dumps(future).encode()
        file.write_bytes(before)
        with self.assertRaises(OSError):
            preferences.save(self.home, 'codex', preferences.read(self.home, 'codex'), False, [])
        with self.assertRaises(OSError):
            self.view()
        self.assertEqual(selection.projection(self.home, 'codex', None), ())
        self.assertEqual(file.read_bytes(), before)

    def test_two_names_for_one_file_hide_both_lists_and_block_even_an_open_editor(self):
        self.choose('codex', 'openrouter')
        first = preferences.path(self.home, 'codex')
        second = preferences.path(self.home, 'claude')
        previous = self.view().preference
        second.hardlink_to(first)
        for client in ('codex', 'claude'):
            self.assertEqual(selection.projection(self.home, client, None), ())
            with self.assertRaises(OSError):
                self.view(client)
            with self.assertRaises(OSError):
                preferences.save(self.home, client, preferences.read(self.home, client), False, [])
        with self.assertRaises(OSError):
            preferences.save(self.home, 'codex', previous, True, [])
        self.assertTrue(first.samefile(second))
        self.assertEqual(first.read_bytes(), previous.source)

    def test_incomplete_read_cannot_overwrite_a_file_or_enable_previews(self):
        file = preferences.path(self.home, 'codex')
        file.write_bytes(b'x' * (preferences.MAX_BYTES + 10))
        self.assertEqual(selection.projection(self.home, 'codex', None), ())
        with self.assertRaises(OSError):
            self.view()
        with self.assertRaises(OSError):
            preferences.save(self.home, 'codex', preferences.read(self.home, 'codex'), False, [])
        self.assertEqual(file.stat().st_size, preferences.MAX_BYTES + 10)
        file.unlink()
        self.assertFalse(self.view().preference.custom)

    @unix_only
    def test_a_linked_preference_never_copies_or_replaces_the_other_clients_list(self):
        self.choose('claude', 'openrouter')
        target = preferences.path(self.home, 'claude')
        before = target.read_bytes()
        file = preferences.path(self.home, 'codex')
        file.symlink_to(target)
        self.assertEqual(selection.projection(self.home, 'codex', None), ())
        with self.assertRaises(OSError):
            self.view()
        self.assertTrue(file.is_symlink())
        self.assertEqual(target.read_bytes(), before)

    def test_managed_and_running_policy_must_both_admit_a_choice(self):
        target = offers.identifier('openrouter', CHAT)
        _write_policy(self.home, [self.known.slug, target])
        self.assertEqual(set(self.view(policy=[target]).rows), {target})
        self.assertFalse(self.view(policy=[]).rows)
        self.assertEqual(set(self.view().rows), {target, offers.identifier('openrouter', self.known.slug)})
        _write_policy(self.home, [self.known.slug])
        self.assertFalse(self.view(policy=[target]).rows)

    def test_cached_models_only_follow_the_key_that_returned_them(self):
        self.choose('codex', 'openrouter')
        with mock.patch.dict(os.environ, OPENROUTER_API_KEY='rotated'):
            self.assertFalse(selection.projection(self.home, 'codex', None))
        self.assertTrue(selection.projection(self.home, 'codex', None))
        original = self.view().revision()
        self.refresh()
        self.assertEqual(original, self.view().revision())
        availability.refresh('openrouter', 'provider.invalid', 'test-only', self.home, _urlopen=_ok())
        self.assertEqual(self.view().document()['unavailable'], 1)
        self.assertEqual(selection.projection(self.home, 'codex', None), ())
        self.refresh()
        self.assertEqual(original, self.view().revision())

    def test_cold_and_live_defaults_select_the_same_exact_family_version(self):
        self.addCleanup(model_refresh.apply, registry.MODELS)
        newer = 'x-ai/grok-5'
        rows = [{'id': PIN}, *family(GROK, newer, 'SpaceXAI: Grok 5')]
        body = json.dumps({'data': rows}).encode()
        availability.refresh('openrouter', 'provider.invalid', 'test-only', self.home,
                             _urlopen=lambda *a, **kw: _Resp(200, body))
        clients = ('codex', 'claude')
        live = {c: self.view(c).selected() for c in clients}
        model_refresh.apply(model_refresh.BUNDLED)
        for client in clients:
            self.assertEqual(live[client], {offers.identifier('openrouter', newer)})
            self.assertEqual(selection.view(self.home, client, None).selected(), live[client])
            self.assertFalse(selection.view(self.home, client, [GROK]).selected())
            pin = {offers.identifier('openrouter', PIN)}
            self.assertEqual(selection.view(self.home, client, [PIN]).selected(), pin)
            preferences.save(self.home, client, preferences.read(self.home, client), True, pin)
            self.assertEqual(selection.view(self.home, client, None).selected(), pin)
        self.assertIsNone(registry.by_slug(GROK))

    def test_feed_exact_rows_keep_the_same_identity_during_offline_repair(self):
        saved = registry.MODELS
        self.addCleanup(model_refresh.apply, saved)
        slug = 'example/feed-only'
        extra = dict(_row(slug), display_name='Example: Feed · OpenRouter', priority=700)
        (self.home / model_refresh.CACHE_NAME).write_text(json.dumps([extra]))
        model_refresh.apply_fetched(model_refresh.cached_models(self.home))
        availability.refresh('openrouter', 'provider.invalid', 'test-only', self.home, _urlopen=_ok(slug))
        selected = offers.identifier('openrouter', slug)
        for client in ('codex', 'claude'):
            view = self.view(client)
            self.assertEqual(view.rows[selected].slug, slug)
            preferences.save(self.home, client, view.preference, True, [selected])
        model_refresh.apply(saved)
        for client in ('codex', 'claude'):
            row, = selection.projection(self.home, client, None)
            self.assertEqual((row.slug, row.tier), (slug, 'verified'))
            self.assertIsNone(registry.by_slug(slug))
