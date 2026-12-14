import json
import tempfile
import unittest
from pathlib import Path

from scripts.local_state import read_state, save_state, sync_lock, StateBusy


class LocalStateTest(unittest.TestCase):
    def test_atomic_round_trip_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'state.json'
            self.assertEqual(read_state(path), {})
            for value in ({'a': 1}, {'b': 'Perú'}):
                save_state(path, value)
                self.assertEqual(read_state(path), value)
            self.assertEqual(list(Path(tmp).iterdir()), [path])

    def test_malformed_state_is_not_an_empty_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'state.json'
            path.write_text('[1]', encoding='utf-8')
            with self.assertRaises(ValueError):
                read_state(path)

    def test_lock_excludes_second_writer_and_releases(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'state.json'
            with sync_lock(path):
                with self.assertRaises(StateBusy), sync_lock(path):
                    self.fail('Concurrent writer acquired the lock')
            with sync_lock(path):
                pass
