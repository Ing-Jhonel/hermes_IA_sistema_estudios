import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import study_package as pack

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRT0AAAAASUVORK5CYII=')


class PackageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.first = self.entry('one', 123, figure=True)
        self.other = self.entry('two', 456)

    @staticmethod
    def write_json(path, value):
        path.write_text(json.dumps(value), encoding='utf-8')

    def change(self, path, fn):
        data = json.loads(path.read_text(encoding='utf-8'))
        fn(data)
        self.write_json(path, data)

    def entry(self, label, entry_id, figure=False):
        directory = self.root / label
        original = directory / 'original'
        (original / 'miembros' / 'slides').mkdir(parents=True)
        (original / 'source.zip').write_bytes(b'archive')
        attachment = {'name': 'source.zip', 'bytes': 7, 'sha256': hashlib.sha256(b'archive').hexdigest(),
                      'url': f'https://aula.unjbg.edu.pe/pluginfile.php/{entry_id}/mod_resource/content/1/source.zip'}
        members = []
        if figure:
            (original / 'miembros/slides/F.png').write_bytes(PNG)
            members.append({'name': 'slides/F.png', 'bytes': len(PNG), 'sha256': hashlib.sha256(PNG).hexdigest()})
        self.write_json(directory / 'manifiesto.json', dict(course=pack.COURSE, course_id=25471, entry_id=entry_id,
                        entry_title=label, entry_url=f'https://aula.unjbg.edu.pe/mod/resource/view.php?id={entry_id}',
                        attachment=attachment, members=members))
        body = 'Texto `técnico`.\n\n- Primer punto\n- Segundo punto\n\n| A | B |\n|---|---|\n| C | D |'
        if figure:
            body += '\n[Figura del original: slides/F.png, diagrama] Qué mirar: la figura.'
        self.write_json(directory / 'revisado.json', dict(title=label, entry_id=entry_id, stage='B', unresolved=[],
                        topics=[dict(title='Tema', brief='NO EXPORTAR', explanation=body, subtopics=[])],
                        coverage=[dict(file='slides/F.png' if figure else 'source.zip', topics=['Tema'])]))
        return directory

    def test_explicit_selection_preserves_order_and_does_not_scan_siblings(self):
        (self.other / 'revisado.json').unlink()
        first = pack.build([(123, self.first)])
        self.assertEqual([e['entryId'] for e in first['entries']], [123])
        json1 = pack.encode(first)
        self.assertEqual(json1, pack.encode(pack.build([(123, self.first)])))
        self.assertNotIn(str(self.root), json1.decode())
        self.assertNotIn('NO EXPORTAR', json1.decode())
        self.entry('third', 789)
        self.assertEqual([e['entryId'] for e in pack.build([(789, self.root/'third'), (123, self.first)])['entries']], [789, 123])

    def test_figure_stays_in_reading_order_with_original_private_bytes(self):
        p = pack.build([(123, self.first)])
        blocks = p['entries'][0]['blocks']
        self.assertEqual([b['kind'] for b in blocks], ['tema', 'explicacion', 'list', 'table', 'figure'])
        self.assertEqual(blocks[1]['text'], 'Texto técnico.')
        self.assertEqual(blocks[3]['rows'], [['A', 'B'], ['C', 'D']])
        fig = blocks[-1]
        self.assertEqual(fig['caption'], 'Figura del original: slides/F.png, diagrama. Qué mirar: la figura.')
        img = p['images'][fig['image']]
        self.assertEqual(base64.b64decode(img['data'], validate=True), PNG)
        self.assertNotIn('url', img)

    def test_rejects_reviewer_or_inventory_mismatch(self):
        reviewed = self.first / 'revisado.json'
        self.change(reviewed, lambda a: a.update(stage='A'))
        with self.assertRaisesRegex(ValueError, 'etapa B'):
            pack.build([(123, self.first)])
        self.change(reviewed, lambda a: a.update(stage='B', coverage=a['coverage'] * 2))
        with self.assertRaisesRegex(ValueError, 'cobertura'):
            pack.build([(123, self.first)])

    def test_limit_requires_separate_explicit_acceptance_and_is_visible(self):
        self.change(self.other / 'revisado.json', lambda a: a.update(unresolved=['Versión no indicada por el original.']))
        with self.assertRaisesRegex(ValueError, 'límites'):
            pack.build([(456, self.other)])
        entry = pack.build([(456, self.other)], accept_limits={456})['entries'][0]
        self.assertEqual(entry['blocks'][-1]['text'], 'Límite de la fuente: Versión no indicada por el original.')

    def test_rejects_unknown_or_changed_figure(self):
        figure = self.first / 'original/miembros/slides/F.png'
        figure.write_bytes(PNG + b'changed')
        with self.assertRaisesRegex(ValueError, 'integridad'):
            pack.build([(123, self.first)])
        figure.write_bytes(PNG)
        self.change(self.first / 'revisado.json', lambda a: a['topics'][0].update(explanation='[Figura del original: other.png, f] Qué mirar: x'))
        with self.assertRaisesRegex(ValueError, 'inventario'):
            pack.build([(123, self.first)])

    def test_rejects_traversal_and_credential_bearing_source(self):
        p = self.first / 'manifiesto.json'
        self.change(p, lambda m: m['attachment'].update(url=m['attachment']['url']+'?token=hidden'))
        with self.assertRaisesRegex(ValueError, 'enlace'):
            pack.build([(123, self.first)])
        self.change(p, lambda m: (m['attachment'].update(url=m['attachment']['url'].split('?')[0]), m['members'][0].update(name='../F.png')))
        with self.assertRaisesRegex(ValueError, 'ruta'):
            pack.build([(123, self.first)])

    def folder(self):
        root = self.first
        (root / 'original/guía.pdf').write_bytes(b'pdf')
        urls = [f'{pack.MOODLE}/pluginfile.php/1234/mod_folder/content/2/{name}'
                for name in ('gu%C3%ADa.pdf', 'source.zip')]
        first = dict(name='guía.pdf', bytes=3, sha256=hashlib.sha256(b'pdf').hexdigest(),
                     url=urls[0], units=['p1'])

        def manifest(m):
            image = m.pop('members')[0]
            image['location'] = 'p1'
            first['figures'] = [image]
            second = m.pop('attachment')
            second.update(url=urls[1], units=['slides/F.png', 'tools/setup.exe'])
            m.update(entry_url=f'{pack.MOODLE}/mod/folder/view.php?id=123', attachments=[first, second])

        self.change(root / 'manifiesto.json', manifest)
        self.change(root / 'revisado.json', lambda r: r.update(coverage=[
            dict(file='guía.pdf', location='p1', topics=['Tema']),
            dict(file='source.zip', location='slides/F.png', topics=['Tema']),
            dict(file='source.zip', location='tools/setup.exe', topics=['Tema'])]))
        return root, urls

    def test_folder_preserves_both_sources_in_one_section_with_private_figure(self):
        root, urls = self.folder()
        payload = pack.build([(123, root), (456, self.other)])
        folder, resource = payload['entries']
        self.assertEqual(folder['key'], 'moodle_25471_123')
        self.assertTrue(folder['entryUrl'].endswith('/mod/folder/view.php?id=123'))
        self.assertEqual(folder['sources'], [dict(name=n, url=u) for n, u in zip(['guía.pdf', 'source.zip'], urls)])
        self.assertEqual(len(resource['sources']), 1)
        self.assertEqual(base64.b64decode(payload['images'][folder['blocks'][-1]['image']]['data']), PNG)

    def test_folder_rejects_missing_or_misassigned_coverage_and_changed_original(self):
        root, _ = self.folder()
        review = root / 'revisado.json'
        saved = pack.load(review)
        for invalid in (saved['coverage'][:-1], saved['coverage'] + saved['coverage'][:1],
                        [dict(item, file='source.zip') for item in saved['coverage']]):
            self.write_json(review, dict(saved, coverage=invalid))
            with self.assertRaisesRegex(ValueError, 'cobertura'):
                pack.build([(123, root)])
        self.write_json(review, saved)
        (root / 'original/source.zip').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'integridad'):
            pack.build([(123, root)])

    def test_folder_rejects_invalid_source_inventory(self):
        root, urls = self.folder()
        path = root / 'manifiesto.json'
        saved = pack.load(path)
        a, b = saved['attachments']
        for variants in ([], [a, a], [a, dict(b, url=urls[1]+'?token=x')],
                         [a, dict(b, url=urls[1].replace('/1234/', '/4141/'))],
                         [a, dict(b, url=urls[1].replace('mod_folder', 'mod_resource'))],
                         [a, dict(b, url=urls[1].replace('source.zip', '%2e%2e/source.zip'))]):
            self.write_json(path, dict(saved, attachments=variants))
            with self.subTest(variants=variants), self.assertRaisesRegex(ValueError, 'adjuntos|enlace|duplicad'):
                pack.build([(123, root)])

    def test_rejects_empty_duplicate_or_mismatched_selection(self):
        for selection in ([], [(123, self.first), (123, self.first)], [(456, self.first)]):
            with self.subTest(selection=selection), self.assertRaises(ValueError):
                pack.build(selection)

    def test_cli_never_overwrites_existing_output(self):
        out = self.root / 'p.json'
        cmd = [sys.executable, '-B', '-m', 'scripts.study_package', '--entrada', f'123={self.first}', '--salida', str(out)]
        ok = subprocess.run(cmd, capture_output=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(out.read_bytes(), pack.encode(pack.build([(123, self.first)])))
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertEqual(out.read_bytes(), pack.encode(pack.build([(123, self.first)])))
