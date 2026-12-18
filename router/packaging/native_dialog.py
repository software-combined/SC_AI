"""Native setup dialogs; the dialog owner draws them with at most two actions."""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loader  # noqa: E402


def _load(name):
    return loader.load(Path(__file__).with_name(name + '.py'))


dialog = _load('client_dialog')
platform = _load('claude_desktop_platform')


def choose(question, options, run=subprocess.run, *, labels=('Continue', 'Cancel')):
    if dialog.desktop_home is not None:
        answer = dialog.desktop_prompt().show(dialog.desktop_home, question, labels, options=options)
        if answer is not None:
            return answer or None
    tool = dialog.tool()
    if not tool:
        raise OSError('The setup window is unavailable.')
    result = run(dialog.argv(tool, sys.platform, question, options, labels=labels),
                 capture_output=True, text=True, timeout=300,
                 **({'creationflags': 0x08000000} if sys.platform == 'win32' else {}))
    return dialog.answer(sys.platform, result.stdout, options) if result.returncode == 0 else None


def message(text, home=None):
    """An unacknowledged information notice must not fail completed setup."""
    try:
        try:
            return platform.show_message(text, sys.platform, home=home)
        except FileNotFoundError:
            return platform.show_message(text, sys.platform)
    except subprocess.TimeoutExpired:
        return False


def confirm(text, home=None):
    try:
        return platform.confirm(text, sys.platform, home=home)
    except FileNotFoundError:
        return platform.confirm(text, sys.platform)


def confirm_result(text, home=None, run=subprocess.run, *, labels=('Continue', 'Cancel')):
    """True means the offered action, False the safe action, None no presentation."""
    answer = dialog.desktop_answer(text, labels)
    if answer is not None:
        return answer
    if sys.platform == 'win32' and home is not None:
        try:
            return platform._windows_dialogs.show(text, home, True, run, labels=labels)
        except FileNotFoundError:
            pass  # First setup has no retained helper; keep the existing styled dialog.
        except (OSError, subprocess.SubprocessError):
            return None
    tool = dialog.tool(home=home)
    if not tool or (sys.platform.startswith('linux') and not (
            os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'))):
        return None
    try:
        result = platform._dialog(text, sys.platform, True, run, tool, detailed=True, labels=labels)
    except (OSError, subprocess.SubprocessError):
        return None
    stdout, stderr = result.stdout or '', result.stderr or ''
    if sys.platform == 'darwin':
        if result.returncode == 0 and 'button returned:' + labels[0] in stdout:
            return True
        if result.returncode == 1 and re.search(r'\(-128\)\s*$', stderr):
            return False
    elif sys.platform == 'win32':
        markers = [line for line in stdout.splitlines() if line.startswith('SCG_ROUTER_DIALOG_RESULT=')]
        if result.returncode == 0 and markers == ['SCG_ROUTER_DIALOG_RESULT=accept']:
            return True
        if result.returncode == 1 and markers == ['SCG_ROUTER_DIALOG_RESULT=cancel']:
            return False
    elif result.returncode == 0:
        return True
    elif result.returncode == 1 and not stderr.strip():
        return False
    return None


class Progress:
    """Keep Cancel available without terminating an in-progress service swap.

    Removal passes an OK button instead: closing the window never stops removal.
    """
    def __init__(self, text=None, button='Cancel', *, home=None, themed=False):
        self.themed = themed
        self.process = None
        self.home = home
        self.cancelled = False
        self.text = text or ('Setting up Softcom Router\n\nThis can take a few minutes. '
                             'Cancel closes setup after the current step finishes.')
        self.button = button

    def __enter__(self):
        text, labels = self.text, (self.button,)
        if self.themed or dialog.desktop_home is not None:
            home = self.home or dialog.desktop_home or Path.home() / '.codex/mixed-model-router'
            self.process = dialog.desktop_prompt().progress(home, text, self.button)
            if self.process is not None:
                return self
        if sys.platform == 'win32' and self.home is not None:
            try:
                self.process = platform._windows_dialogs.progress(self.home, text, self.button)
                return self
            except FileNotFoundError:
                pass  # The fresh-install path still has the styled script window.
        if sys.platform in ('darwin', 'win32'):
            args = dialog.notice_argv(text, sys.platform, False, labels)
        else:
            args = dialog.zenity(dialog.tool(), 'progress', text, '--pulsate', '--auto-close',
                                 '--cancel-label=' + self.button)
        self.process = subprocess.Popen(args, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, stdin=subprocess.PIPE,
                                        **({'creationflags': 0x08000000} if sys.platform == 'win32' else {}))
        return self

    def __exit__(self, *_):
        self.cancelled = self.process.poll() is not None
        if self.process.poll() is None:
            self.process.terminate()
        else:
            self.cancelled = True
        try:
            self.process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.communicate()
