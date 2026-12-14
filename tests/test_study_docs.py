import unittest

from scripts.study_docs import PublishError, publish, render


def artifact():
    return {
        'title': 'Física 🧲',
        'files': [{'name': 'Imanes.pdf', 'url': 'https://example.org/imanes.pdf'}],
        'topics': [{
            'title': 'Campo', 'brief': 'Índice local',
            'explanation': 'Primer párrafo.\r\nSegundo párrafo.',
            'subtopics': [{'title': 'Flujo', 'brief': 'Otro índice', 'explanation': 'Detalle.'}],
        }],
        'key': 'a' * 64,
    }


class RenderTests(unittest.TestCase):
    def test_styles_and_links_use_utf16_offsets_and_ignore_briefs(self):
        requests = render(artifact(), index=11)
        self.assertEqual(requests, render(artifact(), index=11))
        insert = requests[0]['insertText']
        self.assertEqual(insert['location'], {'index': 11})
        text = insert['text']
        lines = text.splitlines()
        self.assertEqual(lines[0], lines[4])  # same divider before title and topics
        self.assertEqual(lines[1:4], ['Física 🧲', 'Archivos analizados', 'Imanes.pdf'])
        self.assertEqual(lines[5:], ['Campo', 'Primer párrafo.', 'Segundo párrafo.', 'Flujo', 'Detalle.'])
        encoded = text.encode('utf-16-le')
        styles = {}
        for request in requests[1:]:
            update = request['updateTextStyle']
            bounds = update['range']
            label = encoded[2*(bounds['startIndex']-11):2*(bounds['endIndex']-11)].decode('utf-16-le')
            styles[label] = update['textStyle']
        for line, size, color in [
            ('Física 🧲', 20, 'black'), ('Archivos analizados', 15, 'black'),
            ('Imanes.pdf', 12, 'black'), ('Campo', 15, 'red'),
            ('Flujo', 12, 'blue'), ('Primer párrafo.', 10, 'black'),
            ('Segundo párrafo.', 10, 'black'), ('Detalle.', 10, 'black'),
        ]:
            with self.subTest(line=line):
                style = styles[line]
                self.assertEqual(style['weightedFontFamily']['fontFamily'], 'Arial')
                self.assertEqual(style['fontSize'], {'magnitude': size, 'unit': 'PT'})
                self.assertEqual(style['foregroundColor']['color']['rgbColor'], {
                    'red': int(color == 'red'), 'green': 0, 'blue': int(color == 'blue'),
                })
        self.assertEqual(styles['Imanes.pdf']['link'], {'url': 'https://example.org/imanes.pdf'})
        self.assertNotIn('link', styles['Campo'])

    def test_rejects_unsafe_links_and_chars_before_building_payload(self):
        for field, value in [('url', 'javascript:alert(1)'), ('name', 'Magnet\ue000.pdf'),
                             ('url', 'https://example.org\\@evil.org'), ('name', 'One\nTwo')]:
            with self.subTest(field=field, value=value):
                data = artifact()
                data['files'][0][field] = value
                with self.assertRaises(ValueError):
                    render(data)

    def test_local_pdf_has_plain_name_without_fabricated_link(self):
        data = artifact()
        data['files'][0]['url'] = ''
        requests = render(data)
        self.assertIn('Imanes.pdf\n', requests[0]['insertText']['text'])
        file_style = requests[4]['updateTextStyle']['textStyle']
        self.assertNotIn('link', file_style)


DRIVE = 'https://www.googleapis.com/drive/v3/files'
DOCS = 'https://docs.googleapis.com/v1/documents/doc_1'
FOLDER = 'https://drive.google.com/drive/folders/folder_1?usp=sharing'
FOLDER_INFO = {'id': 'folder_1', 'mimeType': 'application/vnd.google-apps.folder', 'trashed': False}
DOC_INFO = {
    'id': 'doc_1', 'name': 'Explicaciones de cada documento',
    'mimeType': 'application/vnd.google-apps.document', 'parents': ['folder_1'], 'trashed': False,
}
MARKER = 'study_pilot_' + 'a' * 64


