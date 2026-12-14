"""Empaqueta exclusivamente entradas revisadas seleccionadas. No usa la red."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
from urllib.parse import quote, unquote

COURSE = '26-II ESIS SISTEMAS OPERATIVOS-B F2'
COURSE_ID = 25471
DOC_ID = '19nyefWckICRN9q6nK-HB-5bvlZ4NBG5rL_2lBfqHHck'
TAB_ID = 't.0'
MOODLE = 'https://aula.unjbg.edu.pe'
FORMAT = Path(__file__).resolve().parents[1] / 'config' / 'docs-formato.json'
MAX_PACKAGE = 16 * 1024**2
MAX_ORIGINAL = 128 * 1024**2
MAX_IMAGE = 4 * 1024**2
PNG = b'\x89PNG\r\n\x1a\n'
FIGURE = re.compile(r'\[Figura del original: ([^,\]]+), ([^\]]+)\] (Qué mirar: .+)')
LIST = re.compile(r'([-*]|[0-9]+[.)]) (.+)')


def load(path):
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError('Clave JSON duplicada.')
        return result

    with path.open('rb') as stream:
        data = stream.read(2 * 1024**2 + 1)
    if len(data) > 2 * 1024**2:
        raise ValueError('Manifiesto, revisión o formato supera el límite.')
    return json.loads(data.decode('utf-8-sig'), object_pairs_hook=pairs)


def child(root, name):
    if (not isinstance(name, str) or not name or any(c in name for c in '\\:<>"|?*')
            or any(not p or p in ('.', '..') or p.endswith((' ', '.'))
                   or re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?', p, re.I)
                   for p in name.split('/'))):
        raise ValueError('ruta relativa no admitida.')
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('ruta local ausente o fuera de la entrada.')
    return path


def checked_original(path, record, keep=False):
    limit = MAX_IMAGE if keep else MAX_ORIGINAL
    size = record['bytes']
    if type(size) is not int or not 0 < size <= limit or path.stat().st_size != size:
        raise ValueError('Falló la integridad (tamaño) del original.')
    with path.open('rb') as stream:
        if keep:
            data = stream.read(size + 1)
            digest = sha256(data).hexdigest()
            if len(data) != size:
                raise ValueError('Falló la integridad (tamaño) de la imagen.')
        else:
            digest = sha256()
            pending = size
            while pending:
                block = stream.read(min(1024**2, pending))
                if not block:
                    raise ValueError('Falló la integridad (tamaño) del original.')
                digest.update(block)
                pending -= len(block)
            if stream.read(1):
                raise ValueError('Falló la integridad (tamaño) del original.')
            digest = digest.hexdigest()
            data = None
    if digest != record['sha256']:
        raise ValueError('Falló la integridad (SHA-256) del original.')
    return data


def text(value, multiline=False):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Se requiere texto revisado no vacío.')
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff\ue000-\uf8ff]', value):
        raise ValueError('Texto incompatible con Google Docs.')
    if not multiline and ('\n' in value or '\r' in value):
        raise ValueError('Se requiere una sola línea.')
    return value.strip()


def inline(value):
    # Subconjunto explícito: código en línea, énfasis fuerte y cursiva.
    return re.sub(r'`([^`]+)`|\*\*([^*]+)\*\*|(?<!\w)\*([^*]+)\*(?!\w)',
                  lambda m: next(x for x in m.groups() if x is not None), value)


def parse_blocks(explanation, figure):
    lines = text(explanation, multiline=True).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line:
            continue
        if line.startswith('[Figura'):
            match = FIGURE.fullmatch(line)
            if not match:
                raise ValueError('Referencia de figura no reconocida.')
            yield figure(*match.groups())
        elif line.startswith('|'):
            def cells(value):
                if not value.endswith('|'):
                    raise ValueError('Tabla revisada incompleta.')
                return [inline(c.strip()).replace('\\|', '|') for c in re.split(r'(?<!\\)\|', value[1:-1])]
            header = cells(line)
            if i >= len(lines) or not lines[i].strip().startswith('|'):
                raise ValueError('Falta separador de tabla.')
            divider = cells(lines[i].strip())
            i += 1
            if len(divider) != len(header) or not all(re.fullmatch(r':?-{3,}:?', c) for c in divider):
                raise ValueError('Separador de tabla no válido.')
            rows = [header]
            while i < len(lines) and lines[i].strip().startswith('|'):
                row = cells(lines[i].strip())
                if len(row) != len(header):
                    raise ValueError('Tabla revisada irregular.')
                rows.append(row)
                i += 1
            yield {'kind': 'table', 'rows': rows}
        elif match := LIST.fullmatch(line):
            ordered = match[1][0].isdigit()
            items = [inline(match[2])]
            while i < len(lines) and (match := LIST.fullmatch(lines[i].strip())) and match[1][0].isdigit() == ordered:
                items.append(inline(match[2]))
                i += 1
            yield {'kind': 'list', 'ordered': ordered, 'items': items}
        elif line.startswith(('```', '~~~', '![', '# ', '> ')):
            raise ValueError('Bloque revisado no admitido por este empaquetador.')
        else:
            yield {'kind': 'explicacion', 'text': inline(line)}


def _folder_inventory(root, manifest):
    attachments = manifest['attachments']
    if (not isinstance(attachments, list) or len(attachments) < 2
            or 'attachment' in manifest or 'members' in manifest):
        raise ValueError('Se requieren al menos dos adjuntos de la carpeta, sin inventario legado.')
    pattern = re.escape(MOODLE) + r'/pluginfile\.php/([1-9][0-9]*)/mod_folder/content/(0|[1-9][0-9]*)/([A-Za-z0-9_.~%-]+)'
    sources, units, figures = [], set(), {}
    names, figure_names = set(), set()
    folder = None
    for attachment in attachments:
        name = attachment['name']
        url = attachment['url']
        match = re.fullmatch(pattern, url)
        if (text(name) != name or re.search(r'[\x00-\x1f/]', name)
                or not match or quote(name, safe='') != match[3]
                or (folder is not None and match.groups()[:2] != folder)):
            raise ValueError('El enlace del adjunto no es canónico o no pertenece a la misma carpeta.')
        folder = match.groups()[:2]
        normalized = name.lower()
        if normalized in names:
            raise ValueError('El inventario tiene adjuntos duplicados.')
        names.add(normalized)
        checked_original(child(root, f'original/{name}'), attachment)
        sources.append({'name': name, 'url': url})
        locations = attachment['units']
        if (not isinstance(locations, list) or not locations
                or any(text(loc) != loc for loc in locations) or len(set(locations)) != len(locations)):
            raise ValueError('Inventario de cobertura del adjunto inválido o duplicado.')
        units.update((name, loc) for loc in locations)
        for record in attachment.get('figures', []):
            figure = record['name']
            if figure.casefold() in figure_names or record['location'] not in locations:
                raise ValueError('Figura duplicada o sin unidad en su adjunto.')
            path = child(root, f'original/miembros/{figure}')
            checked_original(path, record)
            figure_names.add(figure.casefold())
            figures[figure] = (path, record)
    return sources, units, figures


def _resource_inventory(root, manifest):
    if 'attachments' in manifest:
        raise ValueError('Un recurso admite un solo adjunto, no un inventario de carpeta.')
    attachment = manifest['attachment']
    name = text(attachment['name'])
    url = attachment['url']
    pattern = re.escape(MOODLE) + r'/pluginfile\.php/[0-9]+/mod_resource/content/[0-9]+/([A-Za-z0-9_.~%-]+)'
    match = re.fullmatch(pattern, url)
    if not match or unquote(match[1], errors='strict') != name:
        raise ValueError('El enlace de origen no es canónico o lleva credenciales.')
    if '/' in name:
        raise ValueError('ruta del adjunto inválida.')
    checked_original(child(root, f'original/{name}'), attachment)
    inventory = {}
    for record in manifest['members']:
        member = record['name']
        path = child(root, f'original/miembros/{member}')
        if member.casefold() in {m.casefold() for m in inventory}:
            raise ValueError('El inventario tiene miembros duplicados.')
        checked_original(path, record)
        inventory[member] = (path, record)
    return [{'name': name, 'url': url}], inventory


def _pack_entry(root, expected, accept_limits, images):
    manifest = load(child(root, 'manifiesto.json'))
    review = load(child(root, 'revisado.json'))
    if (manifest['course'] != COURSE or manifest['course_id'] != COURSE_ID
            or type(manifest['entry_id']) is not int or manifest['entry_id'] != expected
            or type(review['entry_id']) is not int or review['entry_id'] != expected
            or manifest['entry_title'] != review['title']):
        raise ValueError('La revisión o el manifiesto no coincide con la selección del curso.')
    if review.get('stage') != 'B':
        raise ValueError('Se requiere el artefacto revisado de etapa B.')
    unresolved = review['unresolved']
    if not isinstance(unresolved, list) or bool(unresolved) != accept_limits:
        raise ValueError('Los límites pendientes requieren aceptación explícita por entrada; no acepte límites inexistentes.')
    title = text(review['title'])
    entry_url = manifest['entry_url']
    folder = entry_url == f'{MOODLE}/mod/folder/view.php?id={expected}'
    if folder:
        sources, expected_units, inventory = _folder_inventory(root, manifest)
    elif entry_url == f'{MOODLE}/mod/resource/view.php?id={expected}':
        sources, inventory = _resource_inventory(root, manifest)
    else:
        raise ValueError('El enlace del módulo no coincide con la selección.')

    topics = review['topics']
    if not isinstance(topics, list) or not topics:
        raise ValueError('La revisión no contiene temas.')
    known_topics = set()
    blocks = []

    def add_figure(member, label, cue):
        if member not in inventory:
            raise ValueError('Figura ausente del inventario de originales.')
        path, record = inventory[member]
        image_id = record['sha256']
        if image_id not in images:
            if sum(len(x['data']) for x in images.values()) + (record['bytes'] + 2) // 3 * 4 > MAX_PACKAGE:
                raise ValueError('Las imágenes exceden el presupuesto del paquete.')
            data = checked_original(path, record, keep=True)
            if (path.suffix.lower() != '.png' or len(data) < 45 or data[:16] != PNG+b'\x00\x00\x00\x0dIHDR'
                    or data[-12:] != b'\x00\x00\x00\x00IEND\xaeB`\x82'):
                raise ValueError('La figura debe ser un PNG original válido.')
            width, height = struct.unpack_from('>II', data, 16)
            if not 0 < width * height <= 16_000_000:
                raise ValueError('Dimensiones de figura no admitidas.')
            images[image_id] = {'mimeType': 'image/png', 'data': base64.b64encode(data).decode('ascii')}
        return {'kind': 'figure', 'image': image_id, 'caption': inline(f'Figura del original: {member}, {label}. {cue}')}

    def add_node(kind, node):
        heading = text(node['title'])
        known_topics.add(heading)
        blocks.append({'kind': kind, 'text': inline(heading)})
        blocks.extend(parse_blocks(node['explanation'], add_figure))

    for topic in topics:
        add_node('tema', topic)
        for subtopic in topic['subtopics']:
            add_node('subtema', subtopic)
    coverage = review['coverage']
    seen = set()
    for item in coverage:
        file = item['file']
        if folder:
            unit = (file, item.get('location'))
        else:
            unit = (file, '' if inventory else text(item.get('location', file)))
        refs = item['topics']
        if unit in seen or not isinstance(refs, list) or not refs or not set(refs) <= known_topics:
            raise ValueError('La cobertura contiene unidades duplicadas o referencias desconocidas.')
        seen.add(unit)
    complete = (seen == expected_units if folder else
                {file for file, _ in seen} == (set(inventory) or {sources[0]['name']}))
    if not complete:
        raise ValueError('La cobertura no coincide con el inventario.')
    for issue in unresolved:
        blocks.append({'kind': 'explicacion', 'text': 'Límite de la fuente: ' + inline(text(issue))})
    return {'key': f'moodle_{COURSE_ID}_{expected}', 'entryId': expected, 'title': title,
            'entryUrl': entry_url, 'sources': sources, 'blocks': blocks}


def private_path(path):
    path = Path(path).resolve()
    synced = [os.getenv(k) for k in ('OneDrive', 'OneDriveCommercial', 'OneDriveConsumer')]
    if (path.drive.startswith('\\\\') or any(part.lower().startswith('onedrive') for part in path.parts)
            or any(value and path.is_relative_to(Path(value).resolve()) for value in synced)):
        raise ValueError('Use rutas locales privadas, fuera de OneDrive y de unidades de red.')
    return path


def build(selection, *, accept_limits=frozenset()):
    selection = list(selection)
    ids = [entry_id for entry_id, _ in selection]
    if (not ids or len(ids) > 20 or any(type(i) is not int or not 0 < i < 2**53 for i in ids)
            or len(ids) != len(set(ids)) or not set(accept_limits) <= set(ids)):
        raise ValueError('Seleccione entradas distintas explícitamente (máximo 20).')
    images = {}
    try:
        entries = [_pack_entry(private_path(root), i, i in accept_limits, images) for i, root in selection]
    except (KeyError, TypeError, AttributeError, OSError) as exc:
        raise ValueError('Revisión, inventario u originales ausentes o inválidos.') from exc
    return {'version': 1, 'courseId': COURSE_ID, 'destination': {'documentId': DOC_ID, 'tabId': TAB_ID},
            'format': load(FORMAT), 'entries': entries, 'images': images}


def encode(payload):
    data = (json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n').encode('utf-8')
    if len(data) > MAX_PACKAGE:
        raise ValueError('El paquete supera el límite local de 16 MiB.')
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entrada', action='append', required=True, metavar='ID=DIRECTORIO')
    parser.add_argument('--aceptar-limites', type=int, action='append', default=[], metavar='ID')
    parser.add_argument('--salida', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        selection = [(int(item.split('=', 1)[0]), item.split('=', 1)[1]) for item in args.entrada]
        data = encode(build(selection, accept_limits=set(args.aceptar_limites)))
        output = private_path(args.salida)
        # Exclusive creation; remove incomplete output on a write error.
        stream = output.open('xb')
        try:
            with stream:
                stream.write(data)
        except OSError:
            output.unlink(missing_ok=True)
            raise
    except (ValueError, IndexError, OSError) as exc:
        parser.exit(2, f'No se creó el paquete: {exc}\n')
    print(f'{len(data)} bytes; SHA-256 {sha256(data).hexdigest()}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
