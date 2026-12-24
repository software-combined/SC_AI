"""Plan 105 Stage 1: one runtime lock, validated offline.

Missing/duplicate targets, bad digests, table drift, and unpinned entries
fail closed. Check the shipped pins against the archive inventory and the
release verifier without downloading a runtime or touching a staff machine.
"""
import copy
import json
import unittest
from pathlib import Path

from tests.loading import load

ROOT = Path(__file__).resolve().parents[1]


def _load():
    return load(ROOT / 'packaging' / 'runtime_lock.py', 'router_runtime_lock')


runtime_lock = _load()


def _doc():
    return json.loads((ROOT / 'packaging' / 'runtime.lock').read_text())


class RuntimeLockTests(unittest.TestCase):
    def test_shipped_lock_validates(self):
        doc = runtime_lock.validate(_doc())
        self.assertEqual(len(doc['targets']), 6)

    def test_missing_targets_fails_closed(self):
        doc = _doc()
        del doc['targets']
        with self.assertRaises(SystemExit):
            runtime_lock.validate(doc)

    def test_duplicate_target_fails_closed(self):
        doc = _doc()
        doc['targets'].append(copy.deepcopy(doc['targets'][0]))
        with self.assertRaisesRegex(SystemExit, 'duplicates target'):
            runtime_lock.validate(doc)

    def test_unsupported_target_fails_closed(self):
        doc = _doc()
        entry = copy.deepcopy(doc['targets'][0])
        entry.update({'os': 'linux', 'cpu': 'arm32'})
        doc['targets'].append(entry)
        with self.assertRaisesRegex(SystemExit, 'unsupported target'):
            runtime_lock.validate(doc)

    def test_missing_field_fails_closed(self):
        doc = _doc()
        del doc['targets'][0]['sha256']
        with self.assertRaisesRegex(SystemExit, 'missing field'):
            runtime_lock.validate(doc)

    def test_unpinned_entry_refuses_to_provision(self):
        entry = copy.deepcopy(_doc()['targets'][0])
        entry.update(url='', sha256='')
        self.assertFalse(runtime_lock.provisionable(entry))
        entry.update(url='https://example.invalid/r.tar.gz',
                     sha256='0' * 64)
        self.assertTrue(runtime_lock.provisionable(entry))

    def test_shipped_lock_is_fully_pinned(self):
        for entry in _doc()['targets']:
            self.assertTrue(runtime_lock.provisionable(entry),
                            (entry['os'], entry['cpu']))

    def test_shipped_pins_match_verified_archives(self):
        # Paths below were read from the downloaded archives.
        # Fully offline: the archive bytes themselves are verified by
        # tools/verify_runtime_pins.py (wired into release.yml), never by
        # this suite. This leg pins the exec/licence paths the tool enforces
        # so lock drift against the reviewed proof table fails here too;
        # the tool's byte sizes must also match the install-only inventory.
        doc = _doc()
        verifier = load('tools/verify_runtime_pins.py')
        notices = json.loads((ROOT / 'packaging/runtime-notices.json').read_text())
        for field in ('cpython', 'build'):
            self.assertEqual(notices[field], doc[field])
        archives = {a['platform']: a for a in notices['archives']}
        self.assertEqual(len(archives), len(notices['archives']))
        self.assertEqual(set(archives), {f"{e['os']}-{e['cpu']}" for e in doc['targets']})
        expected = {
            ('darwin', 'arm64'): ('python/bin/python3.14',
                                  'python/lib/python3.14/LICENSE.txt'),
            ('darwin', 'x86_64'): ('python/bin/python3.14',
                                   'python/lib/python3.14/LICENSE.txt'),
            ('linux', 'arm64'): ('python/bin/python3.14',
                                 'python/lib/python3.14/LICENSE.txt'),
            ('linux', 'x86_64'): ('python/bin/python3.14',
                                  'python/lib/python3.14/LICENSE.txt'),
            ('windows', 'arm64'): ('python/python.exe',
                                   'python/LICENSE.txt'),
            ('windows', 'x86_64'): ('python/python.exe',
                                    'python/LICENSE.txt'),
        }
        for entry in doc['targets']:
            key = entry['os'], entry['cpu']
            exe, licence = expected[key]
            archive = archives['-'.join(key)]
            self.assertEqual(verifier.EXPECTED[key], (archive['bytes'], exe, licence))
            self.assertEqual(archive['sha256'], entry['sha256'])
            self.assertEqual(archive['url'], entry['url'])
            self.assertEqual(archive['required_licences'], entry['licences'])
            # The lock's own exec/licence paths must match the proof table:
            # otherwise a partial pin update leaves provisioning or audit
            # reading stale paths while this test stays green.
            self.assertEqual(entry['exec'], exe, entry['url'])
            self.assertEqual(entry['licences'], [licence], entry['url'])

    def test_select_maps_each_target_once(self):
        doc = _doc()
        for os_name, cpu in (('darwin', 'arm64'), ('darwin', 'x86_64'),
                             ('linux', 'arm64'), ('linux', 'x86_64'),
                             ('windows', 'x86_64'), ('windows', 'arm64')):
            entry = runtime_lock.select(doc, os_name, cpu)
            self.assertIsNotNone(entry, (os_name, cpu))
            self.assertEqual((entry['os'], entry['cpu']), (os_name, cpu))
        self.assertIsNone(runtime_lock.select(doc, 'windows', 'arm32'))

    def test_wrapper_table_covers_every_target(self):
        doc = _doc()
        table = runtime_lock.wrapper_table(doc)
        self.assertEqual(len(table), len(doc['targets']))
        for (os_name, cpu), (mirror, fmt, exe) in table.items():
            entry = runtime_lock.select(doc, os_name, cpu)
            self.assertEqual((mirror, fmt, exe),
                             (entry['mirror'], entry['format'], entry['exec']))


if __name__ == '__main__':
    unittest.main()
