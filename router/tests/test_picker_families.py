"""Cold selectors must see the same approved family, label and grant as the running service."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from ai_router import (availability, catalogue, codex_route, model_prompt, model_refresh, registry,
                       routed_models, snapshot_store, state)
from tests.harness import tmp_home
from tests.test_availability import _Resp, _ok
from tests.test_model_refresh import _row
from tests.test_model_families import GROK, PIN, family
from tests.test_model_prompt import _write_policy


class SavedFamilyTests(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.path = self.home / 'mixed-models.json'
        state.path(self.home).write_text(json.dumps({'openai_mode': 'none', 'openai_models': []}))
        self.enterContext(mock.patch.dict(os.environ, OPENROUTER_API_KEY='fixture'))
        self.enterContext(mock.patch.object(availability, '_SNAPSHOTS', {}))
        self.enterContext(mock.patch.object(availability, '_HAD_SNAPSHOT', set()))
        self.addCleanup(model_refresh.apply, registry.MODELS)
        self.publish('5')
        self.live = self.path.read_bytes()
        self.cold()

    def publish(self, version, context=450000):
        rows = [{'id': PIN}, *family(GROK, 'x-ai/grok-' + version, 'SpaceXAI: Grok ' + version)]
        rows[-1]['context_length'] = context
        blob = json.dumps({'data': rows}).encode()
        availability.refresh('openrouter', 'provider.invalid', 'fixture', self.home,
                             _urlopen=lambda *a, **k: _Resp(200, blob))

    def cold(self):
        model_refresh.apply(model_refresh.BUNDLED)
        availability._SNAPSHOTS.clear()
        availability._HAD_SNAPSHOT.clear()

    def test_repair_and_switch_keep_the_family_without_mutating_the_serving_registry(self):
        for flag in ('--merge', '--check'):
            subprocess.run([sys.executable, '-m', 'ai_router.catalogue', flag, str(self.path)],
                           check=True, capture_output=True)
            self.assertEqual(self.path.read_bytes(), self.live)
        self.assertTrue(codex_route.ready(self.home))
        self.assertEqual(model_prompt.visible_models(self.home), [(GROK, 'SpaceXAI: Grok 5')])
        self.assertIsNone(registry.by_slug(GROK))
        self.assertIsNone(availability.current())

    def test_new_switch_process_rechecks_key_and_resolves_saved_families(self):
        self.assert_cold_access(GROK)

    def assert_cold_access(self, slug):
        code = """
