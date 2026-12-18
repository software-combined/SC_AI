"""Offline channel switch, recovery and feed isolation."""
import contextlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_native_setup import module


class ChannelTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.owner = module('desktop_channel')
        self.feed = self.owner.load('feed')
        self.dialog = self.enterContext(patch.object(
            self.owner.load('native_dialog'), 'confirm_result', return_value=True))
        (self.home / 'feed-serial').write_text('21\n')

    def test_round_trip_and_stale_feeds(self):
        for name, serial, new in [('beta', 0, 40), ('stable', 21, 22), ('beta', 40, 42)]:
            with self.subTest(name=name):
                result = self.owner.switch(self.home, 'channel.' + name)
                self.assertEqual(result['outcome'], 'done')
                self.assertIn('/' + name + '/', self.feed.channel_feed(self.home))
                self.assertEqual(self.feed.feed_serial(self.home), serial)
                if serial:
                    with self.assertRaises(SystemExit):
                        self.feed.check_serial(self.home, dict(serial=serial - 1))
                self.feed.record_serial(self.home, new)
                self.assertEqual(self.feed.feed_serial(self.home), new)
        self.assertFalse((self.home / 'current').exists())

    def test_interrupted_first_switch_preserves_installed_floor(self):
        atomic = self.owner.load('atomic_write')
        write = atomic.replace_text
        for stop in ('feed-serial.beta', 'channel'):
            def interrupted(path, value):
                if path.name == stop:
                    raise OSError
                write(path, value)
            with patch.object(atomic, 'replace_text', side_effect=interrupted), self.assertRaises(OSError):
                self.owner.switch(self.home, 'channel.beta')
            self.assertEqual(self.feed.feed_serial(self.home), 21)
            self.assertFalse((self.home / 'channel').exists())
        self.owner.switch(self.home, 'channel.beta')
        self.assertEqual(self.feed.feed_serial(self.home), 0)

    def test_pinned_busy_and_cancelled_never_change_channel(self):
        service = self.owner.load('service')
        for lock in ('update.lock', 'install.lock'):
            with patch.object(service, 'install_lock',
                              side_effect=lambda home, name='install.lock': contextlib.nullcontext(name != lock)):
                self.assertEqual(self.owner.switch(self.home, 'channel.beta')['outcome'], 'unavailable')
        (self.home / 'feed').write_text('custom')
        self.assertEqual(self.owner.switch(self.home, 'channel.beta')['outcome'], 'unavailable')
        self.dialog.return_value = False
        self.assertEqual(self.owner.switch(self.home, 'channel.beta')['outcome'], 'cancelled')
        names = {p.name for p in self.home.iterdir()} - {'update.lock', 'install.lock'}
        self.assertEqual(names, {'feed', 'feed-serial'})

    def test_public_documents_must_match_the_channel(self):
        for channel in ('stable', 'beta'):
            url = self.feed.FEED_URL.replace('/stable/', '/' + channel + '/')
            doc = dict(channel=channel)
            self.assertIs(self.feed.channel_document(url, doc), doc)
            for invalid in ({}, dict(channel='stable' if channel == 'beta' else 'beta')):
                with self.assertRaises(SystemExit):
                    self.feed.channel_document(url, invalid)
