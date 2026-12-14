"""Cliente no interactivo de NotebookLM para la sincronización de estudios."""
from contextlib import closing, contextmanager
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import requests

try:
    from google.auth.exceptions import GoogleAuthError
except ImportError:
    _AUTH_ERRORS = ()
else:
    _AUTH_ERRORS = (GoogleAuthError,)

API = 'https://notebook.googleapis.com'
TIMEOUT = (10, 120)
OAUTH_SCOPE = 'https://www.googleapis.com/auth/notebook'
_ID = r'[A-Za-z0-9_-]+'
FORMATOS_EXCEL = frozenset({'.xlsx', '.xlsm'})
_MIME = {
    '.pdf': 'application/pdf',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    '.odt': 'application/vnd.oasis.opendocument.text',
    '.epub': 'application/epub+zip',
    '.rtf': 'application/rtf',
    '.hwp': 'application/x-hwp',
    '.hwpx': 'application/zip',
    '.csv': 'text/csv',
    '.txt': 'text/plain',
    '.md': 'text/markdown',
    '.markdown': 'text/markdown',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.gif': 'image/gif',
    '.bmp': 'image/bmp',
    '.tif': 'image/tiff',
    '.tiff': 'image/tiff',
    '.3gp': 'audio/3gpp',
    '.aac': 'audio/aac',
    '.aiff': 'audio/aiff',
    '.flac': 'audio/flac',
    '.m4a': 'audio/m4a',
    '.mp3': 'audio/mpeg',
    '.ogg': 'audio/ogg',
    '.opus': 'audio/ogg',
    '.wav': 'audio/wav',
    '.wma': 'audio/x-ms-wma',
}


class ErrorSubida(RuntimeError):
    """Fallo de NotebookLM apto para incluir en el informe local."""


def abrir_sesion():
    """Abre una sesión con credenciales locales, sin iniciar un flujo interactivo."""
    override = os.environ.get('STUDIES_NOTEBOOK_OAUTH')
    local = os.environ.get('LOCALAPPDATA')
    if not override and not local:
        raise ErrorSubida('Configure STUDIES_NOTEBOOK_OAUTH o LOCALAPPDATA para NotebookLM.')
    path = Path(override).expanduser() if override else Path(local) / 'hermes' / 'notebooklm_oauth.json'
    try:
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2.credentials import Credentials
    except ImportError:
        raise ErrorSubida('Se requiere google-auth para conectar con NotebookLM.') from None
    try:
        credentials = Credentials.from_authorized_user_file(path, scopes=[OAUTH_SCOPE])
    except (OSError, ValueError, TypeError):
        raise ErrorSubida('No se pudieron cargar las credenciales OAuth de NotebookLM.') from None
    # No reenviar escrituras automáticamente si el servidor responde 401.
    return AuthorizedSession(credentials, refresh_timeout=TIMEOUT[0], max_refresh_attempts=0)


def id_cuaderno(name):
    match = re.fullmatch(rf'(?:notebooks/)?({_ID})', name) if isinstance(name, str) else None
    if not match:
        raise ValueError('Identificador de cuaderno no válido.')
    return match[1]


def solicitud(session, method, path, **kwargs):
    """Solicita un objeto JSON sin seguir redirecciones ni registrar datos remotos."""
    if not path.startswith(('/v1/', '/upload/v1/')):
        raise ValueError('Ruta de NotebookLM no válida.')
    try:
        response = session.request(method, API + path, allow_redirects=False, timeout=TIMEOUT, **kwargs)
    except _AUTH_ERRORS:
        raise ErrorSubida('No se pudo autenticar la sesión de NotebookLM.') from None
    except requests.RequestException:
        raise ErrorSubida('No se pudo conectar con NotebookLM.') from None
    with closing(response):
        if not 200 <= response.status_code < 300:
            raise ErrorSubida(f'NotebookLM respondió con HTTP {response.status_code}.')
        try:
            result = response.json()
        except ValueError:
            raise ErrorSubida('NotebookLM no devolvió JSON válido.') from None
        if not isinstance(result, dict):
            raise ErrorSubida('NotebookLM no devolvió un objeto JSON.')
        return result


