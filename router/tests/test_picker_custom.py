"""Gateway model selection and billing identities with synthetic provider lists."""
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from ai_router import availability, catalogue, claude, codex_route, errors, provider_defs, registry, routed_models
from ai_router.picker import offers, preferences, selection
from tests.fakes import FakeUpstream, install_fake
from tests.picker_fixtures import CHAT, PickerFixture
from tests.test_availability import _ok
from tests.test_model_prompt import _write_policy


class CustomPicker(PickerFixture):
    def test_crafted_default_custom_files_and_empty(self):
        before = self.models()
        self.assertEqual({r['slug'] for r in before}, {'gpt-6-astra', self.known.slug})
        self.choose('codex', 'bedrock')
        slug = offers.identifier('bedrock', CHAT)
        self.assertEqual([m['slug'] for m in self.models()], ['gpt-6-astra', slug])
        self.assertEqual([m['slug'] for m in routed_models.rows(self.home)], [slug])
        self.assertTrue(codex_route.ready(self.home))
        self.assertTrue(catalogue.check(self.home / 'mixed-models.json', available=availability.combined_ids()))
        self.choose('codex', None)
        self.assertEqual([row['slug'] for row in self.models()], ['gpt-6-astra'])
        self.assertFalse(codex_route.ready(self.home))
        self.choose('codex', 'bedrock', custom=False)
        self.assertEqual(self.models(), before)

    def test_explicit_cli_list_ignores_the_local_empty_custom_picker(self):
        self.choose('codex', None)
        for action in ('--merge', '--check'):
            subprocess.run([sys.executable, '-m', 'ai_router.catalogue', '--available', self.known.slug,
                            action, str(self.home / 'tool.json')], check=True)
        self.assertIn(self.known.slug, (self.home / 'tool.json').read_text())

    def test_custom_priorities_keep_codex_file_and_discovery_in_the_same_order(self):
        self.serve()
        path = '/picker/codex'
        doc = self.call(path)
        selected = [row['id'] for row in reversed(doc['models'])]
        self.call(path, dict(custom=True, selected=selected, revision=doc['revision']))
        direct = self.call('/models')['models']
        self.assertEqual(len(direct), len(selected))
        expected = [row['slug'] for row in direct]
        for rows in (direct, routed_models.rows(self.home), self.models()[1:]):
            self.assertEqual([r['slug'] for r in rows], expected)
            self.assertEqual([r['priority'] for r in rows], list(range(100, 100 + len(selected))))
        self.assertEqual(self.models()[0]['priority'], 1)
        saved = self.home / 'mixed-models.json'
        self.assertTrue(catalogue.check(saved, available=availability.combined_ids()))
        changed = self.models()
        changed[-1]['priority'] = changed[-2]['priority']
        saved.write_text(json.dumps({'models': changed}))
        self.assertFalse(catalogue.check(saved, available=availability.combined_ids()))

    def test_each_picker_routes_the_same_new_id_on_its_own_key(self):
        self.choose('codex', 'bedrock')
        self.choose('claude', 'openrouter')
        listing = claude.models_listing(credentials=self.credentials)['data']
        model, = listing
        self.assertIn('Preview', model['display_name'])
        cases = [('codex', offers.identifier('bedrock', CHAT), 'bedrock', '/responses'),
                 ('claude', model['id'], 'openrouter', '/v1/messages')]
        for client, alias, provider, path in cases:
            with self.subTest(client=client):
                context, adapter = self.route(client, alias)
                self.assertEqual(adapter.name, provider)
                request = {'model': alias, 'input': []} if client == 'codex' else {'model': alias, 'messages': []}
                ready = adapter.prepare(alias, path, request, json.dumps(request).encode(), {},
                                        self.credentials, context=context)
                self.assertEqual(json.loads(ready.body)['model'], CHAT)
                self.assertEqual(ready.host, provider_defs.host_for(provider, adapter.region))
                self.assertIsNone(registry.by_slug(alias))
                self.choose(client, None)
                with self.assertRaises(errors.UnknownModel):
                    self.route(client, alias)

    def test_three_keys_offer_the_same_id_without_sharing_credentials(self):
        self.enterContext(mock.patch.dict(os.environ, REFUSELESS_API_KEY='third-provider'))
        provider = provider_defs.REFUSELESS
        availability.refresh(provider.id, provider.host, 'third-provider', self.home, _urlopen=_ok(CHAT))
        recorded = install_fake(self, lambda: FakeUpstream(200, b'{"output":[],"content":[]}', []))
        self.serve()
        for name in ('claude', 'codex'):
            path = '/picker/' + name
            view = self.call(path)
            choices = [row for row in view['models'] if row['upstream'] == CHAT]
            self.assertEqual(len({row['name'] for row in choices}), 3)
            selected = offers.identifier(provider.id, CHAT)
            self.call(path, dict(revision=view['revision'], custom=True, selected=[selected]))
        claude_row, = self.call('/v1/models')['data']
        codex_row, = self.call('/models')['models']
        self.call('/test/v1/messages', dict(model=claude_row['id'], messages=[], max_tokens=10))
        self.call('/test/responses', dict(model=codex_row['slug'], input=[]))
        self.assertEqual(len(recorded), 2)
        for host, _, _, body, headers in recorded:
            self.assertEqual(host, provider.host)
            self.assertEqual(headers['Authorization'], 'Bearer third-provider')
            self.assertEqual(json.loads(body)['model'], CHAT)

    def test_policy_withdrawal_key_rotation_and_recovery(self):
        self.choose('codex', 'openrouter')
        slug = offers.identifier('openrouter', CHAT)
        self.assertEqual(self.models()[-1]['slug'], slug)
        context, adapter = self.route('codex', slug)
        with mock.patch.dict(os.environ, OPENROUTER_API_KEY='another-key'):
            with self.assertRaises(errors.UnknownModel):
                adapter.prepare(slug, '/responses', {'model': slug, 'input': []}, b'', {},
                                self.credentials, context=context)
            with self.assertRaises(errors.UnknownModel):
                self.route('codex', slug)
            self.assertFalse(codex_route.ready(self.home))
        policy = _write_policy(self.home, [self.known.slug])
        availability.sync_catalogue(self.home)
        self.assertFalse(codex_route.ready(self.home))
        self.assertEqual([row['slug'] for row in self.models()], ['gpt-6-astra'])
        with self.assertRaises(errors.UnknownModel):
            self.route('codex', slug)
        policy.unlink()
        availability.sync_catalogue(self.home)
        self.assertTrue(codex_route.ready(self.home))
        self.assertEqual(self.models()[-1]['slug'], slug)

    def test_known_rows_keep_their_protocol_and_preview_limits(self):
        bedrock = [m for m in registry.MODELS if m.provider == 'bedrock']
        ids = [registry.upstream_id_for(m) for m in bedrock]
        availability.refresh('bedrock', provider_defs.host_for('bedrock', 'us-east-1'), 'other-provider',
                             self.home, 'us-east-1', _ok(*ids))
        for client, protocol in [('codex', 'responses'), ('claude', 'messages')]:
            view = selection.view(self.home, client, None, availability.current, self.credentials)
            rows = [m for m in view.rows.values() if m.provider == 'bedrock']
            self.assertEqual(rows, [m for m in bedrock if registry.row_serves(m, protocol)])
            self.assertTrue(rows)
            self.assertTrue(all(m.tier == 'preview' and not m.listed for m in rows))
            self.assertFalse(any(key in view.selected() for key, m in view.rows.items() if m in rows))

    def test_repair_uses_current_key_and_drops_old_private_rows(self):
        self.choose('codex', 'openrouter')
        path = self.home / 'mixed-models.json'
        saved = path.read_bytes()
        availability._SNAPSHOTS.clear()
        availability._HAD_SNAPSHOT.clear()
        catalogue.seed_installed(path)
        self.assertEqual(path.read_bytes(), saved)
        with mock.patch.dict(os.environ, OPENROUTER_API_KEY='replacement'):
            catalogue.seed_installed(path)
            self.assertEqual([row['slug'] for row in self.models()], ['gpt-6-astra'])
        catalogue.seed_installed(path)
        self.assertEqual(path.read_bytes(), saved)

    def test_editor_discovery_and_reset_per_client(self):
        self.serve()
        before = self.models()
        codex, claude_path = '/picker/codex', '/picker/claude'
        for path, provider in [(codex, 'bedrock'), (claude_path, 'openrouter')]:
            doc = self.call(path)
            self.assertNotIn('test-only', json.dumps(doc))
            self.assertFalse(doc['custom'])
            self.assertEqual([m['upstream'] for m in doc['models'] if m['checked']], [self.known.slug])
            item = offers.identifier(provider, CHAT)
            self.assertIn(item, {m['id'] for m in doc['models'] if m['preview']})
            selection = dict(custom=True, selected=[item], revision=doc['revision'])
            self.assertTrue(self.call(path, selection)['applied'])
            self.call(path, dict(selection, selected=[]), status=409)
            self.assertEqual([m['id'] for m in self.call(path)['models'] if m['checked']], [item])
        shown = self.call('/models')['models']
        self.assertEqual([m['slug'] for m in shown], [offers.identifier('bedrock', CHAT)])
        row, = self.call('/v1/models')['data']
        self.assertEqual(self.route('claude', row['id'])[1].name, 'openrouter')
        doc = self.call(codex)
        saved = [m['id'] for m in doc['models'] if m['checked']]
        self.call(codex, dict(revision=doc['revision'], custom=False, selected=saved))
        self.assertEqual(self.models(), before)
        self.assertTrue(self.call(claude_path)['custom'])
        self.assertEqual([m['id'] for m in self.call(codex)['models'] if m['checked']], saved)

    def test_only_one_editor_can_save_the_same_revision(self):
        self.serve()
        path = '/picker/codex'
        revision = self.call(path)['revision']
        start = threading.Barrier(2, timeout=5)

        def save(provider):
            key = offers.identifier(provider, CHAT)
            start.wait()
            status, _ = self.call(path, dict(custom=True, selected=[key], revision=revision), status=None)
            return status, key

        with ThreadPoolExecutor(max_workers=2) as editors:
            results = dict(editors.map(save, ('openrouter', 'bedrock')))
        self.assertEqual(results.keys(), {200, 409})
        self.assertEqual(preferences.read(self.home, 'codex').selected, {results[200]})
        self.assertEqual([model['slug'] for model in self.call('/models')['models']], [results[200]])
        self.assertFalse(self.call('/picker/claude')['custom'])

    def test_editor_forbids_non_native_or_invalid_writes(self):
        self.serve()
        path = '/picker/codex'
        doc = self.call(path)
        save = dict(custom=True, selected=[], revision=doc['revision'])
        self.call('/test' + path, save, 403)
        self.call(path, save, 403, Origin='https://example.com')
        self.call(path, save, 403, Authorization='Bearer wrong')
        self.call('/picker/other', save, 403)
        self.call(path, save, 400, **{'Content-Type': 'text/plain'})
        for modified in (dict(custom=1), dict(selected=[CHAT]), dict(selected=None), dict(selected=[{}])):
            self.call(path, {**save, **modified}, 400)
        self.assertFalse(preferences.path(self.home, 'codex').exists())
        _write_policy(self.home, [])
        self.call(path, save, 409)
        self.assertFalse(self.call(path)['models'])

    def test_editor_preserves_unavailable_ticks_and_reports_incomplete_publication(self):
        self.serve()
        self.choose('codex', 'openrouter')
        path = '/picker/codex'
        availability.refresh('openrouter', 'openrouter.ai', 'test-only', self.home, _urlopen=_ok())
        doc = self.call(path)
        self.assertEqual(doc['unavailable'], 1)
        with mock.patch.object(routed_models, 'replace_json', side_effect=OSError()):
            reply = self.call(path, dict(custom=True, selected=[], revision=doc['revision']))
        self.assertEqual(reply, {'saved': True, 'applied': False})
        self.refresh()
        self.assertEqual(self.models()[-1]['slug'], offers.identifier('openrouter', CHAT))
        self.assertEqual(self.call(path)['unavailable'], 0)

    def test_loopback_turns_use_selected_provider_and_refuse_previous_aliases(self):
        recorded = install_fake(self, lambda: FakeUpstream(200, b'{"output":[],"content":[]}', []))
        self.serve()
        self.choose('codex', 'openrouter')
        self.choose('claude', 'bedrock')
        codex, = self.call('/models')['models']
        message, = self.call('/v1/models')['data']
        for app, path, body in [
            ('codex', '/test/responses', {'model': codex['slug'], 'input': []}),
            ('claude', '/test/v1/messages', {'model': message['id'], 'messages': [], 'max_tokens': 10}),
        ]:
            self.call(path, body, Authorization='Bearer client-only', Cookie='client-only')
            self.choose(app, None)
            self.call(path, body, 400)
        self.assertEqual(len(recorded), 2)
        first, second = recorded
        self.assertEqual(first[0], provider_defs.OPENROUTER.host)
        self.assertEqual(second[0], provider_defs.host_for('bedrock', 'us-east-1'))
        self.assertEqual(first[4]['Authorization'], 'Bearer test-only')
        self.assertEqual(second[4]['x-api-key'], 'other-provider')
        for _, _, _, body, headers in recorded:
            self.assertEqual(json.loads(body)['model'], CHAT)
            self.assertNotIn('client-only', json.dumps(headers))
