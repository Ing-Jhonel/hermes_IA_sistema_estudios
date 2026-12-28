"""Cliente de solo lectura de Google Classroom y Drive para el flujo de estudios."""
from contextlib import closing
import os
from pathlib import Path
import re

import requests

CLASSROOM = 'https://classroom.googleapis.com/v1'
DRIVE = 'https://www.googleapis.com/drive/v3'
TIMEOUT = (10, 120)
MAX_BYTES = 200 * 1024**2
# Semana explícita: S mayúscula + dos dígitos, sin letras ni dígitos pegados.
# Así «Práctica IS1-s26 S10» solo reconoce S10 y «Práctica S14-16» reconoce S14.
SEMANA = re.compile(r'(?<![A-Za-z0-9])S(\d{2})(?!\d)')
PUBLICACIONES = (('courseWork', 'courseWork'), ('courseWorkMaterials', 'courseWorkMaterial'))
EXPORTAR = {
    'application/vnd.google-apps.document': (
        '.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
    'application/vnd.google-apps.spreadsheet': (
        '.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
    'application/vnd.google-apps.presentation': (
        '.pptx', 'application/vnd.openxmlformats-officedocument.presentationml.presentation'),
    'application/vnd.google-apps.drawing': ('.pdf', 'application/pdf'),
}
SIN_DESCARGA = {
    'application/vnd.google-apps.folder': 'carpeta',
    'application/vnd.google-apps.form': 'formulario',
    'application/vnd.google-apps.site': 'sitio',
    'application/vnd.google-apps.jam': 'pizarra',
    'application/vnd.google-apps.map': 'mapa',
}


class ClassroomError(RuntimeError):
    """Fallo de lectura de Classroom o Drive apto para el recibo local."""


def abrir_sesion():
    """Abre una sesión con la autorización local de Classroom, sin flujo interactivo."""
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials

    from . import local_state
    override = os.environ.get('STUDIES_CLASSROOM_OAUTH')
    path = Path(override).expanduser() if override else local_state.estado_dir() / 'auth' / 'classroom-jgapazap.json'
    if not path.is_file():
        raise ClassroomError('Falta la autorización de Classroom (STUDIES_CLASSROOM_OAUTH).')
    try:
        credenciales = Credentials.from_authorized_user_file(str(path))
    except (OSError, ValueError, TypeError):
        raise ClassroomError('No se pudieron cargar las credenciales de Classroom.') from None
    return AuthorizedSession(credenciales)


def _json(sesion, url, **params):
    try:
        respuesta = sesion.get(url, params=params or None, timeout=TIMEOUT)
    except requests.RequestException:
        raise ClassroomError('No se pudo conectar con Google.') from None
    with closing(respuesta):
        if respuesta.status_code != 200:
            raise ClassroomError(f'Google respondió con HTTP {respuesta.status_code}.')
        try:
            datos = respuesta.json()
        except ValueError:
            raise ClassroomError('Google no devolvió JSON válido.') from None
    if not isinstance(datos, dict):
        raise ClassroomError('Google no devolvió un objeto JSON.')
    return datos


def _paginar(sesion, url, clave, params):
    salida, vistos = [], set()
    while True:
        pagina = _json(sesion, url, **params)
        fila = pagina.get(clave) or []
        if not isinstance(fila, list):
            raise ClassroomError('Lista de Classroom no válida.')
        salida.extend(fila)
        cursor = pagina.get('nextPageToken')
        if not cursor:
            return salida
        if cursor in vistos:
            raise ClassroomError('Classroom repitió una página.')
        vistos.add(cursor)
        params = params | {'pageToken': cursor}


def listar_cursos(sesion):
    """Cursos activos del estudiante, ordenados por nombre."""
    cursos = _paginar(sesion, f'{CLASSROOM}/courses', 'courses',
                      {'courseStates': 'ACTIVE', 'pageSize': 100})
    return sorted((c for c in cursos if c.get('id') and c.get('name')),
                  key=lambda c: str(c['name']).casefold())


def elegir_cursos(cursos, texto=''):
    """Devuelve los cursos que coinciden con el texto, con error si hay ambigüedad."""
    texto = (texto or '').strip().casefold()
    if not texto:
        return list(cursos)
    exactos = [c for c in cursos if str(c['name']).strip().casefold() == texto]
    if len(exactos) == 1:
        return exactos
    coincidencias = [c for c in cursos if texto in str(c['name']).casefold()]
    if not coincidencias:
        raise ClassroomError('Ningún curso de Classroom coincide con el texto.')
    if len(coincidencias) > 1:
        raise ClassroomError('Más de un curso coincide; escribe el nombre completo.')
    return coincidencias


def _normalizar(tipo, item):
    return {
        'tipo': tipo,
        'id': str(item.get('id') or ''),
        'titulo': str(item.get('title') or '').strip(),
        'estado': str(item.get('state') or ''),
        'url': str(item.get('alternateLink') or ''),
        'materials': item.get('materials') or [],
    }


def listar_publicaciones(sesion, course_id):
    """Publicaciones visibles de «Trabajo en clase»: tareas y materiales."""
    salida = []
    for ruta, clave in PUBLICACIONES:
        fila = _paginar(sesion, f'{CLASSROOM}/courses/{course_id}/{ruta}', clave,
                        {'pageSize': 100})
        for item in fila:
            pub = _normalizar('courseWork' if ruta == 'courseWork' else 'courseWorkMaterials', item)
            if pub['estado'] in ('', 'PUBLISHED') and pub['titulo']:
                salida.append(pub)
    return salida


def semana(titulo):
    """Semana SXX del título de una publicación, o None si no la declara."""
    match = SEMANA.search(str(titulo or ''))
    return f'S{match[1]}' if match else None


def adjuntos(publicacion):
    """Adjuntos de Drive de una publicación, en el orden en que aparecen."""
    for material in publicacion.get('materials') or []:
        if not isinstance(material, dict):
            continue
        drive = material.get('driveFile')
        if not isinstance(drive, dict):
            continue
        info = drive.get('driveFile') or {}
        if isinstance(info, dict) and info.get('id'):
            yield {
                'id': str(info['id']),
                'titulo': str(info.get('title') or '').strip(),
                'url': str(info.get('alternateLink') or ''),
            }


def agrupar(publicaciones):
    """Agrupa publicaciones de courseWork y courseWorkMaterials por semana SXX.

    Los archivos se reúnen por semana y se deduplican por ID de Drive. Las
    publicaciones que no declaran SXX se devuelven aparte para informarlas.
    """
    semanas, omitidas = {}, []
    for pub in publicaciones:
        clave = semana(pub['titulo'])
        resumen = {'tipo': pub['tipo'], 'id': pub['id'], 'titulo': pub['titulo'], 'url': pub['url']}
        if not clave:
            omitidas.append(resumen)
            continue
        grupo = semanas.setdefault(clave, {
            'semana': clave, 'publicaciones': [], 'archivos': [], '_ids': [], 'duplicados': []})
        grupo['publicaciones'].append(resumen)
        for archivo in adjuntos(pub):
            if archivo['id'] in grupo['_ids']:
                grupo['duplicados'].append({'id': archivo['id'], 'titulo': archivo['titulo'],
                                            'publicacion': pub['id']})
                continue
            grupo['_ids'].append(archivo['id'])
            grupo['archivos'].append(archivo)
    return dict(sorted(semanas.items())), omitidas


def metadatos(sesion, file_id):
    """Nombre y MIME reales de un archivo de Drive adjunto a Classroom."""
    return _json(sesion, f'{DRIVE}/files/{file_id}',
                 fields='id,name,mimeType,size', supportsAllDrives='true')


def motivo_omision(mime):
    """Motivo por el que un adjunto no se descarga, o None si se puede traer."""
    if mime in SIN_DESCARGA:
        return SIN_DESCARGA[mime]
    if mime.startswith('application/vnd.google-apps.') and mime not in EXPORTAR:
        return 'formato de Google no exportable'
    return None


def nombre_archivo(titulo, mime):
    """Nombre local seguro y con extensión para un adjunto de Classroom."""
    base = str(titulo or 'archivo')
    export = EXPORTAR.get(mime)
    if export and not base.lower().endswith(export[0]):
        base += export[0]
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', base).strip(' .') or 'archivo'
    raiz, ext = os.path.splitext(base)
    if len(raiz) > 140:
        raiz = raiz[:140].rstrip(' .')
    if re.fullmatch(r'(?i)con|prn|aux|nul|com[1-9]|lpt[1-9]', raiz):
        raiz = '_' + raiz
    return raiz + ext


def nombre_unico(nombre, usados):
    """Evita dos adjuntos con el mismo nombre dentro de la misma semana."""
    raiz, ext = os.path.splitext(nombre)
    candidato, n = nombre, 2
    while candidato.casefold() in usados:
        candidato = f'{raiz} ({n}){ext}'
        n += 1
    usados.add(candidato.casefold())
    return candidato


def descargar(sesion, archivo, destino):
    """Descarga o exporta un adjunto a `destino` sin superar 200 MiB."""
    mime = archivo['mimeType']
    if mime in EXPORTAR:
        url, params = f'{DRIVE}/files/{archivo["id"]}/export', {'mimeType': EXPORTAR[mime][1]}
    else:
        url, params = f'{DRIVE}/files/{archivo["id"]}', {'alt': 'media', 'supportsAllDrives': 'true'}
    try:
        respuesta = sesion.get(url, params=params, stream=True, timeout=TIMEOUT)
    except requests.RequestException:
        raise ClassroomError('No se pudo conectar con Google.') from None
    with closing(respuesta):
        if respuesta.status_code != 200:
            raise ClassroomError(f'Google respondió con HTTP {respuesta.status_code} al descargar.')
        total = 0
        try:
            with open(destino, 'xb') as salida:
                for trozo in respuesta.iter_content(65536):
                    total += len(trozo)
                    if total > MAX_BYTES:
                        raise ClassroomError('El archivo supera 200 MiB.')
                    salida.write(trozo)
        except ClassroomError:
            Path(destino).unlink(missing_ok=True)
            raise
        except OSError:
            Path(destino).unlink(missing_ok=True)
            raise ClassroomError('No se pudo guardar el archivo local.') from None
    if total == 0:
        Path(destino).unlink(missing_ok=True)
        raise ClassroomError('Google devolvió un archivo vacío.')
