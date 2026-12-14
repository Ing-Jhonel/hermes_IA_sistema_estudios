"""Cliente de solo lectura para los servicios web de Moodle UNJBG."""
from html import unescape
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import unicodedata
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit

import requests

SITE_URL = 'https://aula.unjbg.edu.pe'
REST_URL = f'{SITE_URL}/webservice/rest/server.php'
WORKERS = 3
TIMEOUT = 30


class MoodleError(Exception):
    """Fallo de Moodle que puede mostrarse sin exponer credenciales."""


def load_token():
    token = os.environ.get('UNJBG_TOKEN', '').strip()
    if token:
        return token
    home = os.environ.get('HERMES_HOME')
    local = os.environ.get('LOCALAPPDATA')
    try:
        base = Path(home) if home else Path(local) / 'hermes' if local else Path.home() / '.hermes'
        lines = (base / '.env').read_text(encoding='utf-8-sig').splitlines()
    except (OSError, UnicodeError, RuntimeError):
        lines = []
    for line in lines:
        match = re.fullmatch(r'''\s*(?:export\s+)?UNJBG_TOKEN\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s#'"]+))\s*(?:#.*)?''', line)
        if match:
            token = next(value for value in match.groups() if value is not None).strip()
            if token:
                return token
    raise MoodleError('Configura UNJBG_TOKEN en el entorno o en el archivo .env de Hermes.')


def positive_id(value):
    if isinstance(value, str) and re.fullmatch(r'[0-9]+', value.strip()):
        try:
            value = int(value)
        except ValueError:
            return None
    return value if type(value) is int and value > 0 else None


def _rest(token, function, params=None):
    data = dict(params or {}, wstoken=token, wsfunction=function, moodlewsrestformat='json')
    try:
        with requests.post(REST_URL, data=data, allow_redirects=False, timeout=TIMEOUT) as reply:
            if not 200 <= reply.status_code < 300:
                raise MoodleError(f'{function}: HTTP {reply.status_code}.')
            payload = reply.json()
    except ValueError:
        raise MoodleError(f'{function}: respuesta JSON inválida.') from None
    except requests.RequestException:
        raise MoodleError(f'{function}: no se pudo conectar con Moodle.') from None
    if isinstance(payload, dict) and ('exception' in payload or 'errorcode' in payload):
        raise MoodleError(f'{function}: Moodle rechazó la consulta.')
    return payload


def _material_get_courses(token):
    site = _rest(token, 'core_webservice_get_site_info')
    userid = positive_id(site.get('userid')) if isinstance(site, dict) else None
    if not userid:
        raise MoodleError('Moodle no devolvió un ID de usuario válido.')
    courses = _rest(token, 'core_enrol_get_users_courses', {'userid': userid})
    if not isinstance(courses, list) or any(
        not isinstance(course, dict) or not positive_id(course.get('id')) for course in courses
    ):
        raise MoodleError('Moodle no devolvió una lista válida de cursos.')
    return courses


def _material_text(value):
    return ' '.join(unescape(str(value or '')).split())


def _course_names(course):
    return [_material_text(course.get(key)) for key in ('fullname', 'shortname', 'idnumber')]


def _material_period_matches(course, periodo):
    periodo = periodo.strip()
    if not periodo:
        return True
    match = re.fullmatch(r'(\d{4})\s*[-–]\s*(II?)', periodo, re.I)
    if not match:
        raise ValueError('Usa un período AAAA-I o AAAA-II.')
    year, term = match.groups()
    pattern = rf'(?<!\w)(?:{year}|{year[-2:]})\s*[-–]\s*{term}(?!\w)'
    return any(re.search(pattern, name, re.I) for name in _course_names(course))


def _normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFD', _material_text(text).casefold())
                   if not unicodedata.combining(c))


def select_courses(courses, selection):
    """Devuelve los cursos elegidos o un error estructurado para el reporte."""
    query = _normalized(selection)
    if not query:
        return courses, None
    if cid := positive_id(query):
        found = [course for course in courses if positive_id(course.get('id')) == cid]
    else:
        candidates = [(course, [_normalized(name) for name in _course_names(course)]) for course in courses]
        found = [course for course, names in candidates if query in names]
        if not found:
            found = [course for course, names in candidates if any(query in name for name in names)]
    if len(found) == 1:
        return found, None
    if not found:
        return [], {'ok': False, 'codigo': 'curso_no_encontrado', 'error': 'No se encontró el curso.'}
    return [], {'ok': False, 'codigo': 'curso_ambiguo', 'error': 'Varios cursos coinciden con la búsqueda.',
                'opciones': [{key: course.get(key) for key in ('id', 'fullname', 'shortname')} for course in found]}


