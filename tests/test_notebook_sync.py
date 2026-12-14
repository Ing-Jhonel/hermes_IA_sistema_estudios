import unittest
from scripts.notebook_sync import version_key, source_name, match_source, notebook_id


class NotebookTest(unittest.TestCase):
    def test_key_scopes_course_and_revision(self):
        item = {'timemodified': 5, 'filesize': 7}
        key = version_key(1, 'https://example/a', item)
        self.assertNotEqual(key, version_key(2, 'https://example/a', item))
        self.assertNotEqual(key, version_key(1, 'https://example/a', item | {'timemodified': 6}))
        self.assertEqual(key, version_key(1, 'https://example/a', item | {'unused': 0}))

    def test_verified_legacy_and_recovery(self):
        sources = [{'name': 'notebooks/n/sources/a', 'state': 'ACTIVE', 'displayName': 'a.pdf'}]
        self.assertEqual(match_source(sources, 'n', 'a', 'new.pdf'), sources[0])
        self.assertEqual(match_source(sources, 'n', None, 'a.pdf'), sources[0])
        self.assertIsNone(match_source(sources, 'other', 'a', 'new.pdf'))

    def test_ambiguous_notebook_stops(self):
        with self.assertRaises(ValueError):
            notebook_id({'Curso': {'a', 'b'}}, 'Curso')
        self.assertIsNone(notebook_id({'curso': {'a'}}, 'Curso'))

    def test_stable_recoverable_source_name(self):
        self.assertEqual(source_name('Guía.pdf', '1234567890123456'), 'Guía [Moodle 1234567890123456].pdf')
