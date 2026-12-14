import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import requests


def response(payload, status=200):
    reply = requests.Response()
    reply.status_code = status
    reply._content = json.dumps(payload).encode()
    reply._content_consumed = True
    return reply


class CoursesTests(unittest.TestCase):
    @patch('requests.post')
    def test_enrolments_use_authenticated_user_and_keep_order(self, post):
        from scripts import moodle_client as m

        rows = [{'id': 7, 'fullname': 'Second'}, {'id': 3, 'fullname': 'First'}]
        post.side_effect = [response({'userid': 12}), response(rows)]
        self.assertEqual(m._material_get_courses('test-token'), rows)
        for call, function in zip(post.call_args_list, (
            'core_webservice_get_site_info', 'core_enrol_get_users_courses',
        ), strict=True):
            self.assertEqual(call.args[0], 'https://aula.unjbg.edu.pe/webservice/rest/server.php')
            self.assertFalse(call.kwargs['allow_redirects'])
            self.assertGreater(call.kwargs['timeout'], 0)
            self.assertEqual(call.kwargs['data']['wstoken'], 'test-token')
            self.assertEqual(call.kwargs['data']['wsfunction'], function)
            self.assertEqual(call.kwargs['data']['moodlewsrestformat'], 'json')
        self.assertEqual(post.call_args.kwargs['data']['userid'], 12)

    @patch('requests.post')
    def test_moodle_error_does_not_repeat_server_text(self, post):
        from scripts import moodle_client as m

        post.return_value = response({'exception': 'moodle_exception', 'message': 'test-token'})
        with self.assertRaises(m.MoodleError) as error:
            m._material_get_courses('test-token')
        self.assertNotIn('test-token', str(error.exception))

    @patch('requests.post', side_effect=requests.ConnectionError('test-token'))
    def test_network_error_does_not_repeat_transport_text(self, post):
        from scripts import moodle_client as m

        with self.assertRaises(m.MoodleError) as error:
            m._material_get_courses('test-token')
        self.assertNotIn('test-token', str(error.exception))

    def test_token_lookup_prioritizes_environment_over_hermes_dotenv(self):
        from scripts import moodle_client as m

        with tempfile.TemporaryDirectory() as folder:
            env = Path(folder) / '.env'
            env.write_text('OTHER=ignore\nexport UNJBG_TOKEN="file-token" # comment\n', encoding='utf-8')
            with patch.dict('os.environ', {'HERMES_HOME': folder}, clear=True):
                self.assertEqual(m.load_token(), 'file-token')
                with patch.dict('os.environ', {'UNJBG_TOKEN': ' env-token '}):
                    self.assertEqual(m.load_token(), 'env-token')
                env.unlink()
                with self.assertRaisesRegex(m.MoodleError, 'UNJBG_TOKEN'):
                    m.load_token()