def _dict_rows(value):
    return isinstance(value, list) and all(isinstance(row, dict) for row in value)


def _material_get_sections(token, courseid):
    try:
        sections = _rest(token, 'core_course_get_contents', {'courseid': courseid})
        if not _dict_rows(sections) or any(not _dict_rows(sec.get('modules', [])) for sec in sections):
            raise MoodleError('Moodle no devolvió secciones válidas.')
    except MoodleError as exc:
        return [], str(exc)
    return sections, None


def _aula_get_assignments(token, courses):
    if not courses:
        return {}, None, 0
    args = {f'courseids[{i}]': course['id'] for i, course in enumerate(courses)}
    try:
        result = _rest(token, 'mod_assign_get_assignments', args)
        if not isinstance(result, dict) or not _dict_rows(result.get('courses')):
            raise MoodleError('Moodle no devolvió una lista válida de cursos con tareas.')
        warnings = result.get('warnings', [])
        if not isinstance(warnings, list):
            raise MoodleError('Moodle no devolvió advertencias válidas.')
        assignments = {}
        for course in result['courses']:
            cid = positive_id(course.get('id'))
            tasks = course.get('assignments')
            if not cid or not _dict_rows(tasks) or any(not positive_id(task.get('id')) for task in tasks):
                raise MoodleError('Moodle no devolvió una lista válida de tareas.')
            assignments[cid] = {positive_id(task['id']): task for task in tasks}
        return assignments, None, len(warnings)
    except MoodleError as exc:
        return {}, str(exc), 0


def get_state(token, task):
    aid = positive_id(task.get('id'))
    if not aid:
        return None, 'ID de tarea no disponible.'
    try:
        result = _rest(token, 'mod_assign_get_submission_status', {'assignid': aid})
    except MoodleError as exc:
        return None, str(exc)
    attempt = result.get('lastattempt') if isinstance(result, dict) else None
    if isinstance(attempt, dict):
        submission = attempt.get('teamsubmission') or attempt.get('submission')
        status = submission.get('status') if isinstance(submission, dict) else None
        if status == 'submitted':
            return True, None
        if status in ('new', 'draft', 'reopened'):
            return False, None
    return None, 'Estado de entrega no disponible.'


def _site_parts(url):
    if not isinstance(url, str) or re.search(r'[\\\x00-\x1f\x7f]', url):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme == 'https' and parts.netloc.lower() in ('aula.unjbg.edu.pe', 'aula.unjbg.edu.pe:443'):
        return parts
    if url.startswith('/') and not url.startswith('//') and not parts.netloc:
        return parts
    return None


def _material_module_url(module):
    parts = _site_parts(module.get('url'))
    if parts and re.fullmatch(r'/mod/[a-z][a-z0-9_]*/view\.php', parts.path):
        if re.fullmatch(r'id=[0-9]+', parts.query):
            return SITE_URL + parts.path + '?' + parts.query
    mid = positive_id(module.get('id'))
    kind = module.get('modname')
    if mid and isinstance(kind, str) and re.fullmatch(r'[a-z][a-z0-9_]*', kind):
        return f'{SITE_URL}/mod/{kind}/view.php?id={mid}'
    return ''


def _material_file_url(item, fallback):
    url = _url_de_descarga(item)
    return url.replace('/webservice/pluginfile.php', '/pluginfile.php', 1) if url else fallback


def _valid_file_path(path):
    return (path.startswith('/') and not path.endswith('/')
            and not re.search(r'[\\\x00-\x1f\x7f]', path)
            and not any(part in ('.', '..') for part in path.split('/')))


