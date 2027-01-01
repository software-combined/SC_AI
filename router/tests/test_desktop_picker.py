"""Desktop picker controls use only the local service and isolated fixture keys."""
import json
import threading
from types import SimpleNamespace
from unittest import mock

from ai_router import state
from ai_router.picker import offers, preferences
from tests.picker_fixtures import CHAT, PickerFixture
from tests.test_native_setup import module


class DesktopPickerTests(PickerFixture):
    def setUp(self):
        super().setUp()
        self.serve()
        self.desktop = module('desktop_picker')
        self.control = module('desktop_control')
        config = dict(self.state, token='test', port=self.server.server_port)
        state.path(self.home).write_text(json.dumps(config))

    def test_save_and_reopen_both_pickers_over_loopback(self):
        for client, pid in [('codex', 'bedrock'), ('claude', 'openrouter')]:
            with self.subTest(client=client):
                change = self.desktop.Draft(self.control.picker(self.home, client))
                self.assertFalse(change.custom)
                change.custom = True
                change.query = 'NEW-chat ' + ('AWS' if pid == 'bedrock' else 'openrouter')
                match, = change.matches()
                self.assertTrue(match['preview'])
                change.selected = {match['id']}
                change.query = 'no such model'
                self.assertFalse(change.matches())
                reply = self.control.picker(self.home, client, change.change())
                self.assertEqual(reply, {'saved': True, 'applied': True})
                restored = self.desktop.Draft(self.control.picker(self.home, client))
                self.assertTrue(restored.custom)
                self.assertEqual(restored.selected, {offers.identifier(pid, CHAT)})
                with self.assertRaisesRegex(self.control.Notice, 'Reload'):
                    self.control.picker(self.home, client, change.change())
        self.assertEqual(self.call('/models')['models'][0]['slug'], offers.identifier('bedrock', CHAT))
        self.assertEqual(len(self.call('/v1/models')['data']), 1)

    def test_invalid_destinations_and_missing_or_wrong_service_credentials(self):
        with self.assertRaises(ValueError):
            self.control.picker(self.home, 'other')
        path = state.path(self.home)
        path.write_text(json.dumps({'port': self.server.server_port, 'token': 'wrong'}))
        with self.assertRaises(self.control.Notice):
            self.control.picker(self.home, 'codex')
        path.unlink()
        with self.assertRaises(self.control.Notice):
            self.control.picker(self.home, 'claude')

    def test_oversized_preference_needs_repair_not_another_save(self):
        file = preferences.path(self.home, 'codex')
        file.write_bytes(b'x' * (preferences.MAX_BYTES + 2))
        with self.assertRaisesRegex(self.control.Notice, 'file access'):
            self.control.picker(self.home, 'codex')
        self.assertEqual(file.stat().st_size, preferences.MAX_BYTES + 2)
        self.assertFalse(self.control.picker(self.home, 'claude')['custom'])

    def test_a_newer_file_survives_a_save_from_an_older_editor(self):
        client = 'claude'
        draft = self.desktop.Draft(self.control.picker(self.home, client))
        draft.custom = True
        file = preferences.path(self.home, client)
        saved = json.dumps({'custom': True, 'selected': [], 'version': 2}).encode()
        file.write_bytes(saved)
        for change in (draft.change(), None):
            with self.assertRaisesRegex(self.control.Notice, 'newer Router'):
                self.control.picker(self.home, client, change)
            self.assertEqual(file.read_bytes(), saved)
        self.assertFalse(self.control.picker(self.home, 'codex')['custom'])

    def test_offline_preview_never_writes_a_selection(self):
        sample = self.control.picker(self.home, 'codex')
        with mock.patch.object(self.desktop, 'load', side_effect=AssertionError('No service in preview')):
            editor = self.desktop.Editor(self.home, 'codex', sample)
            editor.draft.custom = True
            editor.fetch(editor.draft.change())
            self.assertIn('Saved', editor.message)
            self.assertIsNone(editor.pending)
        self.assertFalse(preferences.path(self.home, 'codex').exists())

    def test_worker_and_failure_states_never_replay_a_save(self):
        calls = []

        def request(home, client, change):
            calls.append((threading.get_ident(), change))
            if change:
                raise OSError('private diagnostic detail')
            return self.control.picker(home, client)

        service = SimpleNamespace(picker=request, Notice=self.control.Notice)
        with mock.patch.object(self.desktop, 'load', return_value=service):
            editor = self.desktop.Editor(self.home, 'claude')
            self.complete(editor)
            editor.draft.selected.clear()
            editor.fetch(editor.draft.change())
            editor.fetch(editor.draft.change())
            self.complete(editor)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(tid != threading.get_ident() for tid, _ in calls))
        self.assertIn('Reload', editor.message)
        self.assertNotIn('private', editor.message)
        self.assertIsNone(editor.draft)

    def complete(self, editor):
        pending = editor.pending
        result = pending.get(timeout=5)
        pending.put(result)
        self.assertTrue(editor.finish())
        self.assertFalse(editor.finish())

    def test_damaged_reply_offers_recovery(self):
        editor = self.desktop.Editor(self.home, 'claude', {'models': []})
        self.assertIsNone(editor.draft)
        self.assertIn('Support', editor.message)
