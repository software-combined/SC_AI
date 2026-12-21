"""Check native popups on a disposable desktop with synthetic data only."""
import json
import subprocess
import sys
import time

from PIL import ImageChops
from desktop_preview import load, sample


def _wait_for_window(popup, name, pump):
    """Allow a cold PowerShell start without counting it as time to paint."""
    api = load('windows_native').Native()
    start = time.monotonic()
    while time.monotonic() - start < 20:
        pump()
        if popup.poll() is not None:
            raise RuntimeError('Dialog exited early / ' + name)
        if any(pid == popup.pid for _, pid in api.windows(visible=True)):
            print(f'{name} window after {time.monotonic() - start:.2f}s', flush=True)
            return
        time.sleep(.1)
    raise ValueError('No PowerShell window / ' + name)


def popup_shot(out, name, argv, grab, pump):
    time.sleep(.6)
    before = grab()
    check_open = name == 'tray' and sys.platform == 'linux'
    with subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE if check_open else subprocess.DEVNULL,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as popup:
        try:
            if name == 'tray':
                facts = sample()
                facts['update'].update(latest_known_version='1.7.1', required_action='update')
                doc = dict(load('desktop_pages').tray(facts), open_menu=True)
                popup.stdin.write((json.dumps(doc) + '\n').encode())
                popup.stdin.flush()
            elif sys.platform == 'win32':
                _wait_for_window(popup, name, pump)
            start = time.monotonic()
            for attempt in range(12):
                time.sleep(.5)
                if popup.poll() is not None:
                    raise RuntimeError('Dialog exited early / ' + name)
                image = grab()
                # Exclude desktop bars and small variations around shadows.
                margin = {'darwin': round(image.width / 52), 'win32': 48}.get(sys.platform, 0)
                area = (0, margin, image.width, image.height - margin)
                delta = ImageChops.difference(image.crop(area), before.crop(area)).convert('L')
                box = delta.point(lambda p: 255 if p > 24 else 0).getbbox()
                if box and box[2] - box[0] > (150 if name == 'tray' else 200) and box[3] - box[1] > 85 and attempt >= 3:
                    shot = image.crop(area).crop(box)
                    if shot.width > image.width * .85 or shot.height > image.height * .85:
                        raise ValueError('Cannot isolate dialog / ' + name)
                    shot.save(out / ('tray.png' if name == 'tray' else 'dialog-' + name + '.png'))
                    print(f'{name} captured after {time.monotonic() - start:.2f}s', flush=True)
                    break
            else:
                raise ValueError(f'No visible dialog / {name} (last change bounds {box})')
        finally:
            popup.kill()
        if check_open and sum(json.loads(line).get('action') == 'app.overview' for line in popup.stdout) != 2:
            raise ValueError('Expected one open command for each of the two tray activations')
