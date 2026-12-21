"""Native startup and visible pixels are separate requirements."""
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, Mock, patch

from tests.loading import load


class WindowsDialogCaptureTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(sys.modules, PIL=Mock(), desktop_preview=Mock()):
            self.capture = load('tools/desktop_dialog_capture.py')
        self.capture.sys = Mock(platform='win32')
        self.capture.subprocess = MagicMock()
        self.child = self.capture.subprocess.Popen.return_value.__enter__.return_value
        self.child.pid = 77
        self.child.poll.return_value = None
        self.api = self.capture.load.return_value.Native.return_value
        self.elapsed = 0
        self.capture.time = Mock(sleep=self.advance, monotonic=lambda: self.elapsed)
        self.frame = Mock(width=1280, height=800)
        self.shot = self.frame.crop.return_value.crop.return_value
        self.shot.width, self.shot.height = 217, 135
        self.bounds = self.capture.ImageChops.difference.return_value.convert.return_value.point.return_value.getbbox

    def advance(self, seconds):
        self.elapsed += seconds

    def run_capture(self):
        self.capture.popup_shot(Path('gallery'), 'channel', ['powershell'], lambda: self.frame, Mock())

    def test_slow_start_still_needs_visible_pixels(self):
        self.api.windows.side_effect = lambda visible: [(1, 77)] if self.elapsed >= 8 else [(2, 88)]
        self.bounds.side_effect = lambda: (0, 0, 217, 135) if self.elapsed >= 9 else None
        self.run_capture()
        self.shot.save.assert_called_once_with(Path('gallery/dialog-channel.png'))
        self.child.kill.assert_called_once()

    def test_other_process_cannot_satisfy_startup(self):
        self.api.windows.return_value = [(1, 88)]
        self.bounds.return_value = (0, 0, 217, 135)
        with self.assertRaisesRegex(ValueError, 'window.*channel'):
            self.run_capture()
        self.child.kill.assert_called_once()
        self.shot.save.assert_not_called()

    def test_hidden_window_still_fails_after_twelve_frames(self):
        self.api.windows.return_value = [(1, 77)]
        self.bounds.return_value = None
        with self.assertRaisesRegex(ValueError, 'No visible dialog'):
            self.run_capture()
        self.assertEqual(self.bounds.call_count, 12)
        self.shot.save.assert_not_called()
        self.child.kill.assert_called_once()

    def test_early_exit_fails_without_waiting_for_pixels(self):
        self.child.poll.return_value = 1
        with self.assertRaisesRegex(RuntimeError, 'exited early'):
            self.run_capture()
        self.bounds.assert_not_called()
        self.child.kill.assert_called_once()
