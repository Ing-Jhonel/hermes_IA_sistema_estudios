"""Deterministic Docs rendering and explicit publication for the manual pilot."""
from contextlib import closing
import re
from urllib.parse import urlsplit


TITLE = 'Explicaciones de cada documento'
_DIVIDER = '─' * 32
_BLACK, _RED, _BLUE = (0, 0, 0), (1, 0, 0), (0, 0, 1)
# Docs strips these code points from InsertText, which would invalidate ranges.
_INVALID_TEXT = re.compile(r'[\x00-\x08\x0c-\x1f\ud800-\udfff\ue000-\uf8ff]')
_ID = r'[A-Za-z0-9_-]+'
_FOLDER_URL = re.compile(rf'https://drive\.google\.com/drive/(?:u/[0-9]+/)?folders/({_ID})/?(?:\?usp=[a-z_]+)?')
_DRIVE = 'https://www.googleapis.com/drive/v3/files'
_DOCS = 'https://docs.googleapis.com/v1/documents'
_FOLDER_MIME = 'application/vnd.google-apps.folder'
_DOC_MIME = 'application/vnd.google-apps.document'
_FILE_FIELDS = 'id,name,mimeType,parents,trashed'


class PublishError(RuntimeError):
    """Destination, write, or read-back could not be verified."""


def _units(text):
    return len(text.encode('utf-16-le')) // 2


def _lines(value, single=False):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Se requiere texto no vacío para Google Docs.')
    value = value.replace('\r\n', '\n').replace('\r', '\n')
    if _INVALID_TEXT.search(value) or (single and '\n' in value):
        raise ValueError('Texto no válido para Google Docs.')
    return value.strip('\n').split('\n')


def _source_url(value):
    if value == '':  # Local PDFs have no public source URL.
        return None
    if not isinstance(value, str) or re.search(r'[\s\x00-\x1f\x7f\\]', value):
        raise ValueError('Enlace de archivo no válido.')
    url = urlsplit(value)
    if url.scheme not in ('https', 'http') or not url.hostname or url.username is not None:
        raise ValueError('El enlace de archivo debe ser HTTP(S), sin credenciales.')
    return value


def render(artifact, index=1):
    """Return Docs batch requests for one reviewed explanation; no I/O.

    The index must be a paragraph boundary in the document body. Briefs belong
    to the local index and are intentionally not rendered here.
    """
    if type(index) is not int or index < 1:
        raise ValueError('Índice de Google Docs no válido.')
    text, styles, position = [], [], index

    def line(label, size, color=_BLACK, link=None):
        nonlocal position
        end = position + _units(label)
        text.append(label + '\n')
        if label:
            style = {
                'weightedFontFamily': {'fontFamily': 'Arial', 'weight': 400},
                'fontSize': {'magnitude': size, 'unit': 'PT'},
                'foregroundColor': {'color': {'rgbColor': dict(zip(('red', 'green', 'blue'), color))}},
                'bold': False, 'italic': False, 'underline': bool(link),
                'strikethrough': False, 'baselineOffset': 'NONE',
            }
            if link:
                style['link'] = {'url': link}
            styles.append({'updateTextStyle': {
                'range': {'startIndex': position, 'endIndex': end},
                'textStyle': style,
                'fields': ','.join(style) + ('' if link else ',link'),
            }})
        position = end + 1

    def heading(value, size, color=_BLACK, link=None):
        line(_lines(value, single=True)[0], size, color, link)

    def explanation(value):
        for paragraph in _lines(value):
            line(paragraph, 10)

    line(_DIVIDER, 10)
    heading(artifact['title'], 20)
    line('Archivos analizados', 15)
    for source in artifact['files']:
        heading(source['name'], 12, link=_source_url(source['url']))
    line(_DIVIDER, 10)
    for topic in artifact['topics']:
        heading(topic['title'], 15, _RED)
        explanation(topic['explanation'])
        for subtopic in topic['subtopics']:
            heading(subtopic['title'], 12, _BLUE)
            explanation(subtopic['explanation'])
    return [{'insertText': {'location': {'index': index}, 'text': ''.join(text)}}, *styles]


