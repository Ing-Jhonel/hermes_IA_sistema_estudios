import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from PIL import Image
from scripts.archive_sources import prepare, ArchiveError
from scripts import notebook_client as n


class ArchiveTest(unittest.TestCase):
    def test_mixed_zip_prepares_pdf_markdown_native_and_reports_binary(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/'mixed.zip'
            for name in ('p10.png','p2.png'):
                with Image.new('RGB',(30,30),'red') as im: im.save(root/name)
            with ZipFile(path,'w') as z:
                for name in ('p10.png','p2.png'): z.write(root/name,'slides/'+name)
                z.writestr('schema.sql','CREATE TABLE alumnos (id INT);')
                z.writestr('lectura.txt','Tema de prueba')
                z.writestr('tools.exe',b'MZ\x00\x01')
            out=root/'out'; out.mkdir()
            with prepare(path,'mixed.zip','a'*64,out,n) as (sources, skipped):
                self.assertEqual([x[0] for x in sources], ['lectura.txt','schema.sql','Imágenes'])
                self.assertIn('alumnos',sources[1][1].read_text(encoding='utf-8')); self.assertTrue(sources[2][1].read_bytes().startswith(b'%PDF-'))
                self.assertEqual(len(skipped),1); self.assertEqual(skipped[0]['miembro'],'tools.exe')

    def test_rejects_path_traversal_even_when_input_is_zip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); src=root/'bad.zip'; out=root/'out'; out.mkdir()
            with ZipFile(src,'w') as z: z.writestr('../outside.txt','bad')
            with self.assertRaises(ArchiveError), prepare(src,'bad.zip','b'*64,out,n): pass
            self.assertFalse((root/'outside.txt').exists())
