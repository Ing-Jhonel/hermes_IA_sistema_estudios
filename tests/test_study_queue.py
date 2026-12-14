import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import unittest

from scripts import study_prepare as prep, study_queue as queue


class QueueTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.job = self.root / 'job'
        self.source = self.root / 'source.txt'
        self.source.write_text('Planificación y procesos', encoding='utf-8')

    def prepared(self, module, course=queue.COURSE):
        path = self.root / f'prep-{module}'
        prep.prepare(path, course, 'Procesos', [prep.local_input(self.source)], module_id=module)
        return path

    def test_ordered_explicit_selection_reopens_without_adding_modules(self):
        queue.create(self.job, queue.COURSE, [91, 73])
        self.assertEqual([(row['module_id'], row['next']) for row in queue.status(self.job)],
                         [(91, 'prepare'), (73, 'prepare')])
        with self.assertRaises(ValueError):
            queue.create(self.job, queue.COURSE, [5])
        self.assertEqual([r['module_id'] for r in queue.status(self.job)], [91, 73])

    def test_reject_invalid_selection(self):
        for course, ids in [('Redes', [91]), (queue.COURSE, []), (queue.COURSE, [1, 1]),
                            (queue.COURSE, [True]), (queue.COURSE, [0])]:
            with self.subTest(course=course, ids=ids), self.assertRaises(ValueError):
                queue.create(self.job, course, ids)
        self.assertFalse(self.job.exists())

    def test_resume_validated_preparation_without_using_original_package(self):
        queue.create(self.job, queue.COURSE, [91, 73])
        package = self.prepared(91)
        queue.import_prep(self.job, 91, package)
        (package / '01-texto.md').unlink()
        self.assertEqual([r['next'] for r in queue.status(self.job)], ['draft', 'prepare'])
        handoff = queue.handoff(self.job, 91)
        self.assertEqual(handoff['role'], 'A')
        self.assertEqual({p.name for p in handoff['files'].values() if p.suffix == '.md'},
                         {'01-texto.md', '02-fichas-visuales.md', '01-extraer.md', '02-explicar.md'})
        handoff['files']['01-texto.md'].write_text('changed', encoding='utf-8')
        self.assertEqual(queue.status(self.job)[0]['next'], 'prepare')

    def test_reject_wrong_module_wrong_course_and_incomplete_prep(self):
        queue.create(self.job, queue.COURSE, [91, 73])
        package = self.prepared(91)
        with self.assertRaises(ValueError):
            queue.import_prep(self.job, 73, package)
        with self.assertRaises(ValueError):
            queue.import_prep(self.job, 99, package)
        with self.assertRaises(ValueError):
            queue.import_prep(self.job, 73, self.prepared(73, 'Redes'))
        (package / 'manifiesto.json').unlink()
        with self.assertRaises(ValueError):
            queue.import_prep(self.job, 91, package)
        self.assertEqual([r['next'] for r in queue.status(self.job)], ['prepare', 'prepare'])

    def payload(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value), encoding='utf-8')
        return path

    def test_role_checkpoints_resume_and_require_exact_review_before_local_receipt(self):
        queue.create(self.job, queue.COURSE, [91, 73])
        queue.import_prep(self.job, 91, self.prepared(91))
        queue.import_prep(self.job, 73, self.prepared(73))
        a = queue.handoff(self.job, 91)
        topic = {'title': 'Procesos', 'brief': 'Resumen', 'explanation': 'Explicación', 'subtopics': []}
        index = self.payload('index.json', {'topics': [topic], 'unresolved': []})
        draft = self.payload('draft.json', {'topics': [topic]})
        cards = self.root / 'cards.md'
        cards.write_text('No hay figuras.', encoding='utf-8')
        with self.assertRaises(ValueError):
            queue.record(self.job, 73, 'draft', a['token'], [index, cards, draft])
        queue.record(self.job, 91, 'draft', a['token'], [index, cards, draft])
        b = queue.handoff(self.job, 91)
        self.assertEqual(b['role'], 'B')
        self.assertEqual(set(b['files']), {'manifiesto.json', '01-texto.md', 'prompts/03-revisar.md',
                                          'originales/F001.txt', 'borrador.json', 'fichas-visuales.md'})
        self.assertEqual(b['notebooklm'], 'no')
        review = {'topics': [topic], 'coverage': {'F001-U001': ['Texto cotejado']}, 'unresolved': []}
        for invalid in ({**review, 'coverage': {'F001': ['Texto cotejado']}},
                        {**review, 'unresolved': ['Falta un concepto']}):
            with self.assertRaises(ValueError):
                queue.record(self.job, 91, 'review', b['token'], [self.payload('review.json', invalid)])
        queue.record(self.job, 91, 'review', b['token'], [self.payload('review.json', review)])
        approved = queue.handoff(self.job, 91)
        evidence = self.payload('receipt.json', {'document_id': 'example-doc', 'tab_id': 'example-tab',
                                                'occurrences': 1, 'prior_content_preserved': True,
                                                'verified_by': 'Operator', 'evidence': 'Relectura del destino exacto'})
        with self.assertRaises(ValueError):
            queue.record(self.job, 91, 'publication', approved['token'], [evidence])
        queue.approve(self.job, 91, approved['token'])
        receipt = queue.handoff(self.job, 91)
        queue.record(self.job, 91, 'publication', receipt['token'], [evidence])
        self.assertEqual([r['next'] for r in queue.status(self.job)], ['done', 'draft'])
        b['files']['borrador.json'].unlink()
        self.assertEqual([r['next'] for r in queue.status(self.job)], ['draft', 'draft'])

    def test_archive_snapshot_uses_only_manifest_paths_and_keeps_attention_visible(self):
        archive = self.root / 'mixed.zip'
        with ZipFile(archive, 'w') as out:
            out.writestr('topic.txt', 'Texto de estudio')
            out.writestr('unknown.xyz', 'Contenido sin extractor')
        package = self.root / 'prep-archive'
        prep.prepare(package, queue.COURSE, 'Tema', [prep.local_input(archive)], module_id=91)
        (package / 'transcript.md').write_text('No entregar', encoding='utf-8')
        queue.create(self.job, queue.COURSE, [91])
        queue.import_prep(self.job, 91, package)
        a = queue.handoff(self.job, 91)
        self.assertTrue(a['needs_attention'])
        self.assertNotIn('transcript.md', a['files'])
        self.assertIn('originales/F001-miembros/m0001.txt', a['files'])

    def test_unmodified_template_is_not_a_completed_draft(self):
        queue.create(self.job, queue.COURSE, [91])
        queue.import_prep(self.job, 91, self.prepared(91))
        a = queue.handoff(self.job, 91)
        topic = {'title': 'Procesos', 'brief': 'Resumen', 'explanation': 'Explicación', 'subtopics': []}
        index = self.payload('index.json', {'topics': [topic], 'unresolved': []})
        draft = self.payload('draft.json', {'topics': [topic]})
        with self.assertRaises(ValueError):
            queue.record(self.job, 91, 'draft', a['token'],
                         [index, a['files']['02-fichas-visuales.md'], draft])
        self.assertEqual(queue.status(self.job)[0]['next'], 'draft')

    def test_cli_resumes_in_fresh_process(self):
        cmd = [sys.executable, '-B', '-m', 'scripts.study_queue', '--job', str(self.job)]
        def run(*args):
            result = subprocess.run([*cmd, *args], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        run('create', '--curso', queue.COURSE, '--modulo', '91', '--modulo', '73')
        run('import-prep', '--modulo', '91', '--paquete', str(self.prepared(91)))
        self.assertEqual([r['next'] for r in run('resume')], ['draft', 'prepare'])
        self.assertEqual(run('handoff', '--modulo', '91')['role'], 'A')
