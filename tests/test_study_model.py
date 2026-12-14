import base64
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import OpenerDirector
from urllib.response import addinfourl

from scripts import study_model as model


def respuesta(*parts, finish='STOP'):
    return {'candidates': [{'finishReason': finish, 'content': {'parts': list(parts)}}]}


class StudyModelTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict('os.environ', {
            'GEMINI_API_KEY': 'test-secret', 'STUDIES_GEMINI_MODEL': 'gemini-test',
        })
        env.start()
        self.addCleanup(env.stop)
        connection = patch('socket.create_connection', side_effect=AssertionError('Red no permitida'))
        connection.start()
        self.addCleanup(connection.stop)
        self.real_open = OpenerDirector.open
        opener = patch('urllib.request.OpenerDirector.open', autospec=True)
        self.open = opener.start()
        self.addCleanup(opener.stop)

    def test_text_requests_are_independent_and_return_json(self):
        self.open.side_effect = lambda *args, **kwargs: BytesIO(json.dumps(
            respuesta({'text': '{"ok": true}'})
        ).encode())
        self.assertEqual(model.run('Primera etapa', {'tema': 'Álgebra'}, []), {'ok': True})
        self.assertEqual(model.run('Revisión', {'solo': 2}, []), {'ok': True})
        for call, prompt, payload in zip(self.open.call_args_list,
                                         ['Primera etapa', 'Revisión'],
                                         [{'tema': 'Álgebra'}, {'solo': 2}], strict=True):
            request = call.args[1]
            self.assertEqual(request.full_url, 'https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent')
            self.assertEqual(request.get_method(), 'POST')
            self.assertEqual(request.get_header('X-goog-api-key'), 'test-secret')
            self.assertGreater(call.kwargs['timeout'], 0)
            body = json.loads(request.data)
            self.assertEqual(set(body), {'systemInstruction', 'contents', 'generationConfig'})
            self.assertEqual(body['systemInstruction'], {'parts': [{'text': prompt}]})
            self.assertEqual(len(body['contents']), 1)
            turn, = body['contents']
            self.assertEqual(turn['role'], 'user')
            part, = turn['parts']
            self.assertEqual(json.loads(part['text']), payload)
            self.assertEqual(body['generationConfig']['responseMimeType'], 'application/json')
            self.assertNotIn(b'test-secret', request.data)

    def test_attaches_only_explicit_pdfs_in_order(self):
        self.open.return_value = BytesIO(json.dumps(respuesta({'text': '[]'})).encode())
        with TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [root / 'b.PDF', root / 'a.pdf']
            originals = [b'%PDF-1.4\nfirst', b'%PDF-1.7\nsecond']
            for path, original in zip(paths, originals, strict=True):
                path.write_bytes(original)
            (root / 'unselected.pdf').write_bytes(b'%PDF-1.4\nnot selected')
            self.assertEqual(model.run('Temas', {}, paths), [])
        request = self.open.call_args.args[1]
        text, *pdf_parts = json.loads(request.data)['contents'][0]['parts']
        self.assertEqual(text, {'text': '{}'})
        self.assertEqual(pdf_parts, [{'inlineData': {
            'mimeType': 'application/pdf', 'data': base64.b64encode(original).decode('ascii'),
        }} for original in originals])

    def test_rejects_missing_non_pdf_and_non_regular_files_without_sending(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            wrong_suffix, wrong_header, folder = (root / name for name in ('a.txt', 'a.pdf', 'folder.pdf'))
            wrong_suffix.write_bytes(b'%PDF-1.7\ntext')
            wrong_header.write_bytes(b'not a PDF')
            folder.mkdir()
            for path in (root / 'missing.pdf', wrong_suffix, wrong_header, folder):
                with self.subTest(path=path.name), self.assertRaises(model.StudyModelError) as error:
                    model.run('Temas', {}, [path])
                self.assertNotIn(str(path), str(error.exception))
        self.open.assert_not_called()

    def test_enforces_individual_total_and_count_limits(self):
        with TemporaryDirectory() as directory:
            paths = [Path(directory) / f'{i}.pdf' for i in range(2)]
            for path in paths:
                path.write_bytes(b'%PDF-1.7\ncontent')
            for limit, value in [('_MAX_PDF_COUNT', 1), ('_MAX_PDF_BYTES', 10), ('_MAX_TOTAL_PDF_BYTES', 25)]:
                with self.subTest(limit=limit), patch.object(model, limit, value, create=True):
                    with self.assertRaisesRegex(model.StudyModelError, 'límite'):
                        model.run('Temas', {}, paths)
        self.open.assert_not_called()

    def test_rejects_invalid_text_and_oversize_json_before_sending(self):
        options = [('', {}), ('   ', {}), ('x', []), ('x', {'bad': object()}),
                   ('x', {'bad': float('nan')}), ('x', {'text': 'é' * 100}), ('a' * 100, {})]
        with patch.object(model, '_MAX_TEXT_BYTES', 50, create=True):
            for i, (prompt, payload) in enumerate(options):
                with self.subTest(case=i), self.assertRaises(model.StudyModelError):
                    model.run(prompt, payload, [])
        self.open.assert_not_called()

    def test_requires_explicit_valid_model_and_key(self):
        for name, value in [('GEMINI_API_KEY', ''), ('GEMINI_API_KEY', 'bad\r\nkey'),
                            ('STUDIES_GEMINI_MODEL', ''), ('STUDIES_GEMINI_MODEL', 'models/a/../b'),
                            ('STUDIES_GEMINI_MODEL', 'https://example.com/gemini')]:
            with self.subTest(name=name), patch.dict('os.environ', {name: value}):
                with self.assertRaisesRegex(model.StudyModelError, name):
                    model.run('Temas', {}, [])
        self.open.assert_not_called()

    def test_qualified_model_and_split_text_without_thoughts(self):
        self.open.return_value = BytesIO(json.dumps(respuesta(
            {'text': 'ignored', 'thought': True}, {'text': '{"a":'}, {'text': '1}'},
        )).encode())
        with patch.dict('os.environ', {'STUDIES_GEMINI_MODEL': 'models/gemini-test'}):
            self.assertEqual(model.run('Temas', {}, []), {'a': 1})
        self.assertTrue(self.open.call_args.args[1].full_url.endswith('/models/gemini-test:generateContent'))

    def test_rejects_blocked_malformed_truncated_or_non_text_output(self):
        values = [
            {'promptFeedback': {'blockReason': 'SAFETY'}}, {'candidates': []},
            respuesta({'text': '{}'}, finish='MAX_TOKENS'),
            respuesta({'text': '```json\n{}\n```'}), respuesta({'text': '{"private-response": NaN}'}),
            respuesta({'functionCall': {'name': 'unexpected'}}), respuesta({'text': None}),
            respuesta({'thought': True, 'text': '{}'}), respuesta({'text': '{"x": 1e999}'}),
        ]
        raws = [json.dumps(value).encode() for value in values] + [b'not-json', b'\xff']
        for index, raw in enumerate(raws):
            with self.subTest(index=index), BytesIO(raw) as response:
                self.open.return_value = response
                with self.assertRaises(model.StudyModelError) as error:
                    model.run('private-prompt', {}, [])
                self.assertNotIn('private-', str(error.exception))

    def test_transport_errors_do_not_leak_details_or_retry(self):
        secret = 'test-secret private-body'
        for failure, expected in [
            (HTTPError('https://fake', 302, secret, {}, BytesIO(secret.encode())), 'HTTP 302'),
            (HTTPError('https://fake', 429, secret, {}, BytesIO(secret.encode())), 'HTTP 429'),
            (URLError(secret), 'conexión'), (TimeoutError(secret), 'conexión'),
        ]:
            with self.subTest(expected=expected):
                self.open.reset_mock()
                self.open.side_effect = failure
                with self.assertRaisesRegex(model.StudyModelError, expected) as error:
                    model.run('Temas', {}, [])
                self.assertNotIn('test-secret', str(error.exception))
                self.assertNotIn('private-body', str(error.exception))
                self.assertTrue(error.exception.__suppress_context__)
                self.open.assert_called_once()

    def test_wire_size_limits(self):
        with patch.object(model, '_MAX_REQUEST_BYTES', 10):
            with self.assertRaisesRegex(model.StudyModelError, 'límite'):
                model.run('Temas', {}, [])
        self.open.assert_not_called()
        self.open.return_value = BytesIO(b'x' * 40)
        with patch.object(model, '_MAX_RESPONSE_BYTES', 20):
            with self.assertRaisesRegex(model.StudyModelError, 'límite'):
                model.run('Temas', {}, [])

    def test_redirect_does_not_send_the_key_to_another_host(self):
        self.open.side_effect = self.real_open
        headers = Message()
        headers['Location'] = 'https://unexpected.invalid/'
        redirect = addinfourl(BytesIO(), headers, 'https://generativelanguage.googleapis.com/', 303)
        redirect.msg = 'See Other'
        with patch('urllib.request.HTTPSHandler.https_open', return_value=redirect) as https_open:
            with self.assertRaisesRegex(model.StudyModelError, 'HTTP 303'):
                model.run('Temas', {}, [])
        https_open.assert_called_once()