class ClassroomTests(unittest.TestCase):
    def test_period_matches_full_or_short_year_as_a_token(self):
        from scripts import moodle_client as m

        for name, expected in [('Curso 26-II A', True), ('2026-II Curso', True),
                               ('Curso 2026-III', False), ('Curso 12026-II', False)]:
            self.assertEqual(m._material_period_matches({'fullname': name}, '2026-II'), expected)
        self.assertTrue(m._material_period_matches({'shortname': 'CS-26-II'}, '2026-II'))
        self.assertTrue(m._material_period_matches({}, ''))

    def test_course_selection_prefers_exact_matches_and_reports_ambiguity(self):
        from scripts import moodle_client as m

        courses = [{'id': 1, 'fullname': 'Programación', 'shortname': 'CS'},
                   {'id': 2, 'fullname': 'Programación II', 'shortname': 'CS2'}]
        for identifier in ('programacion', 'cs', '1'):
            self.assertEqual(m.select_courses(courses, identifier), ([courses[0]], None))
        self.assertEqual(m.select_courses(courses, ''), (courses, None))
        selected, error = m.select_courses(courses, 'programa')
        self.assertFalse(selected)
        self.assertEqual(error['codigo'], 'curso_ambiguo')
        self.assertEqual(len(error['opciones']), 2)

    @patch('requests.post')
    def test_sections_keep_modules_and_surface_http_errors(self, post):
        from scripts import moodle_client as m

        sections = [{'id': 10, 'modules': [{'id': 31, 'modname': 'folder'}]}]
        post.side_effect = [response(sections), response({}, 429)]
        self.assertEqual(m._material_get_sections('secret', 7), (sections, None))
        self.assertEqual(post.call_args.kwargs['data']['courseid'], 7)
        rows, error = m._material_get_sections('secret', 7)
        self.assertEqual(rows, [])
        self.assertIn('HTTP 429', error)

    @patch('requests.post')
    def test_assignments_are_indexed_with_warnings_and_empty_input_skips_rest(self, post):
        from scripts import moodle_client as m

        self.assertEqual(m._aula_get_assignments('secret', []), ({}, None, 0))
        post.assert_not_called()
        task = {'id': '24', 'cmid': 35}
        post.return_value = response({'courses': [{'id': '7', 'assignments': [task]}], 'warnings': [{}]})
        self.assertEqual(m._aula_get_assignments('secret', [{'id': 7}]), ({7: {24: task}}, None, 1))
        self.assertEqual(post.call_args.kwargs['data']['courseids[0]'], 7)

    @patch('requests.post')
    def test_submission_status_distinguishes_drafts_submissions_and_missing_data(self, post):
        from scripts import moodle_client as m

        for status, expected in [('submitted', True), ('draft', False), ('new', False), ('unknown', None)]:
            post.return_value = response({'lastattempt': {'submission': {'status': status}}})
            self.assertIs(m.get_state('secret', {'id': 24})[0], expected)
        post.return_value = response({'lastattempt': {'teamsubmission': {'status': 'submitted'}}})
        self.assertIs(m.get_state('secret', {'id': 24})[0], True)
        self.assertEqual(post.call_args.kwargs['data']['assignid'], 24)

    def test_material_labels_and_display_links(self):
        from scripts import moodle_client as m

        self.assertEqual(m._material_text(' Redes&nbsp; &amp; Seguridad\n'), 'Redes & Seguridad')
        url = m._material_module_url({'id': 4, 'modname': 'folder'})
        self.assertEqual(url, f'{m.SITE_URL}/mod/folder/view.php?id=4')
        self.assertEqual(m._material_file_url({}, url), url)
        file = {'fileurl': f'{m.SITE_URL}/webservice/pluginfile.php/4/notas.pdf?token=secret'}
        self.assertEqual(m._material_file_url(file, url), f'{m.SITE_URL}/pluginfile.php/4/notas.pdf')