def listar_cuadernos(session):
    """Agrupa cuadernos propios por título exacto sin ocultar títulos repetidos."""
    params = {'pageSize': 100, 'filter': 'notebook.is_owner = true'}
    titles, seen = {}, set()
    while True:
        page = solicitud(session, 'GET', '/v1/notebooks', params=params)
        notebooks = page.get('notebooks', [])
        if not isinstance(notebooks, list):
            raise ErrorSubida('Lista de cuadernos no válida.')
        for notebook in notebooks:
            if not isinstance(notebook, dict) or not isinstance(notebook.get('displayName', ''), str):
                raise ErrorSubida('Cuaderno de NotebookLM no válido.')
            try:
                nid = id_cuaderno(notebook.get('name'))
            except ValueError:
                raise ErrorSubida('Cuaderno de NotebookLM no válido.') from None
            titles.setdefault(notebook.get('displayName', ''), set()).add(nid)
        cursor = page.get('nextPageToken', '')
        if not isinstance(cursor, str) or cursor in seen:
            raise ErrorSubida('Token de página de cuadernos no válido o repetido.')
        if not cursor:
            return titles
        seen.add(cursor)
        params = params | {'pageToken': cursor}


def subir(session, notebook, ready, mime):
    """Envía un archivo y devuelve el ID y estado de la fuente declarada."""
    nid = id_cuaderno(notebook)
    ready = Path(ready)
    with ready.open('rb') as body:
        source = solicitud(session, 'POST', f'/upload/v1/notebooks/{nid}/sources:upload',
                           params={'uploadType': 'media', 'source.displayName': ready.name},
                           headers={'Content-Type': mime}, data=body)
    source = source.get('source', source)
    if not isinstance(source, dict):
        raise ErrorSubida('NotebookLM devolvió una fuente no válida.')
    name, state = source.get('name'), source.get('state')
    match = re.fullmatch(rf'notebooks/{nid}/sources/({_ID})', name) if isinstance(name, str) else None
    if not match or not isinstance(state, str) or not state:
        raise ErrorSubida('NotebookLM devolvió una fuente no válida para el cuaderno.')
    return match[1], state


def tipo_archivo(path):
    """Devuelve el tipo del archivo listo para subir, o None si no se admite."""
    suffix = Path(path).suffix.lower()
    return 'text/markdown' if suffix in FORMATOS_EXCEL else _MIME.get(suffix)


def _linea(value):
    return str(value).replace('\r', r'\r').replace('\n', r'\n')


def _escribir_hoja(out, sheet, cached):
    out.write(f'## {_linea(sheet.title)}\n\n')
    sheet.reset_dimensions()
    cached.reset_dimensions()
    with closing(sheet.iter_rows()) as formulas, closing(cached.iter_rows(values_only=True)) as values:
        for row, cached_row in zip(formulas, values, strict=True):
            for cell, saved in zip(row, cached_row, strict=True):
                value = cell.value
                if value is None:
                    continue
                if cell.data_type == 'f':
                    if not isinstance(value, str):
                        value = getattr(value, 'text', None) or '[fórmula de tabla]'
                    if saved is not None:
                        value = f'{value} [valor guardado: {saved}]'
                out.write(f'    {cell.coordinate}: {_linea(value)}\n')
    out.write('\n')


def _convertir_excel(path, target):
    try:
        from openpyxl import load_workbook
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError:
        raise ErrorSubida('Se requiere openpyxl para preparar hojas de cálculo.') from None
    options = dict(read_only=True, keep_vba=False, keep_links=False)
    try:
        with (path.open('rb') as source, path.open('rb') as cache,
              closing(load_workbook(source, **options)) as book,
              closing(load_workbook(cache, data_only=True, **options)) as saved,
              target.open('w', encoding='utf-8') as out):
            for sheet in book.worksheets:
                if sheet.sheet_state == 'visible':
                    _escribir_hoja(out, sheet, saved[sheet.title])
    except (OSError, ValueError, TypeError, KeyError, IndexError, BadZipFile, InvalidFileException, ParseError):
        raise ErrorSubida('No se pudo leer o convertir la hoja de cálculo.') from None


@contextmanager
def preparar_archivo(path):
    """Conserva el nombre base y elimina la conversión al terminar de usarla."""
    path = Path(path)
    if path.suffix.lower() not in FORMATOS_EXCEL:
        yield path
        return
    with TemporaryDirectory(prefix='estudios-notebooklm-') as directory:
        target = Path(directory) / path.with_suffix('.md').name
        _convertir_excel(path, target)
        yield target
