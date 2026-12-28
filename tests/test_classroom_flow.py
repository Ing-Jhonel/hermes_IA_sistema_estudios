import json
import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scripts import classroom_client as cc
from scripts import classroom_notebooks as cn
from scripts import classroom_semanas as cs
from scripts import publicador_unico as pub
from scripts import study_prepare as prep

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'


def docx_bytes(texto='Objetivo: probar el flujo de Classroom con un documento de ejemplo.'):
    import io
    buffer = io.BytesIO()
    xml = (f'<?xml version="1.0" encoding="UTF-8"?>'
           f'<w:document xmlns:w="{W}"><w:body>'
           f'<w:p><w:r><w:t>{texto}</w:t></w:r></w:p>'
           f'<w:p><w:r><w:t>Hola </w:t></w:r><w:r><w:t>mundo</w:t></w:r></w:p>'
           f'<w:tbl><w:tr><w:tc><w:p><w:r><w:t>A</w:t></w:r></w:p></w:tc>'
           f'<w:tc><w:p><w:r><w:t>B</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
           f'</w:body></w:document>')
    with ZipFile(buffer, 'w') as z:
        z.writestr('word/document.xml', xml)
    return buffer.getvalue()


class RespuestaFalsa:
    def __init__(self, payload=None, status=200, content=b''):
        self.status_code = status
        self._payload = payload
        self._content = content

    def json(self):
        return self._payload

    def iter_content(self, size):
        for i in range(0, len(self._content), size):
            yield self._content[i:i + size]

    def close(self):
        pass


class SemanaTest(unittest.TestCase):
    def test_reconoce_sxx_y_ignora_ruido(self):
        self.assertEqual(cc.semana('Práctica IS1-26 S07'), 'S07')
        self.assertEqual(cc.semana('Práctica IS1-s26 S10'), 'S10')
        self.assertEqual(cc.semana('Práctica S14-16'), 'S14')
        self.assertEqual(cc.semana('Práctica de laboratorio DS-S03'), 'S03')
        self.assertEqual(cc.semana('Guía práctica IS1-26 - S15'), 'S15')
        self.assertIsNone(cc.semana('Producto unidad 1'))
        self.assertIsNone(cc.semana('IS1-26 Informe del Producto de la Unidad II'))
        self.assertIsNone(cc.semana('Semana 5'))
        self.assertIsNone(cc.semana('S123'))


class AgruparTest(unittest.TestCase):
    def setUp(self):
        self.publicaciones = [
            {'tipo': 'courseWork', 'id': 't1', 'titulo': 'Práctica IS1-26 S07', 'url': 'u1',
             'estado': 'PUBLISHED', 'materials': [
                 {'driveFile': {'driveFile': {'id': 'd1', 'title': 'Guía principal'}}},
                 {'link': {'url': 'https://example.test'}}]},
            {'tipo': 'courseWorkMaterials', 'id': 'm1', 'titulo': 'Actividad previa IS1-26 S07', 'url': 'u2',
             'estado': 'PUBLISHED', 'materials': [
                 {'driveFile': {'driveFile': {'id': 'd2', 'title': 'Actividad'}}},
                 {'driveFile': {'driveFile': {'id': 'd1', 'title': 'Guía repetida'}}}]},
            {'tipo': 'courseWork', 'id': 't2', 'titulo': 'Producto unidad 1', 'url': 'u3',
             'estado': 'PUBLISHED', 'materials': []},
            {'tipo': 'courseWork', 'id': 't3', 'titulo': 'Práctica IS1-26 S08', 'url': 'u4',
             'estado': 'PUBLISHED', 'materials': [
                 {'driveFile': {'driveFile': {'id': 'd3', 'title': 'Otra'}}}]},
        ]

    def test_agrupa_por_semana_y_deduplica_por_id(self):
        semanas, omitidas = cc.agrupar(self.publicaciones)
        self.assertEqual(list(semanas), ['S07', 'S08'])
        s07 = semanas['S07']
        self.assertEqual([p['id'] for p in s07['publicaciones']], ['t1', 'm1'])
        self.assertEqual([a['id'] for a in s07['archivos']], ['d1', 'd2'])
        self.assertEqual(len(s07['duplicados']), 1)
        self.assertEqual(s07['duplicados'][0]['id'], 'd1')
        self.assertEqual([o['id'] for o in omitidas], ['t2'])

    def test_s02_solo_tiene_su_archivo(self):
        semanas, _ = cc.agrupar(self.publicaciones)
        self.assertEqual([a['id'] for a in semanas['S08']['archivos']], ['d3'])


