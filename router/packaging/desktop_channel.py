"""Switch the scheduled update preference without installing or downgrading."""
from native_payload import load

CHANNELS = {'channel.beta': 'beta', 'channel.stable': 'stable'}


def question(target):
    label = 'Beta' if target == 'beta' else 'Main'
    note = ('Beta releases may be less stable.' if target == 'beta' else
            'Your current version stays installed until a newer Main release is available.')
    return 'Switch automatic updates to ' + label + '?\n\n' + note, ('Switch to ' + label, 'Cancel')


def confirm(home, target):
    text, labels = question(target)
    return load('native_dialog').confirm_result(text, home, labels=labels) is True


def switch(home, action):
    target = CHANNELS[action]
    if not confirm(home, target):
        return dict(outcome='cancelled')
    service = load('service')
    with service.install_lock(home, 'update.lock') as updating:
        if updating:
            with service.install_lock(home) as installing:
                if installing:
                    if (home / 'feed').exists() or (home / 'feed').is_symlink():
                        return dict(outcome='unavailable', feedback='A custom update source is active.')
                    change(home, target)
                    return dict(outcome='done', checked_update=None)
    return dict(outcome='unavailable', feedback='An update or installation is in progress. Try again shortly.')


def change(home, target):
    """With both locks held, seed once and publish the new selection last."""
    if target not in CHANNELS.values():
        raise ValueError('Unknown channel')
    active = load('update_status').channel(home)
    if active == target:
        return
    atomic = load('atomic_write')
    for name in (active, target):
        path = home / ('feed-serial.' + name)
        if path.is_symlink():
            raise ValueError('Invalid update history')
        if path.exists():
            if int(path.read_text().strip()) < 0:
                raise ValueError('Invalid update history')
        else:
            floor = load('feed').feed_serial(home) if name == active else 0
            atomic.replace_text(path, str(floor) + '\n')
    atomic.replace_text(home / 'channel', target + '\n')
