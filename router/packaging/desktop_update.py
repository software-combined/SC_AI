"""Install an update on request, and say in plain words what it is doing or waiting for."""
from native_payload import load, succeeded

WAIT_S = 600  # A background update downloads and installs within this time on an ordinary connection.
AGAIN = 'Softcom AI tries again by itself within 4 hours. To try now, open About and choose Check now.'
UNSAFE = 'The download did not pass its safety check, so it was not installed.'
PROBLEMS = {
    'feed_unreachable': 'Softcom AI could not reach the update service. Check your internet connection.',
    'feed_invalid': UNSAFE, 'feed_serial': UNSAFE, 'feed_untrusted': UNSAFE, 'feed_signature': UNSAFE,
    'bundle_checksum': UNSAFE, 'bundle_invalid': UNSAFE,
    'installer_timeout': 'The last update took too long and stopped.',
}
UNFINISHED = 'The last update did not finish.'
# The installer's own reason, and what it means for the person. The first match wins.
DEFERRED = (
    ('required Windows files', 'Windows did not let Softcom AI replace some of its files. '
     'They were probably still in use, so nothing was changed.'),
    ('recover the saved Claude profile', 'Softcom AI must first restore your saved Claude profile. '
     'Choose Change connection for Claude in Harnesses, then update again.'),
    ('service paused', 'The background service is stopped. Choose Start in Settings, then update again.'),
    ('Softcom AI was removed', 'Softcom AI was removed from this computer. Run its installer to add it again.'),
    ('did not activate', 'The new version did not start, so the previous version is still in use.'),
)
LOCKS = (('update.lock', 'another update check is in progress',
          'Softcom AI is already updating in the background. Waiting for that to finish. '
          'It usually takes a few minutes.'),
         ('install.lock', 'another router operation is in progress',
          'Softcom AI is finishing another change, such as a repair or a new connection. '
          'The update starts straight after it.'))


def busy(home):
    """Why a change cannot start yet, and what to do."""
    with load('service').install_lock(home, 'update.lock') as free:
        what = 'finishing another change' if free else 'installing or checking for an update in the background'
    return 'Softcom AI is ' + what + '. This usually takes a few minutes. Try again after that.'


def problem(update):
    """The reason for a pending retry, from the saved update facts."""
    if update.get('last_error'):
        return PROBLEMS.get(update['last_error'], UNFINISHED)
    if update.get('missed_scheduled_checks') is True:
        return 'No check has finished for more than 8 hours. The computer may have been asleep or offline.'
    return UNFINISHED


def _failed(home):
    """The installer reported an error. Its saved facts say why and whether Repair is needed."""
    try:
        update = load('diagnostics')._status_document(home).get('update') or {}
    except (Exception, SystemExit):
        update = {}
    if update.get('required_action') == 'repair':
        return 'The update did not finish and needs a repair. Open Support and choose Repair.'
    return problem(update).replace('The last update', 'The update') + ' ' + AGAIN


def install(home, start, say, notice):
    """Run the installer. Wait for a background update instead of refusing, and return the closing message."""
    service = load('service')
    before = service.current_version(home)
    for _ in range(3):
        say('Downloading and installing the update. This can take a few minutes. '
            'This window closes and opens again when it is ready.')
        result = start()
        if service.current_version(home) != before and result.returncode == 0:
            break
        if result.returncode:
            raise notice(_failed(home))
        output = result.stdout or ''
        if any(line.startswith('skipping ') for line in output.splitlines()):
            raise notice('This version failed to install three times, so Softcom AI stopped trying. '
                         'Open Support and choose Repair.')
        if succeeded(result):
            break
        lock = next((row for row in LOCKS if row[1] in output), None)
        if not lock:
            reason = next((text for words, text in DEFERRED if words in output), UNFINISHED)
            raise notice(reason + ('' if 'update again' in reason or 'installer' in reason else ' ' + AGAIN))
        name, _, waiting = lock
        say(waiting)
        with service.install_lock(home, name, wait=WAIT_S) as free:
            if not free:
                raise notice('The other change is still running after 10 minutes. You can keep using Softcom AI. '
                             'If nothing has changed in an hour, open Support and choose Repair.')
        if service.current_version(home) != before:
            break  # The background update already installed it.
    else:
        raise notice(busy(home))
    now = service.current_version(home)
    return ('Update finished. You now have version ' if now != before else
            'There was nothing newer to install. You have version ') + now + '.'
