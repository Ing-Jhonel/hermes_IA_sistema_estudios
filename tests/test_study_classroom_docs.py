"""Pruebas offline para scripts/study_classroom_docs.py."""
from pathlib import Path
import unittest

from scripts import publicador_unico as p
from scripts import study_classroom_docs as scd


class FakeResp:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.ok = 200 <= status_code < 300

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self._responses = responses

    def get(self, url, params=None, timeout=None):
        if url not in self._responses:
            raise AssertionError(f'GET inesperado: {url}')
        return FakeResp(self._responses[url])


def _doc_payload(doc_id, title, tabs, cfg):
    margin = cfg['pagina']['margen_pt']
    col_style = {
        'columnProperties': [
            {'width': {'magnitude': 340}, 'paddingEnd': {'magnitude': cfg['pagina']['separacion_columnas_pt']}},
            {'width': {'magnitude': 340}, 'paddingEnd': {'magnitude': cfg['pagina']['separacion_columnas_pt']}},
        ],
        'columnSeparatorStyle': 'BETWEEN_EACH_COLUMN',
        'marginTop': {'magnitude': margin},
        'marginBottom': {'magnitude': margin},
        'marginRight': {'magnitude': margin},
        'marginLeft': {'magnitude': margin},
    }
    doc_tabs = []
    for tab_id, text in tabs:
        doc_tabs.append({
            'tabProperties': {'tabId': tab_id},
            'documentTab': {
                'documentStyle': {
                    'pageSize': {'width': {'magnitude': 792}, 'height': {'magnitude': 612}},
                },
                'body': {
                    'content': [
                        {'sectionBreak': {'sectionStyle': col_style}},
                        {'startIndex': 1, 'endIndex': 1 + len(text) + 1,
                         'paragraph': {'elements': [{'textRun': {'content': text + '\n'}}]}},
                    ]
                },
            },
        })
    return {'documentId': doc_id, 'title': title, 'revisionId': 'rev-1', 'tabs': doc_tabs}


def _entry(markdown, title='Ingeniería de Software — S11'):
    return {
        'lote': Path('lote-prueba'),
        'key': 'classroom:curso-1:S11',
        'title': title,
        'files': [{'name': 'Guia.pdf', 'url': 'https://drive.google.com/file/d/abc/view'}],
        'markdown': markdown,
        'sha256': '0' * 64,
    }


class ParseTest(unittest.TestCase):
    def test_extrae_tabla_limpia_y_conserva_prosa(self):
        md = (
            '# Ingeniería de Software — S11\n\n'
            'Objetivo: Entender pruebas.\n\n'
            '## Tema uno\n\n'
            'Comparación breve.\n\n'
            '| Criterio | A | B |\n'
            '| --- | --- | --- |\n'
            '| Coste | Bajo | Alto |\n'
            '| Velocidad | Rápida | Media |\n\n'
            'Cierre breve.\n'
        )
        rows, prose, tables, _ = scd.parse(_entry(md))
        self.assertEqual(len(tables), 1)
        marker = next(iter(tables))
        self.assertEqual(tables[marker], [
            ['Criterio', 'A', 'B'],
            ['Coste', 'Bajo', 'Alto'],
            ['Velocidad', 'Rápida', 'Media'],
        ])
        self.assertIn(marker, [r[1] for r in rows])
        self.assertNotIn(marker, [r[1] for r in prose])

    def test_rechaza_negrita_o_codigo_en_tabla(self):
        for bad_cell in ('**Alto**', '`var`'):
            md = (
                'Objetivo: Probar tabla.\n\n'
                '## Tema\n\n'
                '| Criterio | Valor |\n'
                '| --- | --- |\n'
                f'| Uno | {bad_cell} |\n'
            )
            with self.assertRaisesRegex(p.PublicacionError, 'texto limpio'):
                scd.parse(_entry(md))

    def test_rechaza_tabla_irregular_y_fila_sin_barra(self):
        irregular = (
            'Objetivo: Probar.\n\n## Tema\n\n'
            '| A | B |\n| --- | --- |\n| Solo una |\n'
        )
        with self.assertRaisesRegex(p.PublicacionError, 'irregular'):
            scd.parse(_entry(irregular))

        sin_barra = (
            'Objetivo: Probar.\n\n## Tema\n\n'
            '| A | B\n| --- | --- |\n| 1 | 2 |\n'
        )
        with self.assertRaisesRegex(p.PublicacionError, 'barra final'):
            scd.parse(_entry(sin_barra))