def _request(session, method, url, **kwargs):
    try:
        with closing(session.request(method, url, timeout=(10, 60), allow_redirects=False, **kwargs)) as response:
            if not 200 <= response.status_code < 300:
                raise PublishError(f'Google respondió con HTTP {response.status_code} ({method}).')
            result = response.json()
    except (OSError, ValueError):
        raise PublishError(f'No se pudo leer la respuesta de Google ({method}).') from None
    if not isinstance(result, dict):
        raise PublishError('Respuesta de Google no válida.')
    return result


def _file_id(value):
    if not isinstance(value, str) or not re.fullmatch(_ID, value):
        raise PublishError('Identificador de Google Drive no válido.')
    return value


def _check_destination(info, folder_id):
    if (not isinstance(info, dict) or info.get('name') != TITLE or info.get('mimeType') != _DOC_MIME
            or info.get('parents') != [folder_id] or info.get('trashed') is not False):
        raise PublishError('El documento no pertenece a la carpeta designada o no coincide con el título.')
    return _file_id(info.get('id'))


def _destination(session, folder_id):
    shared = {'supportsAllDrives': 'true'}
    folder = _request(session, 'GET', f'{_DRIVE}/{folder_id}',
                      params={**shared, 'fields': 'id,mimeType,trashed,driveId'})
    if (folder.get('id') != folder_id or folder.get('mimeType') != _FOLDER_MIME
            or folder.get('trashed') is not False):
        raise PublishError('El enlace no apunta a una carpeta activa de Google Drive.')
    params = {
        **shared, 'fields': f'nextPageToken,incompleteSearch,files({_FILE_FIELDS})',
        'q': f"'{folder_id}' in parents and trashed = false and mimeType = '{_DOC_MIME}' and name = '{TITLE}'",
        'pageSize': 100,
    }
    if folder.get('driveId') is not None:
        params.update(corpora='drive', driveId=_file_id(folder['driveId']), includeItemsFromAllDrives='true')
    found, seen = None, set()
    while True:
        page = _request(session, 'GET', _DRIVE, params=params)
        files = page.get('files', [])
        if page.get('incompleteSearch') or not isinstance(files, list):
            raise PublishError('No se pudo comprobar una búsqueda completa en la carpeta.')
        for info in files:
            doc_id = _check_destination(info, folder_id)
            if found is not None and found != doc_id:
                raise PublishError('Hay más de un documento con el título del piloto en la carpeta.')
            found = doc_id
        token = page.get('nextPageToken')
        if not token:
            break
        if not isinstance(token, str) or token in seen:
            raise PublishError('Paginación de Google Drive no válida.')
        seen.add(token)
        params = {**params, 'pageToken': token}
    if found is not None:
        return found
    created = _request(session, 'POST', _DRIVE, params={**shared, 'fields': 'id'},
                       json={'name': TITLE, 'mimeType': _DOC_MIME, 'parents': [folder_id]})
    doc_id = _file_id(created.get('id'))
    actual = _request(session, 'GET', f'{_DRIVE}/{doc_id}', params={**shared, 'fields': _FILE_FIELDS})
    if _check_destination(actual, folder_id) != doc_id:
        raise PublishError('No se pudo verificar el documento creado en la carpeta designada.')
    return doc_id


def _read_doc(session, doc_id):
    doc = _request(session, 'GET', f'{_DOCS}/{doc_id}')
    if doc.get('documentId') != doc_id or doc.get('title') != TITLE:
        raise PublishError('Google Docs devolvió un documento distinto al esperado.')
    body = doc.get('body')
    content = body.get('content') if isinstance(body, dict) else None
    if not isinstance(content, list) or not content or not all(isinstance(item, dict) for item in content):
        raise PublishError('El documento no tiene un cuerpo utilizable.')
    return doc, content


