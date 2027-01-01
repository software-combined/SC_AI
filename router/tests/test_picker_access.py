"""The two file connections must never restore choices that access just removed."""
import json
import os
import subprocess
import sys
import unittest
from dataclasses import replace
from unittest import mock

from ai_router import (atomic_write, availability, availability_scope, catalogue, registry, routed_models, setup,
                       snapshot_store, state, subscription_discovery)
from ai_router.credentials import Credentials
from tests.harness import get, start_server, tmp_home
from tests.test_availability import _ok
from tests.test_routed_models import _denied, _down
from tests.test_model_prompt import _write_policy


class PickerAccessTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(availability, '_SNAPSHOTS', {}))
        self.enterContext(mock.patch.object(availability, '_HAD_SNAPSHOT', set()))
        self.home = tmp_home(self)
        self.path = self.home / 'mixed-models.json'
        self.state = {'openai_models': [], 'openai_mode': 'none'}
        state.path(self.home).write_text(json.dumps(self.state))
        self.models = [m.slug for m in catalogue._visible_rows('codex', None)[0]]
        self.key = 'fixture'

    def refresh(self, models):
        return availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_ok(*models))

    def visible(self):
        rows = json.loads(self.path.read_bytes())['models']
        return [r['slug'] for r in rows if r['visibility'] == 'list']

    def test_dedicated_external_file_is_loadable_and_recovers_without_a_phantom_subscription(self):
        self.refresh(self.models)
        before = self.path.read_bytes()
        self.refresh([])
        self.assertFalse(self.visible())
        self.assertEqual(json.loads(self.path.read_bytes())['models'], list(routed_models.rows(self.home)))
        self.assertTrue(catalogue.check(self.path, available=set()))
        self.state.update(openai_mode='subscription', openai_models=['gpt-6-astra'])
        state.path(self.home).write_text(json.dumps(self.state))
        self.refresh([])
        self.assertEqual([r['slug'] for r in json.loads(self.path.read_bytes())['models']], ['gpt-6-astra'])
        self.state['openai_mode'] = 'none'
        state.path(self.home).write_text(json.dumps(self.state))
        self.refresh(self.models)
        self.assertEqual(self.path.read_bytes(), before)

    def test_setup_does_not_reveal_a_restricted_model(self):
        self.refresh(self.models)
        _write_policy(self.home, [])
        with mock.patch.object(availability, 'current_key', return_value=None):
            self.assertTrue(setup._finish_setup(self.state, self.home))
        self.assertFalse(self.visible())

    def test_setup_and_live_pickers_require_both_running_and_current_policy(self):
        self.refresh(self.models)
        server = start_server(dict(self.state, port=0, token='test', allowed_models=self.models[:1]),
                              credentials=Credentials({}, self.home, env={}))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def key(home, provider):
            return self.key if provider == 'openrouter' else None

        with mock.patch.object(subscription_discovery, 'fetch_native', return_value=()), \
                mock.patch.object(availability, 'current_key', key), \
                mock.patch.object(availability.key_store, '_open_without_redirects', _ok(*self.models)):
            for policy, expected in (([], []), (self.models, self.models[:1]), (self.models[1:], [])):
                _write_policy(self.home, policy)
                self.assertTrue(setup._finish_setup(server.state, self.home))
                self.assertEqual(self.visible(), expected)
                routed = [row['slug'] for row in routed_models.rows(self.home) if row['visibility'] == 'list']
                self.assertEqual(routed, expected)
                with get(server.server_port, '/test/models') as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual([m['slug'] for m in json.load(response)['models']], expected)

    def test_keyless_worker_and_retry_cannot_expand_the_other_providers_policy(self):
        self.refresh(self.models)
        snapshot_store.write(self.home, 'bedrock', 'old', 'us-east-1', ())
        with mock.patch.object(availability.threading, 'Thread') as thread, \
                mock.patch.object(routed_models, 'sync', side_effect=PermissionError('busy')):
            availability.start('bedrock', lambda: None, lambda: None, self.home, allowed=[])
        self.assertFalse(self.visible())
        with mock.patch.object(availability.time, 'sleep', side_effect=[None, StopIteration]):
            with self.assertRaises(StopIteration):
                thread.call_args.kwargs['target']()
        self.assertFalse(any(row['visibility'] == 'list' for row in routed_models.rows(self.home)))
        self.assertTrue(availability.combined_ids())

    def test_damaged_policy_leaves_both_files_without_choices(self):
        self.refresh(self.models)
        for content in (b'\xff', b'[' * 4000):
            path = _write_policy(self.home, self.models)
            path.write_bytes(content)
            availability.sync_catalogue(self.home)
            self.assertFalse(self.visible())
            self.assertFalse(any(r['visibility'] == 'list' for r in routed_models.rows(self.home)))
            path.unlink()
            self.refresh(self.models)
            self.assertTrue(self.visible())

    def test_installer_merge_honours_policy_and_saved_key_result(self):
        for available, policy in (([], self.models), (self.models[:1], self.models), (self.models, [])):
            with self.subTest(available=len(available), allowed=len(policy)):
                self.refresh(available)
                _write_policy(self.home, policy)
                for action in ('--merge', '--check'):
                    subprocess.run([sys.executable, '-m', 'ai_router.catalogue', action, str(self.path)],
                                   check=True, capture_output=True, env=dict(os.environ, OPENROUTER_API_KEY=self.key))
                self.assertEqual(self.visible(), [s for s in available if s in policy])

    def test_rejected_key_stays_hidden_across_update_and_offline_restart(self):
        self.refresh(self.models)
        availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_denied)
        self.assertFalse(self.visible())
        subprocess.run([sys.executable, '-m', 'ai_router.catalogue', '--merge', str(self.path)],
                       check=True, capture_output=True, env=dict(os.environ, OPENROUTER_API_KEY=self.key))
        self.assertFalse(self.visible())
        availability._HAD_SNAPSHOT.clear()
        availability.restore(self.home, 'openrouter', self.key)
        availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_down)
        self.assertEqual(availability.combined_ids(), frozenset())
        self.assertFalse(self.visible())
        self.refresh(self.models)
        self.assertCountEqual(self.visible(), self.models)

    def test_region_change_does_not_reuse_a_different_region_during_an_outage(self):
        self.refresh(self.models)
        availability.refresh('openrouter', 'eu.openrouter.ai', self.key, self.home, 'eu', _down)
        self.assertFalse(self.visible())
        self.assertIsNone(availability.current())

    def test_offline_restart_reapplies_policy_to_the_restored_key_list(self):
        self.refresh(self.models)
        availability._SNAPSHOTS.clear()
        availability._HAD_SNAPSHOT.clear()
        _write_policy(self.home, [])
        availability.restore(self.home, 'openrouter', self.key)
        availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_down)
        self.assertFalse(self.visible())
        self.assertFalse(any(r['visibility'] == 'list' for r in routed_models.rows(self.home)))

    def test_failed_mixed_write_cannot_leave_old_external_choices(self):
        self.refresh(self.models)
        with mock.patch.object(catalogue, 'merge_file', side_effect=OSError('full')):
            self.refresh([])
        self.assertFalse(any(r['visibility'] == 'list' for r in routed_models.rows(self.home)))
        availability.sync_catalogue(self.home)
        self.assertFalse(self.visible())

    def test_last_key_loss_retries_incomplete_picker_writes_until_both_succeed(self):
        def poll():
            availability.key_missing(self.home, 'openrouter', availability.begin_refresh('openrouter'))

        for module, method in ((catalogue, 'merge_file'), (routed_models, 'sync')):
            with self.subTest(method=method):
                self.refresh(self.models)
                with mock.patch.object(module, method, side_effect=PermissionError('busy')):
                    poll()
                    self.assertFalse(availability.combined_ids())
                with mock.patch.object(routed_models, 'refresh_files', wraps=routed_models.refresh_files) as writes:
                    poll()
                    poll()
                    writes.assert_called_once()
                self.assertFalse(self.visible())
                self.assertFalse(any(r['visibility'] == 'list' for r in routed_models.rows(self.home)))

    def test_late_responses_cannot_overwrite_a_newer_provider_result(self):
        for opener in (_ok(*self.models), _denied, _down):
            def late(request, timeout):
                self.refresh(self.models[:1])
                return opener(request, timeout)

            availability.refresh('openrouter', 'openrouter.ai', 'previous', self.home, _urlopen=late)
            self.assertEqual(self.visible(), self.models[:1])
            self.assertEqual(availability.combined_ids(), set(self.models[:1]))
            self.assertEqual(snapshot_store.read(self.home)['models'], set(self.models[:1]))

    def test_failed_snapshot_write_does_not_restore_old_access_on_restart(self):
        self.refresh(self.models)
        with mock.patch.object(snapshot_store, 'write', return_value=False):
            self.refresh([])
        self.assertFalse(self.visible())
        availability._SNAPSHOTS.clear()
        availability._HAD_SNAPSHOT.clear()
        availability.restore(self.home, 'openrouter', self.key)
        self.assertEqual(availability.combined_ids(), frozenset())

    def test_live_rejection_outweighs_a_cache_that_could_not_be_deleted(self):
        self.refresh(self.models)
        with mock.patch.object(snapshot_store, 'clear', return_value=False):
            availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_denied)
        self.assertEqual(availability.effective_ids(self.home, self.key), frozenset())

    def test_rejection_before_first_success_survives_an_offline_restart(self):
        with mock.patch.object(routed_models, 'sync', side_effect=PermissionError('busy')):
            availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_denied)
        availability._HAD_SNAPSHOT.clear()
        self.assertEqual(availability_scope.saved_scope(self.home, self.key, 'global', 'openrouter')[0], frozenset())
        availability.restore(self.home, 'openrouter', self.key)
        availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_down)
        self.assertEqual(availability.combined_ids(), frozenset())
        self.assertFalse(self.visible())

    def test_key_loss_invalidates_a_pass_that_has_not_yet_fetched(self):
        self.refresh(self.models)
        earlier = availability.begin_refresh('openrouter')
        availability.key_missing(self.home, 'openrouter', availability.begin_refresh('openrouter'))
        opener = mock.Mock(side_effect=_ok(*self.models))
        availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=opener, ticket=earlier)
        opener.assert_not_called()
        self.assertFalse(self.visible())
        self.assertIsNone(snapshot_store.read(self.home))
        self.assertEqual(availability.combined_ids(), frozenset())

    def test_boot_without_the_previous_key_retires_both_files_before_the_timer(self):
        for rejected in (False, True):
            self.refresh(self.models)
            if rejected:
                availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_denied)
            availability._SNAPSHOTS.clear()
            availability._HAD_SNAPSHOT.clear()
            with mock.patch.object(availability.threading, 'Thread'):
                availability.start('openrouter', lambda: 'openrouter.ai', lambda: None, self.home)
            self.assertEqual(availability.combined_ids(), frozenset())
            self.assertFalse(self.visible())
            self.assertFalse(any(row['visibility'] == 'list' for row in routed_models.rows(self.home)))
            self.assertIsNone(snapshot_store.read(self.home))

    def test_bad_snapshot_cannot_abort_startup_or_restore_old_ids(self):
        self.refresh(self.models)
        path = snapshot_store.path(self.home)
        doc = json.loads(path.read_bytes())
        for bad in ('[' * 4000, json.dumps(dict(doc, fetched_at=10**380)), json.dumps(dict(doc, fetched_at=True))):
            path.write_text(bad)
            availability._SNAPSHOTS.clear()
            availability._HAD_SNAPSHOT.clear()
            self.assertIsNone(availability.restore(self.home, 'openrouter', self.key))
            self.assertEqual(availability.combined_ids(), frozenset())

    def test_install_rereads_access_if_the_running_service_wrote_a_new_list(self):
        for owner, method in ((atomic_write, '_replace'), (os, 'replace')):
            with self.subTest(step=method):
                self._overlap(owner, method)

    def _overlap(self, owner, method):
        self.refresh(self.models)
        original = getattr(owner, method)
        writes = []

        def overlap(tmp, path, *args, **kwargs):
            if path == self.path:
                writes.append(path)
                if len(writes) == 1:
                    self.refresh([])
                    self.assertFalse(self.visible())
                    self.assertFalse(any(r['visibility'] == 'list' for r in routed_models.rows(self.home)))
            return original(tmp, path, *args, **kwargs)

        with mock.patch.dict(os.environ, OPENROUTER_API_KEY=self.key), mock.patch.object(owner, method, overlap):
            catalogue.seed_installed(self.path)
        self.assertGreaterEqual(len(writes), 3)
        self.assertFalse(self.visible())

    def test_cached_ids_must_still_belong_to_the_provider(self):
        foreign = next(m.slug for m in catalogue.MODELS if m.provider != 'openrouter')
        snapshot_store.write(self.home, 'openrouter', availability.key_fingerprint(self.key), 'global',
                             [self.models[0], foreign])
        with mock.patch.dict(os.environ, OPENROUTER_API_KEY=self.key):
            self.assertEqual(availability_scope.installed_scope(self.home)[1], {self.models[0]})
        availability.restore(self.home, 'openrouter', self.key)
        self.assertEqual(availability.combined_ids(), {self.models[0]})
        changed = replace(registry.by_slug(self.models[0]), provider=registry.by_slug(foreign).provider)
        with mock.patch.object(registry, 'MODELS', (changed,)):
            self.assertEqual(availability.combined_ids(), frozenset())
            self.assertEqual(availability.effective_ids(self.home, self.key), frozenset())

    def test_blocked_cache_removal_cannot_restore_old_access_if_replacement_works(self):
        self.refresh(self.models)
        path = snapshot_store.path(self.home)
        unlink = type(path).unlink

        def busy(target, *args, **kwargs):
            if target == path:
                raise PermissionError('busy')
            return unlink(target, *args, **kwargs)

        with mock.patch.object(type(path), 'unlink', busy):
            availability.refresh('openrouter', 'openrouter.ai', self.key, self.home, _urlopen=_denied)
        availability._SNAPSHOTS.clear()
        availability._HAD_SNAPSHOT.clear()
        self.assertIsNone(availability.restore(self.home, 'openrouter', self.key))
        self.assertEqual(availability.combined_ids(), frozenset())