def _url_de_descarga(item):
    parts = _site_parts(item.get('fileurl'))
    if not parts:
        return ''
    path = parts.path.removeprefix('/webservice')
    endpoint = '/pluginfile.php'
    if path.startswith(endpoint + '/'):
        if not _valid_file_path(unquote(path[len(endpoint):])):
            return ''
    elif path == endpoint:
        files = [value for key, value in parse_qsl(parts.query, keep_blank_values=True) if key == 'file']
        if len(files) != 1 or not _valid_file_path(files[0]):
            return ''
        path += '?' + urlencode({'file': files[0]})
    else:
        return ''
    return requests.utils.requote_uri(SITE_URL + '/webservice' + path)


def _visible(item):
    return all(item.get(key) not in (False, 0, '0') for key in ('visible', 'uservisible'))


def _files(rows, default_type):
    if isinstance(rows, list):
        for item in rows:
            if (isinstance(item, dict) and item.get('type', default_type) == 'file'
                    and item.get('filename') not in ('', '.', None)):
                yield item


def _archivos_del_curso(sections, tasks):
    for section in sections:
        if not _visible(section):
            continue
        for module in section.get('modules', []):
            if not _visible(module):
                continue
            if module.get('modname') == 'assign':
                task = tasks.get(positive_id(module.get('instance')), {})
                for key in ('introfiles', 'introattachments', 'activityattachments'):
                    for item in _files(task.get(key), 'file'):
                        yield section, module, item
            else:
                for item in _files(module.get('contents'), None):
                    yield section, module, item


def _safe_name(name):
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(name)).strip(' .') or 'archivo'
    if re.fullmatch(r'CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[0-9¹²³]|LPT[0-9¹²³]', safe.split('.')[0].rstrip(), re.I):
        safe = '_' + safe
    return safe


def _nombre_local(name):
    safe = _safe_name(name)
    if len(safe) > 120:
        stem, ext = os.path.splitext(safe)
        ext = ext[:24].rstrip(' .')
        safe = stem[:120 - len(ext)].rstrip(' .') + ext
    return safe


MAX_BYTES = 200 * 1024 * 1024


def _descargar_archivo(session, token, url, item, target, root):
    url = _url_de_descarga({'fileurl': url})
    if not url:
        raise MoodleError('URL de descarga no admitida.')
    target, root = Path(target), Path(root)
    temp = None
    try:
        resolved = target.resolve()
        base = root.resolve()
        if target.is_symlink() or not resolved.is_relative_to(base) or resolved == base:
            raise MoodleError('La ruta de descarga está fuera del directorio permitido.')
        # Rechaza nombres especiales y flujos alternativos de Windows sin recortar el destino.
        if _safe_name(target.name) != target.name or any(
            _safe_name(p) != p for p in resolved.relative_to(base).parts
        ):
            raise MoodleError('Nombre de descarga no admitido.')
        target = resolved
        raw = item.get('filesize')
        expected = positive_id(raw)
        if raw not in (None, 0, '0', '') and not expected:
            raise MoodleError('Tamaño de archivo no válido.')
        if expected and expected > MAX_BYTES:
            raise MoodleError('El archivo supera 200 MiB.')
        with session.get(url, params={'token': token}, stream=True, allow_redirects=False, timeout=TIMEOUT) as reply:
            if reply.status_code != 200:
                raise MoodleError(f'Descarga de Moodle: HTTP {reply.status_code}.')
            declared = positive_id(reply.headers.get('Content-Length')) if not reply.headers.get('Content-Encoding') else None
            if declared and declared > MAX_BYTES:
                raise MoodleError('El archivo supera 200 MiB.')
            if expected and declared and expected != declared:
                raise MoodleError('El tamaño de descarga no coincide con lo esperado.')
            limit = min(MAX_BYTES, expected or MAX_BYTES, declared or MAX_BYTES)
            size = 0
            with NamedTemporaryFile(dir=target.parent, prefix='.moodle-', suffix='.part', delete=False) as output:
                temp = Path(output.name)
                for chunk in reply.iter_content(chunk_size=64 * 1024):
                    size += len(chunk)
                    if size > limit:
                        raise MoodleError('La descarga supera el tamaño permitido o esperado.')
                    output.write(chunk)
            if not size or (expected and size != expected) or (declared and size != declared):
                raise MoodleError('El tamaño de descarga no coincide con lo esperado.')
        temp.replace(target)
    except requests.RequestException:
        raise MoodleError('No se pudo descargar el archivo de Moodle.') from None
    except (OSError, ValueError, RuntimeError):
        raise MoodleError('No se pudo guardar el archivo descargado.') from None
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
