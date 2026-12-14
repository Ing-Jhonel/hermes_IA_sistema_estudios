import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from scripts import study_prepare as prep


class PreparationTests(unittest.TestCase):
    def test_local_cli_snapshots_original_prompts_and_json(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'ejemplo.json'
            source.write_text('{"n":42}', encoding='utf-8')
            out = root / 'run'
            result = subprocess.run([sys.executable, '-B', '-m', 'scripts.study_prepare',
                                     '--curso', 'Redes', '--titulo', 'Prueba', '--local', str(source),
                                     '--preparar', '--salida', str(out)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((out / 'manifiesto.json').read_text(encoding='utf-8'))
            self.assertEqual(manifest['units'][0]['method'], 'texto')
            self.assertEqual((out / manifest['files'][0]['path']).read_bytes(), source.read_bytes())
            self.assertIn('    {"n":42}', (out / '01-texto.md').read_text(encoding='utf-8'))
            self.assertEqual(len(list((out / 'prompts').glob('*.md'))), 3)
            self.assertNotIn('{"n":42}', (out / '02-fichas-visuales.md').read_text(encoding='utf-8'))
            self.assertEqual(subprocess.run(result.args, capture_output=True).returncode, 1)

    def test_archive_ocr_reads_exact_original_members_in_natural_order(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'slides.zip'
            members = {'set/Page10.png': b'third', 'set/Page2b.png': b'second', 'set/Page2.png': b'first',
                       'set/datos.json': b'{"v":2}', 'set/extra.xyz': b'unknown'}
            with ZipFile(source, 'w') as archive:
                for name, raw in members.items():
                    archive.writestr(name, raw)
            images = []

            def ocr(path):
                images.append(path.read_bytes())
                return ('Texto de la imagen original', 'es')

            with patch.object(prep, 'ocr_image', ocr):
                out = root / 'run'
                manifest = prep.prepare(out, 'Curso', 'Tema', [prep.local_input(source)])
            self.assertEqual(images, [b'first', b'second', b'third'])
            units = manifest['units']
            self.assertEqual([u['member'] for u in units], ['set/datos.json', 'set/extra.xyz', 'set/Page2.png',
                                                           'set/Page2b.png', 'set/Page10.png'])
            self.assertTrue(manifest['needs_attention'])
            self.assertEqual((out / units[-1]['path']).read_bytes(), members['set/Page10.png'])

    def test_archive_rejects_traversal_before_extracting_any_member(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'bad.zip'
            with ZipFile(source, 'w') as archive:
                archive.writestr('ok.txt', b'text')
                archive.writestr('../escape.txt', b'text')
            out = root / 'run'
            manifest = prep.prepare(out, 'Curso', 'Tema', [prep.local_input(source)])
            self.assertEqual(manifest['units'][0]['status'], 'no_extraido')
            self.assertFalse(list(out.glob('**/m*.txt')))

    def test_moodle_entry_groups_only_selected_visible_module_and_dedupes_urls(self):
        from scripts import moodle_client as m
        from unittest.mock import Mock
        def f(name):
            return {'filename': name, 'fileurl': f'{m.SITE_URL}/pluginfile.php/1/a/{name}?token=secret'}
        client = Mock(wraps=m)
        course = {'id': 3, 'fullname': 'Redes'}
        client._material_get_courses.return_value = [course]
        client.select_courses.return_value = ([course], None)
        client._material_get_sections.return_value = ([{'modules': [
            {'id': 8, 'modname': 'assign', 'name': 'Laboratorio', 'instance': 5},
            {'id': 9, 'modname': 'resource', 'name': 'No seleccionado', 'contents': [f('otro.pdf')]}]}], None)
        client._aula_get_assignments.return_value = ({3: {5: {'introfiles': [f('uno.pdf')],
            'introattachments': [f('uno.pdf'), f('dos.json')], 'activityattachments': [f('tres.zip')]}}}, None, [])
        name, title, inputs = prep.moodle_entry(client, 'token', 'Redes', 8)
        self.assertEqual((name, title), ('Redes', 'Laboratorio'))
        self.assertEqual([x.name for x in inputs], ['uno.pdf', 'dos.json', 'tres.zip'])
        self.assertTrue(all('secret' not in x.url for x in inputs))

    def test_pdf_prefers_text_layer_and_only_ocrs_blank_pages(self):
        from unittest.mock import Mock
        source = Path('original.pdf')
        text = 'Texto de la capa original del documento.'
        first, second = Mock(), Mock()
        first.get_text.return_value = text
        second.get_text.return_value = ' '
        second.rect.width, second.rect.height = 612, 792
        doc = Mock(page_count=2, needs_pass=False)
        doc.__enter__ = lambda self: self
        doc.__exit__ = lambda *args: None
        doc.load_page.side_effect = [first, second]
        fitz = Mock()
        fitz.open.return_value = doc
        with TemporaryDirectory() as folder, patch.object(prep.archive, '_module', return_value=fitz), \
                patch.object(prep, 'ocr_image', return_value=('Texto reconocido en el escaneo.', 'es')) as ocr:
            units = list(prep.pdf_pages(source, Path(folder)))
        self.assertEqual([(u['page'], u['method']) for u, _ in units], [(1, 'capa_pdf'), (2, 'ocr')])
        self.assertEqual(units[0][1], text)
        first.get_pixmap.assert_not_called()
        second.get_pixmap.assert_called_once()
        ocr.assert_called_once()

    def test_download_error_is_recorded_without_credentials_or_partial_copy(self):
        from scripts.moodle_client import MoodleError
        with TemporaryDirectory() as folder:
            out = Path(folder) / 'run'
            source = prep.Input('archivo.txt', download_url='https://example.invalid')

            def fetch(src, dest, root):
                dest.write_bytes(b'partial')
                raise MoodleError('must not appear in output')

            manifest = prep.prepare(out, 'Curso', 'Tema', [source], fetch=fetch, module_id=8)
            self.assertEqual(manifest['units'][0]['status'], 'no_extraido')
            self.assertTrue(manifest['needs_attention'])
            self.assertEqual(list((out / 'originales').iterdir()), [])
            self.assertNotIn('must not appear', json.dumps(manifest))
