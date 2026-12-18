"""Exercise optional provider setup and picker behaviour with offline fixtures."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from urllib.error import HTTPError

from ai_router import (availability, catalogue, claude, key_dialog, key_store,
                       optional_key, provider_defs, registry)
from tests._platform import assert_owner_only
from tests.test_availability import _Resp, _user_doc
from tests.test_native_setup import module, resources

PROVIDER = provider_defs.REFUSELESS
ROWS = [row for row in registry.MODELS if row.provider == PROVIDER.id]


class OptionalProviderTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, ROUTER_HOME=str(self.home)))
        self.enterContext(mock.patch.object(availability, '_SNAPSHOTS', {}))
        self.enterContext(mock.patch.object(availability, '_HAD_SNAPSHOT', set()))
        self.enterContext(mock.patch.object(key_dialog, 'tool', return_value='dialog'))
        self.notice = self.enterContext(mock.patch.object(key_dialog, 'message'))
        self.collect = self.enterContext(mock.patch.object(
            key_dialog, 'collect', return_value={'key': 'fixture'}))
        self.opener = self.enterContext(mock.patch.object(
            key_store, '_open_without_redirects', return_value=_Resp()))
        self.path = self.home / PROVIDER.key.file

    def test_menu_starts_the_installed_dialog_without_rerunning_setup(self):
        desktop = module('desktop_model')
        menu = desktop.menu({})['menu']
        labels = dict(desktop.chooser(menu)[1])
        self.assertEqual(labels['setup.refuseless'], 'Add Refuseless key…')
        self.assertIn('setup.refuseless', module('desktop_control').ACTIONS)
        native = module('native_setup')
        source = resources(self.home / 'Resources')
        release = self.home / 'releases' / '1.0.0'
        release.mkdir(parents=True)
        (self.home / 'current').write_text(release.name)
        run = mock.Mock(return_value=mock.Mock(returncode=0))
        self.assertEqual(native._optional_key(source, self.home, run=run), 0)
        self.assertEqual(run.call_args.args[0][1:], ['-m', 'ai_router.optional_key'])
        self.assertEqual(run.call_args.kwargs['cwd'], release)

    def test_menu_collects_just_the_optional_key_once(self):
        self.assertNotIn(PROVIDER, provider_defs.required_external_defs())
        self.assertEqual(optional_key.main(), 0)
        self.collect.assert_called_once_with('dialog', provider_id=PROVIDER.id)
        self.assertEqual(self.opener.call_args.args[0].full_url, PROVIDER.key_info_url)
        self.assertEqual(self.path.read_text().strip(), 'fixture')
        assert_owner_only(self, self.path)
        self.assertEqual(list(self.home.iterdir()), [self.path])
        self.assertNotIn('fixture', str(self.notice.call_args))
        self.assertEqual(optional_key.main(), 2)
        self.collect.assert_called_once()

    def test_add_selected_provider_keeps_other_keys_and_rejects_subscription(self):
        self.assertEqual(optional_key.main('openai'), 1)
        self.collect.assert_not_called()
        self.assertEqual(optional_key.main(provider_defs.BEDROCK.id), 0)
        self.collect.assert_called_once_with('dialog', provider_id=provider_defs.BEDROCK.id)
        self.opener.assert_not_called()
        self.assertFalse(self.path.exists())
        self.assertEqual((self.home / provider_defs.BEDROCK.key.file).read_text().strip(), 'fixture')
        self.assertEqual(optional_key.main(provider_defs.BEDROCK.id), 2)
        self.collect.assert_called_once()

    def test_cancel_denial_and_redirect_do_not_save_or_echo(self):
        self.collect.return_value = None
        self.assertEqual(optional_key.main(), 2)
        self.opener.assert_not_called()
        self.collect.return_value = {'key': 'fixture'}
        for status in (302, 401):
            self.opener.side_effect = HTTPError('', status, 'private', {}, None)
            self.assertEqual(optional_key.main(), 2)
            self.assertFalse(self.path.exists())
            self.assertNotIn('fixture', str(self.notice.call_args))
            self.assertNotIn('private', str(self.notice.call_args))

    def test_only_registered_upstream_ids_from_the_right_key_survive(self):
        row = ROWS[0]
        self.opener.side_effect = [_Resp(), _Resp(body=_user_doc(row.upstream_id, 'unknown'))]
        snap = availability.refresh(PROVIDER.id, PROVIDER.host, 'fixture', self.home)
        self.assertEqual(snap['models'], {row.slug})
        self.assertEqual([call.args[0].full_url for call in self.opener.call_args_list],
                         [PROVIDER.key_info_url, 'https://' + PROVIDER.host + '/v1/models'])
        self.opener.side_effect = HTTPError('', 403, 'private', {}, None)
        self.assertIsNone(availability.refresh(PROVIDER.id, PROVIDER.host, 'fixture', self.home))
        self.assertFalse(availability.combined_ids())
        self.assertEqual(self.opener.call_count, 3)

    def test_worker_notices_first_key_and_removal_without_restart(self):
        key = mock.Mock(side_effect=[None, 'fixture', LookupError()])
        self.opener.side_effect = [_Resp(), _Resp(body=_user_doc(ROWS[0].upstream_id))]
        with mock.patch.object(availability.threading, 'Thread') as thread, \
             mock.patch.object(availability.time, 'sleep', side_effect=[None, None, StopIteration]) as sleep:
            availability.start(PROVIDER.id, lambda: PROVIDER.host, key, self.home)
            self.opener.assert_not_called()
            with self.assertRaises(StopIteration):
                thread.call_args.kwargs['target']()
        self.assertLess(sleep.call_args_list[0].args[0], availability.REFRESH_INTERVAL_S)
        self.assertEqual(self.opener.call_count, 2)
        self.assertIsNone(availability.current(PROVIDER.id))
        self.assertIsNone(availability.restore(self.home, PROVIDER.id, 'fixture'))

    def test_preview_is_hidden_and_approved_models_need_availability_and_policy(self):
        self.assertEqual(len(ROWS), 9)
        candidate = next(row for row in ROWS if not row.listed)
        ids = {candidate.slug}
        with mock.patch.object(availability, 'combined_ids', return_value=ids):
            self.assertFalse(claude.models_listing(allowed=ids)['data'])
        self.assertFalse(catalogue._visible_rows('codex', ids, available=ids)[0])
        ids = {row.slug for row in ROWS if row.listed}
        self.assertTrue(ids)
        for available, policy, expected in ((None, ids, set()), (set(), ids, set()),
                                            (ids, set(), set()), (ids, ids, ids)):
            with mock.patch.object(availability, 'combined_ids', return_value=available):
                data = claude.models_listing(allowed=policy)['data']
                self.assertEqual({item['id'] for item in data},
                                 {claude.claude_alias(slug) for slug in expected})
                visible, _ = catalogue._visible_rows('codex', policy, available=available)
                self.assertEqual({row.slug for row in visible}, expected)