def _text_at(content, start, end):
    """Read an exact UTF-16 span of top-level text runs; no gaps or inline items."""
    parts = []
    for item in content:
        for element in item.get('paragraph', {}).get('elements', []):
            lo, hi = element.get('startIndex', 0), element.get('endIndex', 0)
            if hi <= start or lo >= end:
                continue
            value = element.get('textRun', {}).get('content')
            if lo > start or not isinstance(value, str) or _units(value) != hi - lo:
                return None
            stop = min(hi, end)
            parts.append(value.encode('utf-16-le')[2 * (start - lo):2 * (stop - lo)])
            start = stop
            if start == end:
                try:
                    return b''.join(parts).decode('utf-16-le')
                except UnicodeError:
                    return None
    return None


def _has_verified_section(doc, content, marker, expected):
    groups = doc.get('namedRanges', {})
    if marker not in groups:
        return False
    matches = groups[marker].get('namedRanges', [])
    ranges = matches[0].get('ranges', []) if len(matches) == 1 else []
    if len(ranges) == 1:
        bounds = ranges[0]
        start, end = bounds.get('startIndex'), bounds.get('endIndex')
        if (not bounds.get('segmentId') and type(start) is int and type(end) is int and start >= 1
                and end - start == _units(expected) - 1 and _text_at(content, start, end + 1) == expected):
            return True
    raise PublishError('La marca del piloto existe, pero no identifica exactamente la sección esperada.')


def publish(session, folder_url, artifact):
    """Publish once per artifact key with a caller-supplied requests-style session.

    The caller must authorize the operation and serialize initial creation for a
    folder. This function never acquires credentials or automatically retries.
    """
    match = _FOLDER_URL.fullmatch(folder_url) if isinstance(folder_url, str) else None
    if not match:
        raise ValueError('Se requiere una URL HTTPS de carpeta de Google Drive.')
    key = artifact.get('key')
    if not isinstance(key, str) or not re.fullmatch(r'[a-f0-9]{64}', key):
        raise ValueError('La clave del piloto debe ser un SHA-256 hexadecimal en minúsculas.')
    expected = render(artifact)[0]['insertText']['text']  # preflight before any request
    marker = 'study_pilot_' + key
    doc_id = _destination(session, match[1])
    doc, content = _read_doc(session, doc_id)
    result = {'document_id': doc_id, 'url': f'https://docs.google.com/document/d/{doc_id}/edit'}
    if _has_verified_section(doc, content, marker, expected):
        return {**result, 'status': 'already_published'}

    revision = doc.get('revisionId')
    if not isinstance(revision, str) or not revision:
        raise PublishError('No se puede proteger la escritura sin una revisión de Google Docs.')
    last = content[-1]
    end = last.get('endIndex')
    if (not isinstance(last.get('paragraph'), dict) or type(end) is not int or end < 2
            or _text_at([last], end - 1, end) != '\n'):
        raise PublishError('No se pudo identificar el final del cuerpo de Google Docs.')
    insert_at = end - 1
    # Prefix a newline if appending inside an existing non-empty paragraph.
    separate = last.get('startIndex', 1) != insert_at
    start = insert_at + int(separate)
    requests = render(artifact, index=start)
    if separate:
        requests[0]['insertText'] = {'location': {'index': insert_at}, 'text': '\n' + expected}
    # Keep the final newline outside the marker and away from subsequent inserts.
    bounds = {'startIndex': start, 'endIndex': start + _units(expected) - 1}
    requests.append({'createNamedRange': {'name': marker, 'range': bounds}})
    _request(session, 'POST', f'{_DOCS}/{doc_id}:batchUpdate',
             json={'requests': requests, 'writeControl': {'requiredRevisionId': revision}})
    doc, content = _read_doc(session, doc_id)
    if not _has_verified_section(doc, content, marker, expected):
        raise PublishError('No se encontró la sección del piloto después de escribir.')
    return {**result, 'status': 'published'}
