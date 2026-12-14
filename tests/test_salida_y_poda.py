import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from scripts import local_state, podar_lotes


class SalidaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.previo = os.environ.get('STUDIES_STATE_DIR')
        os.environ['STUDIES_STATE_DIR'] = self.tmp.name

    def tearDown(self):
        if self.previo is None:
            os.environ.pop('STUDIES_STATE_DIR', None)
        else:
            os.environ['STUDIES_STATE_DIR'] = self.previo
        self.tmp.cleanup()

    def test_corta_pasa_intacta(self):
        self.assertEqual(local_state.salida('{"ok": true}'), '{"ok": true}')

    def test_larga_se_vuelca_y_devuelve_recibo(self):
        texto = 'x' * 20000
        resultado = local_state.salida(texto, nombre='prueba', resumen={'ancla': 'h.1'})
        self.assertLess(len(resultado.encode('utf-8')), local_state.LIMITE_SALIDA)
        datos = json.loads(resultado)
        self.assertEqual(datos['ancla'], 'h.1')
        self.assertEqual(datos['bytes'], 20000)
        volcado = Path(datos['volcado'])
        self.assertTrue(volcado.is_file())
        self.assertEqual(volcado.read_text(encoding='utf-8'), texto)
        self.assertIn('logs', volcado.parent.name or str(volcado.parent))

    def test_recibo_es_una_linea(self):
        linea = local_state.recibo(estado='ok', ancla='h.9')
        self.assertNotIn('\n', linea)
        self.assertEqual(json.loads(linea)['estado'], 'ok')


class PodaTest(unittest.TestCase):
    def _lote(self, root, nombre, publicado):
        lote = Path(root) / nombre
        lote.mkdir(parents=True)
        (lote / 'manifiesto.json').write_text('{}', encoding='utf-8')
        (lote / 'cotejo.json').write_text('{}', encoding='utf-8')
        (lote / 'apuntes-revisados.md').write_text('# T\n', encoding='utf-8')
        (lote / 'publicar_rest.py').write_text('# script\n', encoding='utf-8')
        (lote / 'pagina-01.png').write_bytes(b'\x89PNG' + b'0' * 5000)
        if publicado:
            (lote / 'antes-publicar-rest.json').write_bytes(b'{"doc": 1}' + b' ' * 8000)
        return lote

    def test_solo_poda_lotes_publicados(self):
        with tempfile.TemporaryDirectory() as tmp:
            publicado = self._lote(tmp, 'publicado', True)
            borrador = self._lote(tmp, 'borrador', False)
            inventario = podar_lotes.plan(tmp)
            por_nombre = {i['lote']: i for i in inventario}
            self.assertTrue(por_nombre['publicado']['publicado'])
            self.assertFalse(por_nombre['borrador']['publicado'])
            self.assertEqual(sorted(por_nombre['publicado']['archivos']),
                             ['antes-publicar-rest.json', 'pagina-01.png'])
            self.assertEqual(por_nombre['borrador']['archivos'], [])
            self.assertGreater(por_nombre['publicado']['bytes'], 12000)

            liberado = podar_lotes.aplicar(inventario)
            self.assertEqual(liberado, por_nombre['publicado']['bytes'])
            self.assertFalse((publicado / 'pagina-01.png').exists())
            self.assertFalse((publicado / 'antes-publicar-rest.json').exists())
            self.assertTrue((publicado / 'apuntes-revisados.md').is_file())
            self.assertTrue((publicado / 'manifiesto.json').is_file())
            self.assertTrue((publicado / 'publicar_rest.py').is_file())
            self.assertTrue((borrador / 'pagina-01.png').is_file())

    def test_dry_run_no_borra(self):
        with tempfile.TemporaryDirectory() as tmp:
            lote = self._lote(tmp, 'publicado', True)
            with contextlib.redirect_stdout(io.StringIO()):
                podar_lotes.main(['--raiz', tmp])
            self.assertTrue((lote / 'pagina-01.png').exists())


if __name__ == '__main__':
    unittest.main()