class ScriptedSession:
    def __init__(self, steps):
        self.steps = iter(steps)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        expected_method, expected_url, payload, *status = next(self.steps)
        if (method, url) != (expected_method, expected_url):
            raise AssertionError((method, url, expected_method, expected_url))
        self.payload = payload
        self.status_code = status[0] if status else 200
        return self

    def json(self):
        return self.payload

    def close(self):
        pass


def document(text='\n', marker=None, revision='rev_1'):
    # Model the Docs read format: per-paragraph absolute UTF-16 indices.
    body, offset = [], 1
    for line in text.splitlines(keepends=True):
        end = offset + len(line.encode('utf-16-le')) // 2
        body.append({'startIndex': offset, 'endIndex': end, 'paragraph': {'elements': [
            {'startIndex': offset, 'endIndex': end, 'textRun': {'content': line}},
        ]}})
        offset = end
    result = {'documentId': 'doc_1', 'title': DOC_INFO['name'], 'body': {'content': body}}
    if revision:
        result['revisionId'] = revision
    if marker:
        result['namedRanges'] = {MARKER: {'namedRanges': [{'ranges': [marker]}]}}
    return result


class PublishTests(unittest.TestCase):
    def test_create_in_folder_then_verify_readback_and_skip_duplicate(self):
        data = artifact()
        text = render(data)[0]['insertText']['text']
        bounds = {'startIndex': 1, 'endIndex': len(text.encode('utf-16-le')) // 2}
        saved = document(text + '\n', bounds, revision='rev_2')
        session = ScriptedSession([
            ('GET', DRIVE + '/folder_1', FOLDER_INFO), ('GET', DRIVE, {'files': []}),
            ('POST', DRIVE, {'id': 'doc_1'}), ('GET', DRIVE + '/doc_1', DOC_INFO),
            ('GET', DOCS, document()), ('POST', DOCS + ':batchUpdate', {}), ('GET', DOCS, saved),
            ('GET', DRIVE + '/folder_1', FOLDER_INFO), ('GET', DRIVE, {'files': [DOC_INFO]}),
            ('GET', DOCS, saved),
        ])
        first = publish(session, FOLDER, data)
        second = publish(session, FOLDER, data)
        self.assertEqual(first['status'], 'published')
        self.assertEqual(second['status'], 'already_published')
        self.assertEqual(first['document_id'], 'doc_1')
        self.assertEqual(first['url'], 'https://docs.google.com/document/d/doc_1/edit')
        create = session.calls[2][2]['json']
        self.assertEqual(create, {k: DOC_INFO[k] for k in ('name', 'mimeType', 'parents')})
        batch = session.calls[5][2]['json']
        self.assertEqual(batch['writeControl'], {'requiredRevisionId': 'rev_1'})
        self.assertEqual(batch['requests'][:-1], render(data))
        self.assertEqual(batch['requests'][-1], {'createNamedRange': {'name': MARKER, 'range': bounds}})
        self.assertEqual(len(session.calls), 10)

    def test_existing_content_is_preserved_and_append_uses_last_paragraph_boundary(self):
        data = artifact()
        previous = 'Previo 🧲'
        insert_at = 1 + len(previous.encode('utf-16-le')) // 2
        text = render(data)[0]['insertText']['text']
        bounds = {'startIndex': insert_at + 1, 'endIndex': insert_at + len(text.encode('utf-16-le')) // 2}
        session = ScriptedSession([
            ('GET', DRIVE + '/folder_1', FOLDER_INFO),
            ('GET', DRIVE, {'files': [], 'nextPageToken': 'p2'}), ('GET', DRIVE, {'files': [DOC_INFO]}),
            ('GET', DOCS, document(previous + '\n')), ('POST', DOCS + ':batchUpdate', {}),
            ('GET', DOCS, document(previous + '\n' + text + '\n', bounds, revision='rev_2')),
        ])
        self.assertEqual(publish(session, FOLDER, data)['status'], 'published')
        self.assertEqual(session.calls[2][2]['params']['pageToken'], 'p2')
        requests = session.calls[4][2]['json']['requests']
        self.assertEqual(requests[0]['insertText'], {'location': {'index': insert_at}, 'text': '\n' + text})
        self.assertEqual(requests[1:-1], render(data, index=insert_at + 1)[1:])

    def test_rejects_invalid_targets_without_io(self):
        for url in ('folder_1', 'http://drive.google.com/drive/folders/folder_1',
                    'https://drive.google.com.evil.org/drive/folders/folder_1',
                    'https://drive.google.com@evil.org/drive/folders/folder_1',
                    'https://drive.google.com/file/d/folder_1',
                    'https://drive.google.com/drive/folders/folder_1/other',
                    'https://drive.google.com/drive/folders/folder%5f1', FOLDER + '#bad'):
            with self.subTest(url=url):
                session = ScriptedSession([])
                with self.assertRaises(ValueError):
                    publish(session, url, artifact())
                self.assertEqual(session.calls, [])

    def test_rejects_ambiguous_docs_without_writing(self):
        session = ScriptedSession([
            ('GET', DRIVE + '/folder_1', FOLDER_INFO),
            ('GET', DRIVE, {'files': [DOC_INFO], 'nextPageToken': 'p2'}),
            ('GET', DRIVE, {'files': [{**DOC_INFO, 'id': 'doc_2'}]}),
        ])
        with self.assertRaises(PublishError):
            publish(session, FOLDER, artifact())
        self.assertEqual([method for method, _, _ in session.calls], ['GET'] * 3)

    def test_fails_if_write_is_not_visible_on_readback(self):
        session = ScriptedSession([
            ('GET', DRIVE + '/folder_1', FOLDER_INFO), ('GET', DRIVE, {'files': [DOC_INFO]}),
            ('GET', DOCS, document()), ('POST', DOCS + ':batchUpdate', {}), ('GET', DOCS, document()),
        ])
        with self.assertRaises(PublishError):
            publish(session, FOLDER, artifact())
        self.assertEqual(len(session.calls), 5)

    def test_stale_revision_failure_does_not_retry_write(self):
        session = ScriptedSession([
            ('GET', DRIVE + '/folder_1', FOLDER_INFO), ('GET', DRIVE, {'files': [DOC_INFO]}),
            ('GET', DOCS, document()), ('POST', DOCS + ':batchUpdate', {'error': 'details'}, 400),
        ])
        with self.assertRaisesRegex(PublishError, 'HTTP 400'):
            publish(session, FOLDER, artifact())
        self.assertEqual(len(session.calls), 4)

    def test_existing_marker_with_modified_text_fails_without_writing(self):
        data = artifact()
        text = render(data)[0]['insertText']['text']
        changed = text.replace('Campo', 'Plano')
        bounds = {'startIndex': 1, 'endIndex': len(text.encode('utf-16-le')) // 2}
        session = ScriptedSession([
            ('GET', DRIVE + '/folder_1', FOLDER_INFO), ('GET', DRIVE, {'files': [DOC_INFO]}),
            ('GET', DOCS, document(changed + '\n', bounds)),
        ])
        with self.assertRaisesRegex(PublishError, 'marca del piloto'):
            publish(session, FOLDER, data)
        self.assertEqual(len(session.calls), 3)

    def test_incomplete_shared_drive_lookup_does_not_create_a_doc(self):
        session = ScriptedSession([
            ('GET', DRIVE + '/folder_1', {**FOLDER_INFO, 'driveId': 'shared_1'}),
            ('GET', DRIVE, {'incompleteSearch': True}),
        ])
        with self.assertRaisesRegex(PublishError, 'búsqueda completa'):
            publish(session, FOLDER, artifact())
        params = session.calls[1][2]['params']
        self.assertEqual(params['driveId'], 'shared_1')
        self.assertEqual(params['corpora'], 'drive')
        self.assertEqual(params['includeItemsFromAllDrives'], 'true')
