"""Work sign-in preserves identity and keeps credentials out of UI commands."""
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

from ai_router import key_dialog, key_prompt, provider_defs, work_account

KEY = 'sk-or-v1-' + 'synthetic-key-for-offline-testing-only'


def issued():
    return {'data': {'key': KEY, 'keyHash': 'synthetic-hash',
                    'companyId': 'example',
                    'workspaceId': '00000000-0000-0000-0000-000000000001',
                    'monthlyLimitUsd': 50, 'limitReset': 'monthly'}}


class ProvisionTests(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(mock.patch.dict(os.environ, {'ROUTER_HOME': home}))

    def test_cancelled_signin_never_calls_provisioning_endpoint(self):
        post, authorize = mock.Mock(), mock.Mock()
        checks = iter((False, True))
        self.assertIs(work_account.provision(authorize=authorize, post=post,
            cancelled=lambda: next(checks)), work_account.CANCELLED)
        post.assert_not_called()

    def test_signed_in_person_is_only_issuance_input(self):
        post = mock.Mock(return_value=issued())
        authorize = mock.Mock(return_value={'access_token': 'synthetic-access',
                                            'refresh_token': 'synthetic-refresh'})
        config = work_account.configuration()
        self.assertTrue(config['scope'].endswith('/Router.Provision'))
        self.assertEqual(work_account.provision(authorize=authorize, post=post), KEY)
        self.assertEqual(authorize.call_args.args[0],
                         {**config, 'scope': config['scope'] + ' openid profile'})
        self.assertEqual(config['tenant_id'], 'organizations')
        url, body, headers = post.call_args.args
        self.assertEqual(url, config['provision_url'])
        self.assertEqual(json.loads(body), {'confirm': True})
        self.assertEqual(headers['Authorization'], 'Bearer synthetic-access')
        self.assertNotIn('synthetic-refresh', str(post.call_args))

    def test_sign_in_rejects_personal_account_and_arbitrary_authorities(self):
        config = work_account.configuration()
        for authority in ('common', 'consumers', 'example.invalid/collect'):
            with self.subTest(authority), mock.patch('pathlib.Path.read_text',
                    return_value=json.dumps({**config, 'tenant_id': authority})):
                with self.assertRaises(work_account.SignInFailed):
                    work_account.configuration()

    def test_wrong_budget_and_invalid_credential_responses_are_refused(self):
        for field, value in (('monthlyLimitUsd', 100), ('limitReset', 'daily'),
                             ('workspaceId', 'wrong'), ('companyId', ''),
                             ('keyHash', ''), ('key', KEY + '\n')):
            with self.subTest(field):
                response = issued()
                response['data'][field] = value
                with self.assertRaises(work_account.SignInFailed) as raised:
                    work_account.provision(authorize=lambda _: {'access_token': 'synthetic'},
                                           post=lambda *_: response)
                self.assertNotIn(KEY, str(raised.exception))

    def test_redirects_cannot_relay_access_token_or_provider_key(self):
        oauth = work_account._load('download_oauth')
        request = mock.Mock()
        with self.assertRaises(oauth.SignInRequired):
            oauth._NoRedirects().redirect_request(request, None, 307, '', {},
                                                  'https://example.invalid/collect')

    def test_upstream_errors_do_not_reach_dialogs(self):
        with self.assertRaises(work_account.SignInFailed) as raised:
            work_account.provision(authorize=mock.Mock(side_effect=OSError(KEY)))
        self.assertNotIn(KEY, str(raised.exception))

    def test_provisioning_hold_and_outage_have_actionable_fixed_messages(self):
        oauth = work_account._load('download_oauth')
        for status, expected in ((409, 'OpenRouter key linked to your work email'),
                                 (429, 'busy'), (503, 'unavailable')):
            with self.subTest(status), mock.patch.object(work_account, '_load', return_value=oauth):
                post = mock.Mock(side_effect=oauth.SignInRequired('download_unavailable', status))
                with self.assertRaises(work_account.SignInFailed) as raised:
                    work_account.provision(authorize=lambda _: {'access_token': 'synthetic'}, post=post)
                self.assertIn(expected, str(raised.exception))


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(work_account, '_waiting',
            side_effect=lambda issue=None: (issue or work_account.provision)()))

    def collect(self, platform, responses, issue=None):
        calls = []
        def run(argv, **kwargs):
            calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, responses.pop(0), '')
        fields = work_account.collect('/dialog', platform, run,
                                       issue=issue or (lambda: KEY))
        return fields, calls

    def test_staff_flow_on_each_platform_uses_no_key_input_or_key_arguments(self):
        for platform in ('darwin', 'win32', 'linux'):
            with self.subTest(platform):
                fields, calls = self.collect(platform, ['Use my Microsoft work account with Softcom Hub'])
                self.assertEqual(fields, {'key': KEY})
                self.assertEqual(len(calls), 1, 'the access question is the only question')
                commands = str(calls)
                self.assertIn('Set up OpenRouter', commands)
                self.assertNotIn('subscription', commands.lower())
                self.assertNotIn('write for you', commands)
                self.assertNotIn(KEY, commands)
                self.assertNotIn('add-password', commands)
                self.assertNotIn('hidden answer', commands)
                self.assertIn('Cancel', commands)
                self.assertIn('router-icon.png', commands)

    def test_manual_choice_preserves_existing_key_setup(self):
        fields, _ = self.collect('darwin', ['Enter my own OpenRouter API key'])
        self.assertIs(fields, work_account.MANUAL)

    def test_cancel_does_not_issue_a_key(self):
        for platform, code in (('darwin', 0), ('win32', 2), ('linux', 1)):
            issue = mock.Mock()
            run = lambda *a, **k: subprocess.CompletedProcess([], code, '', '')
            self.assertIs(work_account.collect('/dialog', platform, run, issue),
                          work_account.CANCELLED)
            issue.assert_not_called()

    def test_failed_dialog_does_not_issue_a_key(self):
        issue = mock.Mock()
        run = lambda *a, **k: subprocess.CompletedProcess([], 3, '', 'synthetic failure')
        with self.assertRaises(OSError):
            work_account.collect('/dialog', 'linux', run, issue)
        issue.assert_not_called()

    def test_headless_linux_preserves_the_existing_browser_fallback(self):
        run = mock.Mock(return_value=subprocess.CompletedProcess([], 1, '',
            'Gtk-WARNING: cannot open display'))
        fallback = mock.Mock(return_value=True)
        with mock.patch.object(work_account, 'provision') as issue:
            result = key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                tool_path='/dialog', platform_name='linux', run=run,
                opener=fallback, work=True)
        self.assertEqual(result, 3)
        fallback.assert_called_once_with('http://127.0.0.1:1/t/setup/n')
        issue.assert_not_called()

    def test_denied_sign_in_returns_control_to_the_key_window(self):
        run = mock.Mock(return_value=subprocess.CompletedProcess([], 0,
            'Use my Microsoft work account with Softcom Hub', ''))
        issue = mock.Mock(side_effect=work_account.SignInFailed('Contact IT.'))
        with self.assertRaises(work_account.SignInFailed):
            work_account.collect('/dialog', 'darwin', run, issue)
        self.assertEqual(run.call_count, 1)

    def test_setup_can_continue_with_manual_key_after_work_sign_in_failure(self):
        with mock.patch.object(work_account, 'collect', side_effect=work_account.SignInFailed(
                work_account.WORK_KEY_HOLD)) as issue, \
                mock.patch.object(key_dialog, 'prompt', return_value=True) as ask, \
                mock.patch.object(key_dialog, 'collect', return_value={'key': KEY}) as manual, \
                mock.patch.object(key_dialog, 'message') as message, \
                mock.patch.object(key_prompt, 'submit', return_value=(200, {'ok': True})) as submit:
            url = 'http://127.0.0.1:1/t/setup/n'
            self.assertEqual(key_prompt.run_window(url, tool_path='/dialog', work=True, confirm=False), 0)
        issue.assert_called_once()
        manual.assert_called_once()
        submit.assert_called_once_with(url, {'key': KEY}, opener=None)
        message.assert_not_called()
        text, labels = ask.call_args.args
        self.assertIn('Softcom Router is installed', text)
        self.assertIn('Microsoft work account', text)
        self.assertIn('OpenRouter API key', text)
        self.assertEqual(labels, ('Enter API key', 'Later'))

    def test_later_and_protected_saved_keys_never_submit_or_repeat_sign_in(self):
        for error, result in ((work_account.SignInFailed('Unavailable'), 2), (work_account.SavedKey('Saved'), 1)):
            with mock.patch.object(work_account, 'collect', side_effect=error) as issue, \
                    mock.patch.object(key_dialog, 'prompt', return_value=False) as ask, \
                    mock.patch.object(key_dialog, 'message'), mock.patch.object(key_prompt, 'submit') as submit:
                self.assertEqual(key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                    tool_path='/dialog', work=True), result)
            self.assertEqual(ask.call_count, int(result == 2))
            issue.assert_called_once()
            submit.assert_not_called()

    def test_rejected_hub_key_can_be_replaced_before_any_save(self):
        with mock.patch.object(work_account, 'collect', return_value={'key': KEY}) as issue, \
                mock.patch.object(key_dialog, 'prompt', return_value=True), \
                mock.patch.object(key_dialog, 'collect', return_value={'key': 'synthetic-only'}), \
                mock.patch.object(key_prompt, 'submit', side_effect=[(422, {}), (200, {'ok': True})]) as submit:
            self.assertEqual(key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                tool_path='/dialog', work=True, confirm=False), 0)
        issue.assert_called_once()
        self.assertEqual([c.args[1]['key'] for c in submit.call_args_list], [KEY, 'synthetic-only'])

    def test_managed_local_failure_does_not_repeat_browser_sign_in(self):
        with mock.patch.object(work_account, 'collect', return_value={'key': KEY}) as issue, \
             mock.patch.object(key_dialog, 'message') as message, \
             mock.patch.object(key_prompt, 'submit', return_value=(503, {'ok': False})):
            self.assertEqual(key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                tool_path='/dialog', platform_name='linux', work=True), 1)
        issue.assert_called_once()
        self.assertNotIn('Your work key is ready', message.call_args.args[1])

    def test_work_key_confirmation_follows_success_and_names_only_the_sign_in(self):
        with mock.patch.object(work_account, 'collect', return_value={'key': KEY}), \
             mock.patch.object(key_dialog, 'message') as message, \
             mock.patch.object(key_prompt, 'submit', return_value=(200, {'ok': True})):
            self.assertEqual(key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                tool_path='/dialog', platform_name='linux', work=True), 0)
        self.assertEqual(message.call_args.args[1],
                         'You are signed in. Your work key is saved on this computer.')

    def test_managed_key_uses_the_existing_setup_submission(self):
        fields = {'key': KEY}
        with mock.patch.object(work_account, 'collect', return_value=fields), \
             mock.patch.object(key_dialog, 'message'), \
             mock.patch.object(key_dialog, 'collect') as manual, \
             mock.patch.object(key_prompt, 'submit', return_value=(200, {'ok': True})) as submit:
            result = key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                tool_path='/dialog', platform_name='linux', work=True)
        self.assertEqual(result, 0)
        submit.assert_called_once_with('http://127.0.0.1:1/t/setup/n', fields, opener=None)
        manual.assert_not_called()

    def test_other_providers_keep_their_existing_key_dialog(self):
        other = next(d.id for d in provider_defs.external_defs() if d.id != 'openrouter')
        with mock.patch.object(work_account, 'collect') as managed, \
             mock.patch.object(key_dialog, 'collect', return_value=None):
            self.assertEqual(key_prompt.run_window('http://127.0.0.1:1/t/setup/n',
                tool_path='/dialog', platform_name='linux', work=True, provider_id=other), 2)
        managed.assert_not_called()

    def test_work_key_never_goes_to_a_host_hidden_in_a_loopback_url(self):
        for url in ('http://127.0.0.1:80@example.invalid/t/setup/n',
                    'http://127.0.0.1:1/t/setup/n?redirect=elsewhere',
                    'https://example.invalid/t/setup/n',
                    'http://127.0.0.1:0/t/setup/n'):
            with self.subTest(url), mock.patch.object(work_account, 'collect') as issue:
                self.assertEqual(key_prompt.run_window(url, tool_path='/dialog', work=True), 1)
                issue.assert_not_called()


class ChooserWindowTests(unittest.TestCase):
    def test_access_chooser_starts_without_a_console_window(self):
        dialog, seen = mock.Mock(), {}
        dialog.argv.return_value = ['chooser']

        def run(argv, **kwargs):
            seen.update(kwargs)
            return subprocess.CompletedProcess(argv, 1, stdout='', stderr='')
        with self.assertRaises(OSError):
            work_account._ask(dialog, None, 'win32', 'How do you want to connect?', ['a', 'b'], run)
        self.assertEqual(seen['creationflags'], getattr(subprocess, 'CREATE_NO_WINDOW', 0))


if __name__ == '__main__':
    unittest.main()
