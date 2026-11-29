"""Run the spend companion's offline browser logic tests in the core suite."""
import shutil
import subprocess
import unittest
from pathlib import Path


NODE = shutil.which('node')


@unittest.skipUnless(NODE, 'thread spend browser logic tests require Node')
class ThreadSpendUiTests(unittest.TestCase):
    def test_display_and_refresh_contract(self):
        script = Path(__file__).with_name('thread_spend_ui.test.mjs')
        result = subprocess.run([NODE, '--test', str(script)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
