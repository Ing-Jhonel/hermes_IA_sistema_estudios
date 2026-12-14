import json
import os
import tempfile
import unittest
from pathlib import Path

from scripts import local_state, publicador_unico as pub

MD = """# Entrada de prueba

**Objetivo:** entender `q` y la **clave**.

## Tema principal

Texto con `variable` y **negrita** en la prosa.

- primera viñeta
- segunda viñeta

1. paso uno
2. paso dos

### Subtema

```c
int main(void)
{
    return 0;
}
```
"""


class FilasTest(unittest.TestCase):
    def test_construye_titulo_y_fuente(self):
        filas, bloques = pub.construir_filas(MD, 'Entrada de prueba', ['guia.pdf', 'codigo.c'])
        self.assertEqual(filas[0][0], 'H1')
        self.assertEqual(filas[0][1], 'Entrada de prueba')
        self.assertEqual(filas[1], ('SOURCE', 'Fuente: guia.pdf, codigo.c', {}))
        self.assertEqual(len(bloques), 1)

    def test_objetivo_y_marcas(self):
        filas, _ = pub.construir_filas(MD, 'Entrada de prueba', ['guia.pdf'])
        objetivo = filas[2]
        self.assertEqual(objetivo[0], 'BODY')
        self.assertEqual(objetivo[1], 'Objetivo: entender q y la clave.')
        marcado = [objetivo[1][a:b] for a, b in objetivo[2]['bold']]
        self.assertIn('Objetivo:', marcado)
        self.assertIn('clave', marcado)
        self.assertEqual([objetivo[1][a:b] for a, b in objetivo[2]['inline']], ['q'])

    def test_listas_y_subtema(self):
        filas, _ = pub.construir_filas(MD, 'Entrada de prueba', ['guia.pdf'])
        tipos = [t for t, _, _ in filas]
        self.assertEqual(tipos.count('UL'), 2)
        self.assertEqual(tipos.count('OL'), 2)
        self.assertIn('SUB', tipos)
        numerados = [extra['number'] for t, _, extra in filas if t == 'OL']
        self.assertEqual(numerados, [1, 2])

    def test_bloque_de_codigo_con_extremos(self):
        filas, bloques = pub.construir_filas(MD, 'Entrada de prueba', ['guia.pdf'])
        codigo = [(s, e) for t, s, e in filas if t == 'CODE']
        self.assertEqual(codigo[0][0], 'int main(void)')
        self.assertTrue(codigo[0][1]['first'])
        self.assertFalse(codigo[0][1]['last'])
        self.assertTrue(codigo[-1][1]['last'])

    def test_rechaza_tablas(self):
        with self.assertRaises(pub.PublicacionError):
            pub.construir_filas('# T\n\n**Objetivo:** x\n\n## T\n\n| a | b |\n', 'T', ['a.pdf'])

    def test_rechaza_dos_titulos(self):
        with self.assertRaises(pub.PublicacionError):
            pub.construir_filas('# T\n\n**Objetivo:** x\n\n## A\n\n# Otra\n', 'T', ['a.pdf'])

    def test_rechaza_sin_objetivo(self):
        with self.assertRaises(pub.PublicacionError):
            pub.construir_filas('# T\n\n## A\n\ntexto\n', 'T', ['a.pdf'])


class EntradaTest(unittest.TestCase):
    def _lote(self, tmp, unresolved=()):
        lote = Path(tmp)
        original = lote / 'guia.pdf'
        original.write_bytes(b'%PDF-1.4 prueba')
        sha = pub._sha(original)
        markdown = lote / 'apuntes-revisados.md'
        markdown.write_text(MD, encoding='utf-8')
        (lote / 'manifiesto.json').write_text(json.dumps({
            'module_id': 123, 'title': 'Entrada de prueba',
            'files': [{'name': 'guia.pdf', 'path': 'guia.pdf', 'url': 'https://aula/pluginfile.php/1/guia.pdf',
                       'sha256': sha}]}), encoding='utf-8')
        (lote / 'cotejo.json').write_text(json.dumps({
            'pages': [1], 'unresolved': list(unresolved), 'sha256': pub._sha(markdown),
            'source_sha256': {'guia.pdf': sha}}), encoding='utf-8')
        return lote

    def test_carga_valida(self):
        with tempfile.TemporaryDirectory() as tmp:
            entrada = pub.leer_entrada(self._lote(tmp))
            self.assertEqual(entrada['module_id'], 123)
            self.assertEqual(entrada['sha256'], pub._sha(Path(tmp) / 'apuntes-revisados.md'))

    def test_rechaza_pendientes(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(pub.PublicacionError):
                pub.leer_entrada(self._lote(tmp, unresolved=['falta POSIX']))

    def test_rechaza_markdown_alterado(self):
        with tempfile.TemporaryDirectory() as tmp:
            lote = self._lote(tmp)
            (lote / 'apuntes-revisados.md').write_text(MD + '\nOtro.\n', encoding='utf-8')
            with self.assertRaises(pub.PublicacionError):
                pub.leer_entrada(lote)


class RegistroTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.previo = os.environ.get('STUDIES_STATE_DIR')
        os.environ['STUDIES_STATE_DIR'] = self.tmp.name
        self.cfg = pub.cargar_formato()
        self.entrada = {'module_id': 123, 'title': 'Entrada', 'sha256': 'a' * 64}

    def tearDown(self):
        if self.previo is None:
            os.environ.pop('STUDIES_STATE_DIR', None)
        else:
            os.environ['STUDIES_STATE_DIR'] = self.previo
        self.tmp.cleanup()

    def test_vigente_tras_registrar(self):
        registro = pub.cargar_registro()
        self.assertFalse(pub.esta_vigente(registro, self.entrada, self.cfg)[0])
        pub.registrar(registro, self.entrada, {'parrafos': 10, 'bloques': 1}, self.cfg, 'h.abc')
        pub.guardar_registro(registro)
        recargado = pub.cargar_registro()
        vigente, fila = pub.esta_vigente(recargado, self.entrada, self.cfg)
        self.assertTrue(vigente)
        self.assertEqual(fila['ancla'], 'h.abc')
        self.assertTrue(Path(self.tmp.name, 'estudio', 'publicaciones.json').is_file())

    def test_hash_distinto_no_es_vigente(self):
        registro = pub.cargar_registro()
        pub.registrar(registro, self.entrada, {'parrafos': 1}, self.cfg, 'h.abc')
        otro = {**self.entrada, 'sha256': 'b' * 64}
        self.assertFalse(pub.esta_vigente(registro, otro, self.cfg)[0])

    def test_cambio_de_formato_no_es_vigente(self):
        registro = pub.cargar_registro()
        pub.registrar(registro, self.entrada, {'parrafos': 1}, self.cfg, 'h.abc')
        otro_cfg = json.loads(json.dumps(self.cfg))
        otro_cfg['estilos']['tema']['color'] = '#C00000'
        vigente, _ = pub.esta_vigente(registro, self.entrada, otro_cfg)
        self.assertFalse(vigente)

    def test_huella_estable(self):
        self.assertEqual(pub.huella_estilos(self.cfg), pub.huella_estilos(pub.cargar_formato()))


if __name__ == '__main__':
    unittest.main()