class NombresTest(unittest.TestCase):
    def test_documento_de_google_gana_docx_y_se_limpia(self):
        nombre = cc.nombre_archivo('IS1-26 S07 - Laboratorio: Cerrar/Sprint',
                                   'application/vnd.google-apps.document')
        self.assertEqual(nombre, 'IS1-26 S07 - Laboratorio_ Cerrar_Sprint.docx')

    def test_pdf_binario_conserva_nombre(self):
        self.assertEqual(cc.nombre_archivo('Guía.pdf', 'application/pdf'), 'Guía.pdf')

    def test_nombres_unicos_sin_distinguir_mayusculas(self):
        usados = set()
        self.assertEqual(cc.nombre_unico('a.pdf', usados), 'a.pdf')
        self.assertEqual(cc.nombre_unico('A.PDF', usados), 'A (2).PDF')

    def test_omision_de_carpetas_y_formatos_raros(self):
        self.assertEqual(cc.motivo_omision('application/vnd.google-apps.folder'), 'carpeta')
        self.assertEqual(cc.motivo_omision('application/vnd.google-apps.form'), 'formulario')
        self.assertIsNotNone(cc.motivo_omision('application/vnd.google-apps.video'))
        self.assertIsNone(cc.motivo_omision('application/pdf'))
        self.assertIsNone(cc.motivo_omision('application/vnd.google-apps.document'))


