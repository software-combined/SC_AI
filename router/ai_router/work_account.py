"""Work-account setup; the Hub owns identity, company policy and key issuance."""
import importlib.util
import json
import os
import subprocess
import sys
import threading
import uuid
from pathlib import Path

from . import key_dialog, key_store, provider_defs, state

MANUAL = object()
CANCELLED = object()
QUESTION = 'Set up OpenRouter'
INSTALL_QUESTION = 'Softcom AI is installed\n\nSet up OpenRouter to use external models.'
CHOICES = (('work', 'Use my Microsoft work account with Softcom Hub'),
           ('key', 'Enter my own OpenRouter API key'))
WORK_KEY_HOLD = (
    'Work key setup paused\n\n'
    'Softcom Hub couldn’t confirm which OpenRouter key to use for your work account. '
    'You may already have a key, or a previous setup may have stopped partway through.\n\n'
    'Ask Software Combined IT to check the OpenRouter key linked to your work email. '
    'Once they confirm access, sign in again from Providers.')


class SignInFailed(RuntimeError):
    """Fixed text only; upstream responses can contain credentials."""


class SavedKey(SignInFailed):
    """Do not offer replacement when a saved key must be kept."""


def _load(name):
    path = Path(__file__).resolve().parents[1] / 'packaging' / (name + '.py')
    spec = importlib.util.spec_from_file_location('router_work_' + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def configuration():
    """Public deployment settings ship inside the verified Router release."""
    try:
        config = json.loads(Path(__file__).with_name('work-account.json').read_text())
        if (config['tenant_id'] != 'organizations'
                or str(uuid.UUID(config['client_id'])) != config['client_id']):
            raise ValueError()
        scope_id, scope = config['scope'].removeprefix('api://').split('/')
        uuid.UUID(scope_id)
        if (not config['scope'].startswith('api://') or scope != 'Router.Provision'
                or config['provision_url'] != 'https://hub.softwarecombined.com/api/v1/router/provision'):
            raise ValueError()
        return config
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise SignInFailed('Softcom Hub sign-in is unavailable. Ask IT to check your installation.') from None


def provision(config=None, authorize=None, post=None, *, cancelled=None):
    """Return the personal inference key in memory; never save OAuth tokens."""
    config = configuration() if config is None else config
    oauth = _load('download_oauth')
    try:
        authorization = {**config, 'scope': config['scope'] + ' openid profile'}
        if cancelled and cancelled():
            return CANCELLED
        if not key_store.replacement_allowed(state.default_home(), provider_defs.OPENROUTER.id):
            raise SavedKey('A key is already saved. Softcom AI will keep it. '
                           'Choose Check setup, or contact IT if access needs attention.')
        session = (authorize(authorization) if authorize else
                   oauth.authorize(authorization, cancelled=cancelled))
        if cancelled and cancelled():
            return CANCELLED
        body = (post or oauth.post)(config['provision_url'], b'{"confirm":true}',
            {'Authorization': 'Bearer ' + session['access_token'],
             'Content-Type': 'application/json'})
        data = body['data']
        key = data['key']
        if (not isinstance(key, str) or not key.startswith('sk-or-')
                or not 30 <= len(key) <= 256
                or any(ord(char) < 33 or ord(char) > 126 for char in key)
                or data['monthlyLimitUsd'] != 50 or data['limitReset'] != 'monthly'
                or not isinstance(data['keyHash'], str) or not data['keyHash']):
            raise ValueError()
        uuid.UUID(data['workspaceId'])
        if not isinstance(data['companyId'], str) or not data['companyId']:
            raise ValueError()
        return key
    except oauth.SignInRequired as exc:
        message = {409: WORK_KEY_HOLD,
                   429: 'Work key setup is busy. Try again later.',
                   503: 'Work key setup is unavailable. Try again later.'}.get(exc.status)
        if message is None:
            message = ('This Microsoft work account does not have Router access. Contact IT.'
                       if exc.code == 'access_denied' else
                       'Microsoft sign-in did not finish. Try again or contact IT.')
        raise SignInFailed(message) from None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise SignInFailed('Softcom AI couldn’t get an OpenRouter key from Softcom Hub. '
                           'Try again or contact IT.') from None


def _ask(dialog, tool_path, platform_name, question, items, run):
    if run is None and platform_name == sys.platform:
        method = key_dialog.prompt(question, ('Continue', 'Cancel'), options=items, timeout=key_dialog.TIMEOUT_S)
        if method is not None:
            return method or CANCELLED
    if tool_path == '':
        raise OSError('No sign-in window available')
    run = run or subprocess.run
    result = run(dialog.argv(tool_path, platform_name, question, items),
                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=key_dialog.TIMEOUT_S,
                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if (platform_name.startswith('linux') and result.returncode == 1
            and 'cannot open display' in (result.stderr or '').lower()):
        raise OSError('The setup window has no display.')
    text = (result.stdout or '').strip()
    cancelled = (not text and result.returncode == 0 if platform_name == 'darwin'
                 else result.returncode == (2 if platform_name == 'win32' else 1))
    if cancelled:
        return CANCELLED
    answer = dialog.answer(platform_name, text, items)
    if result.returncode or answer is None:
        raise OSError('The setup window could not finish.')
    return answer


def _waiting(issue=None):
    """Keep cancellation responsive; a cancelled result never reaches setup."""
    native = _load('native_dialog')
    cancelled, done = threading.Event(), threading.Event()
    result = {}

    def request():
        try:
            result['key'] = issue() if issue else provision(cancelled=cancelled.is_set)
        except Exception as exc:
            result['error'] = exc
        finally:
            done.set()

    home = Path(os.environ['ROUTER_HOME']) if os.environ.get('ROUTER_HOME') else None
    def stopped(progress):
        code = progress.process.poll()
        if code is None:
            return False
        cancelled.set()
        if code not in (0, 1):
            raise SignInFailed('The sign-in window could not open. Open Softcom AI to try again.')
        return True

    try:
        with native.Progress('Sign in to Softcom Hub with your Microsoft work account in your browser. '
                             'Preparing your OpenRouter key can take '
                             'a few minutes.\n\nCancel stops setup on this computer. '
                             'A key request already sent may still finish.', home=home, themed=True) as progress:
            if stopped(progress):
                return CANCELLED
            threading.Thread(target=request, daemon=True).start()
            while not done.wait(0.1):
                if stopped(progress):
                    return CANCELLED
            if stopped(progress):
                return CANCELLED
            if 'error' in result:
                error = result['error']
                if isinstance(error, SignInFailed):
                    raise error
                raise SignInFailed('Microsoft sign-in could not finish. Try again or contact IT.')
        if progress.cancelled or cancelled.is_set():
            return CANCELLED
        return result['key']
    except (OSError, subprocess.SubprocessError):
        raise SignInFailed('The sign-in window could not open. Open Softcom AI to try again.') from None
    finally:
        cancelled.set()


def collect(tool_path, platform_name, run=None, issue=None):
    """Ask the one access question with the shared two-action chooser."""
    question = INSTALL_QUESTION if os.environ.get('ROUTER_NO_KEY_CONFIRM') == '1' else QUESTION
    method = _ask(_load('client_dialog'), tool_path, platform_name, question, CHOICES, run)
    if method is CANCELLED:
        return CANCELLED
    if method == 'key':
        return MANUAL
    key = _waiting(issue)
    if key is CANCELLED:
        return CANCELLED
    return {'key': key}


def recovery_message(reason, installed):
    heading = 'Softcom AI is installed' if installed else 'OpenRouter needs a key'
    if reason == WORK_KEY_HOLD:
        reason = ('Softcom Hub couldn’t confirm which OpenRouter key belongs to your Microsoft work account. '
                  'Ask Software Combined IT to check the key linked to your work email.')
    return heading + '\n\n' + reason + (
        '\n\nEnter your own OpenRouter API key now or add it later in Providers.')


def offer_manual(error, installed):
    text = recovery_message(str(error), installed)
    labels = ('Enter API key', 'Later')
    answer = key_dialog.prompt(text, labels)
    if answer is None:
        return _load('native_dialog').confirm_result(text, state.default_home(), labels=labels)
    return answer