class ReadAndRunTest(unittest.TestCase):
    def setUp(self):
        self.cfg = p.cargar_formato()
        self.doc_id = 'doc-classroom-123'
        self.folder_id = 'folder-is'
        self.url = f'https://docs.googleapis.com/v1/documents/{self.doc_id}'
        self.meta_url = p.DRIVE + self.doc_id
        self.acl_url = p.DRIVE + self.doc_id + '/permissions'

    def _base_responses(self, doc_payload, perms=None):
        return {
            self.meta_url: {
                'id': self.doc_id,
                'name': doc_payload['title'],
                'mimeType': 'application/vnd.google-apps.document',
                'parents': [self.folder_id],
                'trashed': False,
                'capabilities': {'canEdit': True},
            },
            self.acl_url: {
                'permissions': perms if perms is not None else [
                    {'id': 'p1', 'type': 'user', 'role': 'owner'}
                ]
            },
            self.url: doc_payload,
        }

    def test_read_acepta_titulo_y_pestana_distintos_si_son_unicos(self):
        payload = _doc_payload(self.doc_id, 'Ingeniería de Software — Apuntes', [('t.custom', 'Inicio')], self.cfg)
        session = FakeSession({self.url: payload})
        doc, tab, body = scd._read(session, self.url, self.doc_id)
        self.assertEqual(doc['title'], 'Ingeniería de Software — Apuntes')
        self.assertTrue(len(body) >= 2)
        self.assertIn('documentStyle', tab)

    def test_read_valida_titulo_y_tab_id_explicitos(self):
        payload = _doc_payload(
            self.doc_id, 'Curso IS', [('t.1', 'Uno'), ('t.2', 'Dos')], self.cfg
        )
        session = FakeSession({self.url: payload})
        with self.assertRaisesRegex(p.PublicacionError, 'varias pestañas'):
            scd._read(session, self.url, self.doc_id)
        with self.assertRaisesRegex(p.PublicacionError, 'título'):
            scd._read(session, self.url, self.doc_id, expected_title='Otro', expected_tab_id='t.2')
        _, _, body = scd._read(session, self.url, self.doc_id, expected_title='Curso IS', expected_tab_id='t.2')
        self.assertEqual(body[1]['paragraph']['elements'][0]['textRun']['content'], 'Dos\n')

    def test_run_dry_run_funciona_con_doc_de_otro_curso(self):
        payload = _doc_payload(self.doc_id, 'Ingeniería de Software — Apuntes', [('t.is', 'Contenido previo')], self.cfg)
        session = FakeSession(self._base_responses(payload))
        md = '# Ingeniería de Software — S11\n\nObjetivo: Aprender.\n\n## Tema\n\nTexto base.\n'
        result = scd.run(session, _entry(md), self.folder_id, self.doc_id, execute=False)
        self.assertEqual(result['doc_id'], self.doc_id)
        self.assertEqual(result['tablas'], 0)
        self.assertFalse(result['existe'])

    def test_acl_no_privada_es_rechazada(self):
        payload = _doc_payload(self.doc_id, 'Curso IS', [('t.is', 'Contenido')], self.cfg)
        perms = [{'id': 'p1', 'type': 'anyone', 'role': 'reader'}]
        session = FakeSession(self._base_responses(payload, perms=perms))
        md = '# Ingeniería de Software — S11\n\nObjetivo: Aprender.\n\n## Tema\n\nTexto base.\n'
        with self.assertRaisesRegex(p.PublicacionError, 'ACL no privada'):
            scd.run(session, _entry(md), self.folder_id, self.doc_id, execute=False)


if __name__ == '__main__':
    unittest.main()
