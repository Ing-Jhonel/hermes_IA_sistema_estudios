import unittest
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from scripts.aula import query, week, DEFAULT, CONFIG


class AulaTest(unittest.TestCase):
    def setUp(self):
        self.m = Mock()
        self.m._material_get_courses.return_value = [{'id': 1, 'fullname': 'Redes I'}]
        self.m._material_period_matches.return_value = True
        self.m.select_courses.side_effect = lambda courses, _: (courses, None)
        self.m.positive_id.side_effect = lambda n: int(n) if n else None
        self.m._material_text.side_effect = str
        self.m._material_module_url.return_value = 'https://moodle/material'
        self.m._material_file_url.return_value = 'https://moodle/pdf'
        self.m.SITE_URL = 'https://moodle'
        self.m.WORKERS = 2
        self.now = datetime(2026, 11, 25, 12, tzinfo=timezone.utc)
        self.start, self.end = week(self.now)
        self.m._material_get_sections.return_value = ([{'name': 'Unidad I', 'modules': [
            {'id': 9, 'instance': 1, 'modname': 'assign'},
            {'id': 10, 'instance': 2, 'modname': 'assign'},
            {'id': 11, 'modname': 'folder', 'name': 'Guías', 'contents': [
                {'type': 'file', 'filename': 'a.PDF'}, {'type': 'file', 'filename': 'b.xlsx'}]},
            {'id': 12, 'modname': 'resource', 'name': 'Lectura', 'contents': [{'type': 'file', 'filename': 'c.pdf'}]},
            {'id': 13, 'instance': 3, 'modname': 'assign', 'uservisible': False},
        ]}], None)
        self.m._aula_get_assignments.return_value = ({1: {
            1: {'id': 1, 'name': 'Laboratorio', 'duedate': self.start},
            2: {'id': 2, 'name': 'Informe', 'duedate': self.end},
            3: {'id': 3, 'name': 'Oculta', 'duedate': self.start},
        }}, None, 0)
        self.m.get_state.side_effect = lambda _, task: ({1: False, 2: True}[task['id']], None)

    def test_conjunta_respeta_orden_y_formato(self):
        text = query(self.m, dict(DEFAULT), now=self.now)['reporte']
        self.assertIn('▶️ Redes I\n\nUnidad I\n- 🔴 [Laboratorio](https://moodle/mod/assign/view.php?id=9)', text)
        self.assertLess(text.index('🟢 [Informe]'), text.index('📁 [Guías]'))
        self.assertIn('  - [a.PDF](https://moodle/pdf)', text)
        self.assertNotIn('Oculta', text)

    def test_pdf_sin_consultar_tareas(self):
        text = query(self.m, DEFAULT, vista='materiales', extension='pdf')['reporte']
        self.assertIn('Lectura', text)
        self.assertIn('a.PDF', text)
        self.assertNotIn('b.xlsx', text)
        self.m._aula_get_assignments.assert_not_called()
        self.m.get_state.assert_not_called()

    def test_presentacion_compartida_configurada(self):
        self.m._material_get_courses.return_value[0]['fullname'] = '26-II ESIS REDES I-B F2'
        sections = self.m._material_get_sections.return_value[0]
        sections[0]['name'] = 'Bienvenido al Aula Virtual UNJBG 2026-II'
        sections[0]['modules'].append({'id': 14, 'modname': 'folder', 'name': 'Vacía',
                                       'contents': [], 'contentsinfo': {'filescount': 0}})
        fmt = DEFAULT | json.loads(CONFIG.read_text(encoding='utf-8-sig'))
        self.assertEqual(query(self.m, fmt, vista='materiales')['reporte'],
                         'AULA VIRTUAL 2026-II\n\n▶️ REDES I — B F2\n\nBienvenida\n'
                         '- 📁 [Guías](https://moodle/material)\n'
                         '  - [a.PDF](https://moodle/pdf)\n'
                         '  - [b.xlsx](https://moodle/pdf)\n'
                         '- 💾 [Lectura](https://moodle/material)\n'
                         '- 📁 [Vacía](https://moodle/material): carpeta vacía.')
        heading = 'AULA VIRTUAL 2026-II\n\n▶️ REDES I — B F2\n\nBienvenida\n'
        for vista in ('tareas', 'todo'):
            with self.subTest(vista=vista):
                text = query(self.m, fmt, vista=vista)['reporte']
                self.assertTrue(text.startswith(heading + '- 🔴 [Laboratorio]('))
                self.assertIn('\n- 🟢 [Informe](', text)
                self.assertEqual('  - [a.PDF](https://moodle/pdf)' in text, vista == 'todo')
        self.assertNotIn('materiales', fmt)

    def test_semana_y_pendientes_antes_de_consultar_estados(self):
        text = query(self.m, DEFAULT, vista='tareas', estado='pendientes', fecha='esta-semana', now=self.now)['reporte']
        self.assertIn('Laboratorio', text)
        self.assertNotIn('Informe', text)
        self.assertNotIn('Lectura', text)
        self.m.get_state.assert_called_once()

    def test_semana_lunes_a_lunes_en_peru(self):
        start = datetime.fromtimestamp(self.start, timezone(timedelta(hours=-5)))
        self.assertEqual(start.isoformat(), '2026-11-23T00:00:00-05:00')
        self.assertEqual(self.end - self.start, 7 * 86400)

    def test_estado_desconocido_no_es_pendiente(self):
        self.m.get_state.side_effect = None
        self.m.get_state.return_value = (None, 'sin datos')
        result = query(self.m, DEFAULT, vista='tareas', estado='pendientes')
        self.assertTrue(result['parcial'])
        self.assertNotIn('Laboratorio', result['reporte'])

    def test_personalizar_sin_editar_codigo(self):
        fmt = DEFAULT | {'pendientes': 'TODO', 'linea': '{titulo} — {icono} — {url}'}
        self.assertIn('Laboratorio — TODO — https://moodle', query(self.m, fmt)['reporte'])

    def test_curso_ambiguo_no_consulta_secciones(self):
        self.m.select_courses.side_effect = None
        self.m.select_courses.return_value = ([], {'ok': False, 'codigo': 'curso_ambiguo'})
        self.assertEqual(query(self.m, DEFAULT, curso='Redes')['codigo'], 'curso_ambiguo')
        self.m._material_get_sections.assert_not_called()
