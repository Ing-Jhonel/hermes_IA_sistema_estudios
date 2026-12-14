from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree
from zipfile import ZipFile

from scripts import notebook_client as client


class NotebookClientTest(unittest.TestCase):
    def test_lists_owned_notebooks_across_pages_without_losing_duplicates(self):
        session = Mock()
        responses = [
            {'notebooks': [{'name': 'notebooks/a', 'displayName': 'Álgebra'}],
             'nextPageToken': 'next'},
            {'notebooks': [{'name': 'notebooks/b', 'displayName': 'Álgebra'}]},
        ]
        session.request.side_effect = [Mock(status_code=200, **{'json.return_value': page})
                                       for page in responses]

        self.assertEqual(client.listar_cuadernos(session), {'Álgebra': {'a', 'b'}})
        first, second = session.request.call_args_list
        self.assertEqual(first.args, ('GET', 'https://notebook.googleapis.com/v1/notebooks'))
        params = {'pageSize': 100, 'filter': 'notebook.is_owner = true'}
        self.assertEqual(first.kwargs['params'], params)
        self.assertEqual(second.kwargs['params'], params | {'pageToken': 'next'})
        self.assertFalse(first.kwargs['allow_redirects'])
        self.assertTrue(all(0 < limit <= 120 for limit in first.kwargs['timeout']))

    def test_untitled_notebook_can_omit_display_name(self):
        session = Mock()
        session.request.return_value = Mock(status_code=200, **{'json.return_value': {
            'notebooks': [{'name': 'notebooks/untitled'}, {'name': 'notebooks/curso', 'displayName': 'Redes'}],
        }})
        self.assertEqual(client.listar_cuadernos(session), {'': {'untitled'}, 'Redes': {'curso'}})

    def test_repeated_page_token_stops(self):
        session = Mock()
        session.request.return_value = Mock(status_code=200, **{'json.return_value': {
            'nextPageToken': 'next',
        }})
        with self.assertRaises(client.ErrorSubida):
            client.listar_cuadernos(session)
        self.assertEqual(session.request.call_count, 2)

    def test_notebook_identifier_does_not_accept_other_resource_paths(self):
        self.assertEqual(client.id_cuaderno('notebooks/safe-1'), 'safe-1')
        self.assertEqual(client.id_cuaderno('safe-1'), 'safe-1')
        for name in (None, '', '../x', 'notebooks/a/sources/b', '%2e%2e', 'a?b'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                client.id_cuaderno(name)

    def test_request_errors_preserve_status_but_not_sensitive_response(self):
        session = Mock()
        session.request.return_value = Mock(status_code=429, text='private response details')
        with self.assertRaisesRegex(client.ErrorSubida, 'HTTP 429') as raised:
            client.solicitud(session, 'GET', '/v1/notebooks')
        self.assertNotIn('private response details', str(raised.exception))
        session.request.return_value.json.assert_not_called()

    def test_request_rejects_redirects_and_non_object_json(self):
        session = Mock()
        session.request.return_value = Mock(status_code=302)
        with self.assertRaisesRegex(client.ErrorSubida, 'HTTP 302'):
            client.solicitud(session, 'GET', '/v1/notebooks')
        session.request.return_value = Mock(status_code=200, **{'json.return_value': []})
        with self.assertRaises(client.ErrorSubida):
            client.solicitud(session, 'GET', '/v1/notebooks')

    def test_upload_streams_file_with_expected_metadata(self):
        session = Mock()

        def request(method, url, **kwargs):
            self.assertEqual((method, url), ('POST', 'https://notebook.googleapis.com/upload/v1/notebooks/a/sources:upload'))
            self.assertEqual(kwargs['params'], {'uploadType': 'media', 'source.displayName': 'Guía.pdf'})
            self.assertEqual(kwargs['headers']['Content-Type'], 'application/pdf')
            self.assertEqual(kwargs['data'].read(), b'%PDF')
            return Mock(status_code=200, **{'json.return_value': {
                'name': 'notebooks/a/sources/b', 'state': 'PROCESSING',
            }})

        session.request.side_effect = request
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'Guía.pdf'
            path.write_bytes(b'%PDF')
            self.assertEqual(client.subir(session, 'notebooks/a', path, 'application/pdf'), ('b', 'PROCESSING'))
        self.assertTrue(session.request.call_args.kwargs['data'].closed)

    def test_upload_accepts_wrapped_source_response(self):
        session = Mock()
        session.request.return_value = Mock(status_code=200, **{'json.return_value': {
            'source': {'name': 'notebooks/a/sources/b', 'state': 'ACTIVE'},
        }})
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'file.pdf'
            path.write_bytes(b'%PDF')
            self.assertEqual(client.subir(session, 'a', path, 'application/pdf'), ('b', 'ACTIVE'))

    def test_upload_rejects_source_from_another_notebook(self):
        session = Mock()
        session.request.return_value = Mock(status_code=200, **{'json.return_value': {
            'name': 'notebooks/other/sources/b', 'state': 'ACTIVE',
        }})
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'file.pdf'
            path.write_bytes(b'%PDF')
            with self.assertRaises(client.ErrorSubida):
                client.subir(session, 'a', path, 'application/pdf')

    def test_oauth_uses_override_or_default_and_notebook_scope(self):
        try:
            from google.oauth2.credentials import Credentials
        except ImportError:
            self.skipTest('google-auth no instalado')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            default = root / 'hermes' / 'notebooklm_oauth.json'
            default.parent.mkdir()
            default.write_text('{"client_id":"example","client_secret":"fixture","refresh_token":"default"}', encoding='utf-8')
            override = root / 'override.json'
            override.write_text('{"client_id":"example","client_secret":"fixture","refresh_token":"override"}', encoding='utf-8')
            for extra, expected in (({}, 'default'), ({'STUDIES_NOTEBOOK_OAUTH': str(override)}, 'override')):
                with self.subTest(expected=expected), patch.dict(os.environ, {'LOCALAPPDATA': directory} | extra, clear=True):
                    with client.abrir_sesion() as session:
                        self.assertIsInstance(session.credentials, Credentials)
                        self.assertEqual(session.credentials.refresh_token, expected)
                        self.assertEqual(list(session.credentials.scopes), ['https://www.googleapis.com/auth/notebook'])

    def test_invalid_oauth_configuration_does_not_expose_contents(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'override.json'
            path.write_text('{"secret-value": "not a credentials file"}', encoding='utf-8')
            with patch.dict(os.environ, {'STUDIES_NOTEBOOK_OAUTH': str(path)}):
                with self.assertRaises(client.ErrorSubida) as raised:
                    client.abrir_sesion()
                self.assertNotIn('secret-value', str(raised.exception))

    def test_file_types_are_case_insensitive_and_archives_are_not_sources(self):
        for ext, mime in {
            'PDF': 'application/pdf', 'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
            'odt': 'application/vnd.oasis.opendocument.text', 'epub': 'application/epub+zip',
            'rtf': 'application/rtf', 'hwp': 'application/x-hwp', 'hwpx': 'application/zip',
            'csv': 'text/csv', 'txt': 'text/plain', 'markdown': 'text/markdown', 'md': 'text/markdown',
            '3gp': 'audio/3gpp', 'ogg': 'audio/ogg', 'mp3': 'audio/mpeg', 'png': 'image/png',
            'XLSX': 'text/markdown', 'xlsm': 'text/markdown', 'zip': None, 'rar': None, 'xls': None,
        }.items():
            with self.subTest(ext=ext):
                self.assertEqual(client.tipo_archivo(Path(f'archivo.{ext}')), mime)

    def test_native_file_is_passed_through(self):
        path = Path('archivo.pdf')
        with client.preparar_archivo(path) as prepared:
            self.assertEqual(prepared, path)

    def test_spreadsheet_conversion_keeps_visible_data_and_formula_text(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest('openpyxl no instalado')
        with TemporaryDirectory() as directory:
            for ext in ('xlsx', 'xlsm'):
                with self.subTest(ext=ext):
                    path = Path(directory) / f'Guía [Moodle id].{ext}'
                    book = Workbook()
                    book.active.title = 'Álgebra'
                    book.active['A1'] = 'café'
                    book.active['B1'] = 0
                    book.active['C2'] = '=2+3'
                    book.create_sheet('Otra')['A1'] = False
                    hidden = book.create_sheet('No publicar')
                    hidden.sheet_state = 'hidden'
                    hidden['A1'] = 'dato privado'
                    book.save(path)
                    book.close()

                    with client.preparar_archivo(path) as prepared:
                        self.assertEqual(prepared.name, path.with_suffix('.md').name)
                        text = prepared.read_text(encoding='utf-8')
                        for fragment in ('Álgebra', 'A1: café', 'B1: 0', 'C2: =2+3', 'Otra', 'A1: False'):
                            self.assertIn(fragment, text)
                        self.assertNotIn('No publicar', text)
                        self.assertNotIn('dato privado', text)
                    self.assertFalse(prepared.exists())
                    self.assertTrue(path.exists())

    def test_spreadsheet_keeps_zero_cached_result_alongside_formula(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest('openpyxl no instalado')
        with BytesIO() as fixture, TemporaryDirectory() as directory:
            path = Path(directory) / 'cached.xlsx'
            book = Workbook()
            book.active['A1'] = '=1-1'
            book.save(fixture)
            book.close()
            # Synthetic fixture: openpyxl can read a cached value but cannot write one.
            with ZipFile(fixture) as original, ZipFile(path, 'w') as archive:
                for member in original.namelist():
                    data = original.read(member)
                    if member == 'xl/worksheets/sheet1.xml':
                        sheet = ElementTree.fromstring(data)
                        sheet.find('.//{*}v').text = '0'
                        data = ElementTree.tostring(sheet)
                    archive.writestr(member, data)
            with client.preparar_archivo(path) as prepared:
                self.assertIn('A1: =1-1 [valor guardado: 0]', prepared.read_text(encoding='utf-8'))

    def test_broken_spreadsheet_reports_sanitized_error(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'private-name.xlsx'
            path.write_bytes(b'not a workbook')
            with self.assertRaises(client.ErrorSubida) as raised:
                with client.preparar_archivo(path):
                    self.fail('A malformed workbook must not be yielded')
            self.assertNotIn(path.name, str(raised.exception))