import sys
from ai_router import codex_route, registry
print(codex_route.ready(sys.argv[1]), registry.by_slug(sys.argv[2]) is None)
"""
        for key, expected in (('fixture', 'True True'), ('changed', 'False True')):
            result = subprocess.run([sys.executable, '-c', code, str(self.home), slug],
                                    capture_output=True, text=True, check=True,
                                    env=dict(os.environ, OPENROUTER_API_KEY=key))
            self.assertEqual(result.stdout.strip(), expected)

    def test_a_different_key_or_grant_never_inherits_the_alias(self):
        with mock.patch.dict(os.environ, OPENROUTER_API_KEY='other'):
            self.assertFalse(codex_route.ready(self.home))
            self.assertFalse(model_prompt.visible_models(self.home))
        _write_policy(self.home, [PIN])
        self.assertFalse(codex_route.ready(self.home))
        rows = catalogue.seed_installed(self.path)['models']
        self.assertEqual([row['slug'] for row in rows], [PIN])
        self.assertIsNone(registry.by_slug(GROK))

    def test_check_rejects_an_alias_that_no_longer_has_a_target(self):
        saved = json.loads(self.live)['models'][0]
        self.assertEqual(saved['slug'], GROK)
        registry_rows = [row for row in registry.MODELS if row.slug != GROK]
        doc = catalogue.merge({'models': []}, available={PIN}, source=registry_rows)
        self.assertTrue(any(row['slug'] == PIN for row in doc['models']))
        doc['models'].append(saved)
        self.path.write_text(json.dumps(doc))
        self.assertFalse(catalogue.check(self.path, available={PIN}, source=registry_rows))

    def test_only_validated_bindings_can_be_recovered(self):
        file = snapshot_store.path(self.home)
        cache = json.loads(file.read_bytes())
        cache['targets'][GROK]['slug'] = 'different/family'
        file.write_text(json.dumps(cache))
        self.assertFalse(codex_route.ready(self.home))
        self.assertEqual([m['slug'] for m in catalogue.seed_installed(self.path)['models']], [PIN])

    def test_switch_waits_for_the_external_file_to_catch_up_with_the_family(self):
        state.path(self.home).write_text(json.dumps({'openai_mode': 'subscription', 'openai_models': []}))
        for version, context in [('5.1', 450000), ('5.1', 32000)]:
            with mock.patch.object(routed_models, 'sync', side_effect=OSError('busy')):
                self.publish(version, context)
            self.assertFalse(codex_route.ready(self.home))
            self.cold()
            self.assertFalse(codex_route.ready(self.home))
            with mock.patch.object(catalogue, 'merge_file', side_effect=OSError('busy')):
                self.publish(version, context)
            self.assertTrue(codex_route.ready(self.home))
            self.cold()
            self.assertTrue(codex_route.ready(self.home))

    def test_switch_ignores_unrelated_catalogue_text_and_order(self):
        path = self.home / routed_models.NAME
        doc = json.loads(path.read_bytes())
        row, = doc['models']
        row.update(priority=999, model_messages={'instructions_template': 'One client only'})
        path.write_text(json.dumps(doc))
        self.assertTrue(codex_route.ready(self.home))

    def test_same_alias_new_version_invalidates_an_install_in_progress(self):
        first = snapshot_store.path(self.home).read_bytes()
        self.publish('5.1')
        current = self.path.read_bytes()
        last = snapshot_store.path(self.home).read_bytes()
        self.cold()
        snapshot_store.path(self.home).write_bytes(first)
        self.path.write_bytes(self.live)
        merge = catalogue.merge

        def overlap(*args, **kwargs):
            doc = merge(*args, **kwargs)
            snapshot_store.path(self.home).write_bytes(last)
            return doc

        with mock.patch.object(catalogue, 'merge', overlap):
            catalogue.seed_installed(self.path)
        self.assertEqual(self.path.read_bytes(), current)

    def test_valid_feed_addition_survives_switch_doctor_and_repair(self):
        slug = 'example/feed-only'
        added = dict(_row(slug), display_name='Example: New · OpenRouter', priority=700)
        feed = self.home / model_refresh.CACHE_NAME
        feed.write_text(json.dumps([added]))
        model_refresh.apply_fetched(model_refresh.cached_models(self.home))
        availability.refresh('openrouter', 'provider.invalid', 'fixture', self.home, _urlopen=_ok(PIN, slug))
        expected = self.path.read_bytes()
        self.assertEqual({r['slug'] for r in json.loads(expected)['models']}, {PIN, slug})
        self.cold()
        self.assert_cold_access(slug)
        self.assertIn(slug, dict(model_prompt.visible_models(self.home)))
        release = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, str(release / 'packaging/catalogue_check.py'),
                        str(self.home), str(release)], capture_output=True, check=True)
        catalogue.seed_installed(self.path)
        self.assertEqual(self.path.read_bytes(), expected)
        self.assertIsNone(registry.by_slug(slug))
        _write_policy(self.home, [PIN])
        self.assertFalse(codex_route.ready(self.home))
        self.assertEqual([row['slug'] for row in catalogue.seed_installed(self.path)['models']], [PIN])

    def test_a_withdrawn_feed_model_cannot_survive_as_a_subscription_row(self):
        slug = 'example/removed'
        row, = model_refresh.validate(json.dumps([_row(slug)]))
        old = catalogue.external_entry(row)
        self.path.write_text(json.dumps({'models': [old]}))
        state.path(self.home).write_text(json.dumps({'openai_models': ['gpt-6-astra']}))
        doc = catalogue.seed_installed(self.path)
        self.assertEqual([r['slug'] for r in doc['models']], ['gpt-6-astra', GROK])
        doc['models'].append(old)
        self.path.write_text(json.dumps(doc))
        available, rows = availability.picker_scope(self.home)
        self.assertFalse(catalogue.check(self.path, available=available, source=rows))
