import tempfile
import unittest
from pathlib import Path

from scripts import study_pilot as p


class PilotTests(unittest.TestCase):
    def test_only_explicit_pdfs_grouped_by_activity(self):
        rows = [(5, 'A', 'one.pdf', 'a'), (5, 'A', 'two.PDF', 'b'),
                (5, 'A', 'extra.json', 'c'), (9, 'B', 'one.pdf', 'd')]
        self.assertEqual(list(p.select(rows, ['a', 'b'])), [5])
        self.assertEqual(len(p.select(rows, ['a', 'b'])[5]), 2)
        for selected in ([], ['c'], ['missing'], ['a', 'a']):
            with self.assertRaises(ValueError):
                p.select(rows, selected)

    def test_independent_review_and_shared_structure(self):
        prompts = ['extraer', 'explicar', 'revisar']
        calls = []
        node = {'title': 'Tema', 'brief': 'Nota', 'explanation': 'Desarrollo', 'subtopics': []}
        def agent(prompt, data, paths):
            calls.append((prompt, data))
            if prompt == 'revisar':
                return {'topics': [node], 'coverage': {'F1': ['p. 1'], 'F2': ['p. 2']}, 'unresolved': []}
            return {'topics': ['borrador']}
        files = [{'name': 'a.pdf', 'url': ''}, {'name': 'b.pdf', 'url': ''}]
        out = p.analyze(agent, prompts, 'Actividad', files, [Path('a.pdf'), Path('b.pdf')], 'Cuaderno')
        self.assertNotIn('context', calls[0][1])
        self.assertEqual(calls[2][1]['context'], 'Cuaderno')
        self.assertEqual(out['topics'], [node])
        self.assertIn('Desarrollo', out['topics'][0]['explanation'])
        self.assertIn('Tema', p.outline(out))

    def test_requires_all_selected_files_and_zero_unresolved(self):
        for result in ({'topics': [], 'coverage': {}}, {'topics': [], 'coverage': {'F1': []}, 'unresolved': ['p. 1']}):
            with self.assertRaises(ValueError):
                p.validate_review(result, ['F1'])