class ExtraccionOfficeTest(unittest.TestCase):
    def test_docx_extrae_parrafos_y_tablas(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / 'F001.docx'
            ruta.write_bytes(docx_bytes())
            unidades = list(prep.read_units(ruta, Path(tmp)))
        self.assertEqual(len(unidades), 1)
        meta, texto = unidades[0]
        self.assertEqual(meta['method'], 'docx')
        self.assertEqual(meta['status'], 'ok')
        self.assertIn('Objetivo: probar', texto)
        self.assertIn('Hola mundo', texto)
        self.assertIn('A | B', texto)

    def test_pptx_extrae_una_unidad_por_diapositiva(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / 'F001.pptx'
            with ZipFile(ruta, 'w') as z:
                for numero in (2, 1):
                    z.writestr(f'ppt/slides/slide{numero}.xml',
                               f'<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                               f'xmlns:a="{A}"><p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r>'
                               f'<a:t>Contenido de la diapositiva numero {numero} con texto suficiente</a:t>'
                               f'</a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>')
            unidades = list(prep.read_units(ruta, Path(tmp)))
        self.assertEqual([m['page'] for m, _ in unidades], [1, 2])
        self.assertTrue(all(m['method'] == 'pptx' for m, _ in unidades))
        self.assertIn('diapositiva numero 1', unidades[0][1])

    def test_prepare_conserva_docx_y_genera_texto(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            fuente = raiz / 'guia.docx'
            fuente.write_bytes(docx_bytes())
            out = raiz / 'lote'
            manifiesto = prep.prepare(out, 'Ingeniería de Software I (2026)', 'Curso — S07',
                                      [prep.local_input(fuente)])
            self.assertEqual(manifiesto['units'][0]['method'], 'docx')
            self.assertFalse(manifiesto['needs_attention'])
            self.assertEqual((out / manifiesto['files'][0]['path']).read_bytes(), fuente.read_bytes())
            self.assertIn('Objetivo: probar', (out / '01-texto.md').read_text(encoding='utf-8'))


class FalsaClassroom:
    CURSOS = [{'id': 'c1', 'name': 'Curso Uno'}, {'id': 'c2', 'name': 'Curso Dos'}]

    def get(self, url, params=None, timeout=None, **kw):
        if url.endswith('/courses'):
            return RespuestaFalsa({'courses': self.CURSOS})
        raise AssertionError(f'URL inesperada: {url}')


class FalsaNotebook:
    def __init__(self):
        self.llamadas = []

    def request(self, method, url, **kw):
        self.llamadas.append((method, url, kw))
        if method == 'GET' and url.endswith('/v1/notebooks'):
            return RespuestaFalsa({'notebooks': [{'name': 'notebooks/n1', 'displayName': 'Curso Uno'}]})
        if method == 'POST' and url.endswith('/v1/notebooks'):
            return RespuestaFalsa({'name': 'notebooks/n2'})
        if method == 'GET' and url.endswith('/v1/notebooks/n2'):
            return RespuestaFalsa({'name': 'notebooks/n2', 'displayName': 'Curso Dos'})
        raise AssertionError(f'Llamada inesperada: {method} {url}')


class CuadernosTest(unittest.TestCase):
    def test_crea_solo_el_que_falta_y_no_sube_fuentes(self):
        notebook = FalsaNotebook()
        informe = cn.asegurar(FalsaClassroom(), notebook)
        self.assertEqual([c['course_id'] for c in informe['creados']], ['c2'])
        self.assertEqual([c['course_id'] for c in informe['existentes']], ['c1'])
        self.assertEqual(informe['errores'], [])
        self.assertFalse(any('/sources' in url for _, url, _ in notebook.llamadas))

    def test_simular_no_crea_nada(self):
        notebook = FalsaNotebook()
        informe = cn.asegurar(FalsaClassroom(), notebook, dry=True)
        self.assertEqual(informe['creados'], [])
        self.assertEqual([c['course_id'] for c in informe['por_crear']], ['c2'])
        self.assertFalse(any(m == 'POST' for m, _, _ in notebook.llamadas))


class FalsaDrive:
    def __init__(self, contenido):
        self.contenido = contenido

    def get(self, url, params=None, timeout=None, stream=False, **kw):
        if '/files/d1/export' in url:
            return RespuestaFalsa(content=self.contenido)
        if url.endswith('/files/d1'):
            return RespuestaFalsa({'id': 'd1', 'name': 'Guía',
                                   'mimeType': 'application/vnd.google-apps.document',
                                   'size': '100'})
        raise AssertionError(f'URL inesperada: {url}')


class SemanaPreparadaTest(unittest.TestCase):
    def test_prepara_entrada_con_entry_key_y_metadatos(self):
        with tempfile.TemporaryDirectory() as tmp:
            entorno = tempfile.TemporaryDirectory()
            previo = os.environ.get('STUDIES_STATE_DIR')
            os.environ['STUDIES_STATE_DIR'] = entorno.name
            try:
                entrada = {
                    'curso': 'Ingeniería de Software I (2026)', 'course_id': '875504007562',
                    'semana': 'S07', 'duplicados': [],
                    'publicaciones': [{'tipo': 'courseWork', 'id': 't1',
                                       'titulo': 'Práctica IS1-26 S07', 'url': 'u1'}],
                    'archivos': [{'id': 'd1', 'titulo': 'IS1-26 S07 - Guía',
                                  'url': 'https://docs.google.com/document/d/d1/edit'}],
                }
                out = Path(tmp) / 'lote'
                manifiesto, omitidos = cs.preparar_entrada(FalsaDrive(docx_bytes()), entrada, out)
                self.assertEqual(manifiesto['title'], 'Ingeniería de Software I (2026) — S07')
                self.assertEqual(manifiesto['entry_key'], 'classroom:875504007562:S07')
                self.assertEqual(manifiesto['classroom']['semana'], 'S07')
                self.assertEqual(omitidos, [])
                self.assertEqual(manifiesto['files'][0]['name'], 'IS1-26 S07 - Guía.docx')
                self.assertEqual(manifiesto['units'][0]['method'], 'docx')
                self.assertTrue((out / manifiesto['files'][0]['path']).is_file())
                self.assertIn('Objetivo: probar', (out / '01-texto.md').read_text(encoding='utf-8'))
            finally:
                if previo is None:
                    os.environ.pop('STUDIES_STATE_DIR', None)
                else:
                    os.environ['STUDIES_STATE_DIR'] = previo
                entorno.cleanup()

    def test_normaliza_semana(self):
        self.assertEqual(cs.normalizar_semana('11'), 'S11')
        self.assertEqual(cs.normalizar_semana('s5'), 'S05')
        self.assertEqual(cs.normalizar_semana('S05'), 'S05')
        with self.assertRaises(ValueError):
            cs.normalizar_semana('semana 5')


class RegistroTest(unittest.TestCase):
    def test_publicador_usa_entry_key_como_clave(self):
        cfg = pub.cargar_formato()
        registro = {'version': 1, 'publicaciones': {}}
        entrada = {'key': 'classroom:875504007562:S07', 'module_id': None, 'title': 'Curso — S07',
                   'sha256': 'b' * 64}
        pub.registrar(registro, entrada, {'parrafos': 4, 'bloques': 0, 'numerados': 0, 'vinetas': 1},
                      cfg, 'h.abc')
        self.assertIn('classroom:875504007562:S07', registro['publicaciones'])
        vigente, fila = pub.esta_vigente(registro, entrada, cfg)
        self.assertTrue(vigente)
        self.assertEqual(fila['ancla'], 'h.abc')

    def test_leer_entrada_toma_entry_key_del_manifiesto(self):
        with tempfile.TemporaryDirectory() as tmp:
            lote = Path(tmp)
            md = "# Curso — S07\n\n**Objetivo:** probar.\n\n## Tema\n\nTexto.\n"
            (lote / 'apuntes-revisados.md').write_text(md, encoding='utf-8')
            (lote / 'manifiesto.json').write_text(json.dumps({
                'entry_key': 'classroom:1:S07', 'title': 'Curso — S07',
                'files': []}), encoding='utf-8')
            (lote / 'cotejo.json').write_text(json.dumps({
                'unresolved': [], 'sha256': pub._sha(lote / 'apuntes-revisados.md'),
                'source_sha256': {}}), encoding='utf-8')
            entrada = pub.leer_entrada(lote)
            self.assertEqual(entrada['key'], 'classroom:1:S07')
            self.assertIsNone(entrada['module_id'])


if __name__ == '__main__':
    unittest.main()