class DownloadTests(unittest.TestCase):
    def test_canonical_urls_preserve_legacy_keys_without_credentials(self):
        from scripts import moodle_client as m

        for path, canonical in [
            ('/pluginfile.php/42/á b.pdf?token=old#frag', '/webservice/pluginfile.php/42/%C3%A1%20b.pdf'),
            ('/webservice/pluginfile.php?file=%2F42%2Fa.pdf&token=old', '/webservice/pluginfile.php?file=%2F42%2Fa.pdf'),
        ]:
            self.assertEqual(m._url_de_descarga({'fileurl': m.SITE_URL + path}), m.SITE_URL + canonical)
        for url in ('https://other.invalid/pluginfile.php/42/a.pdf',
                    m.SITE_URL + '/pluginfile.php/../login/index.php',
                    m.SITE_URL + '/pluginfile.php/%2e%2e/login/index.php',
                    m.SITE_URL + '/pluginfile.php?file=/a&file=/b'):
            self.assertFalse(m._url_de_descarga({'fileurl': url}))

    def test_inventory_yields_only_visible_material_files_and_assignment_attachments(self):
        from scripts import moodle_client as m

        file = {'type': 'file', 'filename': 'a.pdf'}
        attachments = [{'filename': f'{i}.pdf'} for i in range(3)]
        sections = [{'modules': [{'modname': 'folder', 'contents': [file, {'type': 'directory'}]},
                                 {'modname': 'assign', 'instance': 7, 'contents': [file]},
                                 {'modname': 'resource', 'uservisible': False, 'contents': [file]}]},
                    {'visible': 0, 'modules': [{'modname': 'resource', 'contents': [file]}]}]
        tasks = {7: dict(zip(('introfiles', 'introattachments', 'activityattachments'),
                             ([a] for a in attachments)))}
        self.assertEqual([row[2] for row in m._archivos_del_curso(sections, tasks)], [file, *attachments])

    def test_local_name_is_safe_on_windows_and_keeps_extension(self):
        from scripts import moodle_client as m

        self.assertNotIn('/', m._nombre_local('../clase.pdf'))
        self.assertNotIn('\\', m._nombre_local('..\\clase.pdf'))
        self.assertNotEqual(m._nombre_local('CON.txt').casefold(), 'con.txt')
        self.assertTrue(m._nombre_local('a' * 255 + '.pdf').endswith('.pdf'))
        self.assertEqual(m._nombre_local('lectura 1.pdf'), 'lectura 1.pdf')

    def test_download_streams_to_target_without_following_redirects(self):
        from scripts import moodle_client as m

        url = m.SITE_URL + '/webservice/pluginfile.php/42/a.pdf'
        with tempfile.TemporaryDirectory() as folder, patch('requests.Session.get') as get:
            root = Path(folder)
            target = root / ('a' * 115 + ' [Moodle 0123456789abcdef].pdf')
            get.return_value = response(None)
            get.return_value._content = b'abcd'
            get.return_value._content_consumed = True
            m._descargar_archivo(requests.Session(), 'secret', url, {'filesize': 4}, target, root)
            self.assertEqual(target.read_bytes(), b'abcd')
            self.assertEqual(list(root.iterdir()), [target])
            self.assertEqual(get.call_args.args, (url,))
            self.assertEqual(get.call_args.kwargs['params'], {'token': 'secret'})
            self.assertFalse(get.call_args.kwargs['allow_redirects'])
            self.assertTrue(get.call_args.kwargs['stream'])

    def test_failed_download_leaves_existing_target_and_no_tempfile(self):
        from scripts import moodle_client as m

        url = m.SITE_URL + '/webservice/pluginfile.php/42/a.pdf'
        with tempfile.TemporaryDirectory() as folder, patch('requests.Session.get') as get:
            root = Path(folder)
            target = root / 'a.pdf'
            target.write_bytes(b'existing')
            with requests.Session() as session:
                for status, size in [(302, 4), (200, 5), (200, 200 * 1024 * 1024 + 1)]:
                    get.return_value = response(None, status)
                    get.return_value._content = b'abcd'
                    get.return_value._content_consumed = True
                    with self.assertRaises(m.MoodleError) as error:
                        m._descargar_archivo(session, 'secret', url, {'filesize': size}, target, root)
                    self.assertNotIn('secret', str(error.exception))
                    self.assertEqual(target.read_bytes(), b'existing')
                    self.assertEqual(list(root.iterdir()), [target])
                get.reset_mock()
                for bad_url, bad_target in [('https://other.invalid/pluginfile.php/1/a.pdf', target),
                                            (url, root.parent / 'outside.pdf')]:
                    with self.assertRaises(m.MoodleError):
                        m._descargar_archivo(session, 'secret', bad_url, {}, bad_target, root)
                get.assert_not_called()

    def test_stream_enforces_limit_without_size_metadata(self):
        from scripts import moodle_client as m

        url = m.SITE_URL + '/webservice/pluginfile.php/42/a.pdf'
        with (tempfile.TemporaryDirectory() as folder, requests.Session() as session,
              patch.object(m, 'MAX_BYTES', 3), patch.object(session, 'get') as get):
            root = Path(folder)
            get.return_value = response(None)
            get.return_value._content = b'abcd'
            with self.assertRaisesRegex(m.MoodleError, 'tamaño'):
                m._descargar_archivo(session, 'secret', url, {}, root / 'a.pdf', root)
            self.assertEqual(list(root.iterdir()), [])
