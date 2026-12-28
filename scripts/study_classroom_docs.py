"""Append a reviewed Classroom guide with native tables to its existing course Doc."""
import argparse
from contextlib import closing
import json
import re
from pathlib import Path

from . import local_state, publicador_unico as p, study_docs


def parse(entry):
    """Use the shared renderer for prose and keep independently parsed native tables."""
    raw = entry['markdown'].splitlines()
    skeleton, tables = [], {}
    i = 0
    while i < len(raw):
        if not raw[i].startswith('|'):
            skeleton.append(raw[i])
            i += 1
            continue
        rows = []
        while i < len(raw) and raw[i].startswith('|'):
            if not raw[i].endswith('|'):
                raise p.PublicacionError('Fila sin barra final.')
            rows.append([s.strip() for s in raw[i][1:-1].split('|')])
            i += 1
        n = len(rows[0])
        if n < 2 or len(rows) < 3 or any(len(r) != n or not all(r) for r in rows) or not all(re.fullmatch(r':?-{3,}:?', s) for s in rows[1]):
            raise p.PublicacionError('Tabla irregular o sin cabecera.')
        if any(re.search(r'\*\*|`', v) for row in rows for v in row):
            raise p.PublicacionError('La tabla requiere texto limpio.')
        marker = f'@@STUDY_TABLE_{len(tables)}@@'
        skeleton.append(marker)
        tables[marker] = rows[:1] + rows[2:]
    if any(entry['markdown'].count(m) for m in tables):
        raise p.PublicacionError('Marcador reservado en el texto.')
    rows, blocks = p.construir_filas('\n'.join(skeleton), entry['title'], [f['name'] for f in entry['files']])
    content = [r for r in rows if r[1] not in tables]
    return rows, content, tables, blocks


def _batch(session, url, doc, requests):
    if not doc.get('revisionId'):
        raise p.PublicacionError('Falta la revisión del documento.')
    r = session.post(url + ':batchUpdate', json={'writeControl': {'requiredRevisionId': doc['revisionId']}, 'requests': requests}, timeout=60)
    if not r.ok:
        raise p.PublicacionError(f'Batch HTTP {r.status_code}: {r.json().get("error", {}).get("message", "")[:420]}')


def _read(session, url, docid, expected_title=None, expected_tab_id=None):
    doc = p._get(session, url, includeTabsContent='true')
    tabs = doc.get('tabs', [])
    if doc.get('documentId') != docid or not tabs:
        raise p.PublicacionError('Destino o pestaña no coinciden.')
    if expected_title is not None and doc.get('title') != expected_title:
        raise p.PublicacionError('El título del documento no coincide con el esperado.')
    if expected_tab_id is not None:
        tab_entry = next((t for t in tabs if t.get('tabProperties', {}).get('tabId') == expected_tab_id), None)
        if tab_entry is None:
            raise p.PublicacionError('La pestaña esperada no existe en el documento.')
    elif len(tabs) != 1:
        raise p.PublicacionError('El documento tiene varias pestañas; indica --tab-id.')
    else:
        tab_entry = tabs[0]
    tab = tab_entry['documentTab']
    return doc, tab, tab['body']['content']


def _acl(session, docid):
    doc = p._get(session, p.DRIVE + docid + '/permissions', fields='nextPageToken,permissions(id,type,role)')
    permissions = doc.get('permissions', [])
    if not permissions or doc.get('nextPageToken') or any(x.get('type') != 'user' for x in permissions):
        raise p.PublicacionError('ACL no privada o no verificable.')
    return sorted(permissions, key=lambda x: x['id'])


def _layout(tab, cfg):
    wanted = cfg['pagina']
    s = tab['documentStyle']
    page = s['pageSize']
    section = tab['body']['content'][0]['sectionBreak']['sectionStyle']
    widths = section.get('columnProperties', [])
    if (page['width']['magnitude'] <= page['height']['magnitude'] or len(widths) != wanted['columnas']
            or widths[0]['paddingEnd']['magnitude'] != wanted['separacion_columnas_pt']
            or section.get('columnSeparatorStyle') != 'BETWEEN_EACH_COLUMN'
            or any(section.get('margin' + k, s.get('margin' + k, {})).get('magnitude') != wanted['margen_pt']
                   for k in ('Top', 'Bottom', 'Right', 'Left'))):
        raise p.PublicacionError('La página no coincide con el formato configurado.')
    return min(c['width']['magnitude'] for c in widths)


def _table_cells(item):
    return [r['tableCells'] for r in item['table']['tableRows']]


def _table_text(item):
    return [[''.join(p._txt(x) for x in c['content']).rstrip('\n') for c in row] for row in _table_cells(item)]


def _edits(tables, expected, cfg, width):
    tc = cfg['tablas']
    requests = []
    for item, matrix in reversed(list(zip(tables, expected))):
        pos = p._loc(item['startIndex'])
        cells = _table_cells(item)
        if _table_text(item) != [[''] * len(r) for r in matrix]:
            raise p.PublicacionError('Estructura de tabla inesperada o no vacía.')
        for j in range(len(matrix[0])):
            fractions = (0.22, 0.39, 0.39) if len(matrix[0]) == 3 else ((0.24, 0.76) if len(matrix[0]) == 2 else (1 / len(matrix[0]),) * len(matrix[0]))
            requests.append({'updateTableColumnProperties': {'tableStartLocation': pos, 'columnIndices': [j], 'tableColumnProperties': {'widthType': 'FIXED_WIDTH', 'width': p._pt(round((width - 4) * fractions[j], 2))}, 'fields': 'widthType,width'}})
        border = {'color': p._rgb('A6A6A6'), 'width': p._pt(.75), 'dashStyle': 'SOLID'}
        for i, row in enumerate(matrix):
            style = {'backgroundColor': p._rgb(tc['encabezado_color_fondo'] if i == 0 else tc['fila_alterna_color_fondo'] if i % 2 else 'FFFFFF')}
            for side in ('Top', 'Bottom', 'Left', 'Right'):
                style['padding' + side] = p._pt(tc['relleno_celda_pt'])
                style['border' + side] = border
            r = {'tableCellLocation': {'tableStartLocation': pos, 'rowIndex': i, 'columnIndex': 0}, 'rowSpan': 1, 'columnSpan': len(row)}
            requests.append({'updateTableCellStyle': {'tableRange': r, 'tableCellStyle': style, 'fields': ','.join(style)}})
        requests.append({'pinTableHeaderRows': {'tableStartLocation': pos, 'pinnedHeaderRowsCount': 1}})
        for i in reversed(range(len(matrix))):
            for j in reversed(range(len(matrix[i]))):
                value = matrix[i][j]
                a = cells[i][j]['content'][0]['startIndex']
                z = a + p._unit(value)
                requests.extend([{'insertText': {'location': p._loc(a), 'text': value}},
                                 p._fmt(a, z + 1, 'paragraphStyle', namedStyleType='NORMAL_TEXT', lineSpacing=tc['interlineado'] * 100, spaceBelow=p._pt(tc['espacio_despues_pt']), spaceAbove=p._pt(0), keepWithNext=False),
                                 p._fmt(a, z, 'textStyle', weightedFontFamily={'fontFamily': cfg['fuente'], 'weight': 400}, fontSize=p._pt(tc['tamano_pt']), foregroundColor=p._rgb('000000'), bold=(i == 0), italic=False)])
    return requests


def _compact(body):
    return [x for x in body if 'table' in x or p._txt(x).strip()]


def _verify(before, after, rows, tables, entry, cfg):
    old, new = before[2], after[2]
    size = len(old)
    if p._limpiar(new[:size]) != p._limpiar(old):
        raise p.PublicacionError('No coincide el prefijo previo al anexo.')
    if before[1]['documentStyle'] != after[1]['documentStyle']:
        raise p.PublicacionError('Cambió la configuración de página.')
    suffix = _compact(new[size:])
    if len(suffix) != len(rows) or sum(1 for x in new if p._txt(x).strip() == entry['title']) != 1:
        raise p.PublicacionError('Conteo del anexo incorrecto o duplicado.')
    for x, row in zip(suffix, rows):
        t, value, _ = row
        if value not in tables:
            if p._txt(x) != value + '\n' or bool(x['paragraph'].get('bullet')) != (t in ('UL', 'OL')):
                raise p.PublicacionError(f'Bloque inesperado: {value[:48]}')
            actual = x['paragraph']['paragraphStyle']
            if actual.get('namedStyleType') != p.NOMBRADOS.get(t, 'NORMAL_TEXT'):
                raise p.PublicacionError(f'Estilo de párrafo incorrecto: {value[:48]}')
            if t in ('UL', 'OL') and actual.get('spacingMode') != 'NEVER_COLLAPSE':
                raise p.PublicacionError('Lista sin el espaciado configurado.')
        else:
            if 'table' not in x or _table_text(x) != tables[value]:
                raise p.PublicacionError('Tabla no nativa o celdas diferentes de las aprobadas.')
            tc = cfg['tablas']
            for i, cells in enumerate(_table_cells(x)):
                for c in cells:
                    s = c['tableCellStyle']
                    # Docs may omit padding from GET; the export must be checked visually.
                    if any(s[k].get('magnitude') != tc['relleno_celda_pt'] for k in ('paddingTop', 'paddingBottom', 'paddingLeft', 'paddingRight') if k in s):
                        raise p.PublicacionError('Tabla con relleno incorrecto.')
                    runs = c['content'][0]['paragraph']['elements']
                    if not any(r['textRun'].get('textStyle', {}).get('bold') for r in runs if 'textRun' in r) and i == 0:
                        raise p.PublicacionError('Cabecera sin negrita.')
    if not suffix[0]['paragraph']['paragraphStyle'].get('borderTop') or not suffix[1]['paragraph']['paragraphStyle'].get('borderBottom'):
        raise p.PublicacionError('Faltan las divisorias de entrada.')
    links = [r['textRun']['textStyle']['link']['url'] for r in suffix[1]['paragraph']['elements'] if r.get('textRun', {}).get('textStyle', {}).get('link')]
    if links != [f['url'] for f in entry['files']]:
        raise p.PublicacionError('Enlaces de fuente diferentes de los originales.')
    return suffix[0]['paragraph']['paragraphStyle']['headingId']


def _check_destination(meta, folder_id, expected_title=None):
    if (not isinstance(meta, dict)
            or meta.get('mimeType') != study_docs._DOC_MIME
            or meta.get('parents') != [folder_id]
            or meta.get('trashed') is not False
            or (expected_title is not None and meta.get('name') != expected_title)):
        raise p.PublicacionError('El documento no pertenece a la carpeta designada o no coincide con el título.')
    return study_docs._file_id(meta.get('id'))


def run(session, entry, folder_id, docid, execute=False, expected_title=None, expected_tab_id=None):
    cfg = p.cargar_formato()
    rows, prose, tables, blocks = parse(entry)
    meta = p._get(session, p.DRIVE + docid, fields='id,name,mimeType,parents,trashed,capabilities(canEdit)')
    if _check_destination(meta, folder_id, expected_title=expected_title) != docid or not meta['capabilities']['canEdit']:
        raise p.PublicacionError('Destino sin capacidad de edición.')
    url = f'https://docs.googleapis.com/v1/documents/{docid}'
    acl = _acl(session, docid)
    live = _read(session, url, docid, expected_title=expected_title, expected_tab_id=expected_tab_id)
    width = _layout(live[1], cfg)
    live_has = any(p._txt(x).strip() == entry['title'] for x in live[2])
    path = entry['lote'] / 'respaldo-classroom-docs.json'
    result = {'doc_id': docid, 'titulo': entry['title'], 'tablas': len(tables), 'filas': len(rows), 'existe': live_has}
    if not execute:
        return result
    if path.exists():
        stored = json.loads(path.read_bytes())
        if stored['sha256'] != entry['sha256'] or stored['acl'] != acl or stored['doc']['documentId'] != docid:
            raise p.PublicacionError('Respaldo no corresponde al anexo actual.')
        before = stored['doc'], stored['doc']['tabs'][0]['documentTab'], stored['doc']['tabs'][0]['documentTab']['body']['content']
    else:
        if live_has:
            raise p.PublicacionError('El título ya existe: no se duplica.')
        before = live
        local_state.save_state(path, {'doc': live[0], 'acl': acl, 'sha256': entry['sha256']})
    if not live_has:
        if p._limpiar(before[2]) != p._limpiar(live[2]):
            raise p.PublicacionError('El contenido actual no coincide con el respaldo.')
        last = live[2][-1]
        at = last['endIndex'] - 1
        requests, _ = p._construir(entry, prose, cfg, at, bool(last['paragraph'].get('bullet')))
        at += 1
        table_requests = []
        for _, value, _ in rows:
            if value in tables:
                matrix = tables[value]
                table_requests.append({'insertTable': {'rows': len(matrix), 'columns': len(matrix[0]), 'location': p._loc(at - 1)}})
            else:
                at += p._unit(value) + 1
        _batch(session, url, live[0], requests + list(reversed(table_requests)))
        live = _read(session, url, docid, expected_title=expected_title, expected_tab_id=expected_tab_id)
    if p._limpiar(live[2][:len(before[2])]) != p._limpiar(before[2]):
        raise p.PublicacionError('El prefijo del documento no coincide tras la inserción.')
    found = [x for x in live[2][len(before[2]):] if 'table' in x]
    expected = list(tables.values())
    if len(found) != len(expected):
        raise p.PublicacionError('Conteo inesperado de tablas nativas, no se reenvía.')
    if found and any(_table_text(x) != m for x, m in zip(found, expected)):
        _batch(session, url, live[0], _edits(found, expected, cfg, width))
        live = _read(session, url, docid, expected_title=expected_title, expected_tab_id=expected_tab_id)
    ancla = _verify(before, live, rows, tables, entry, cfg)
    if _acl(session, docid) != acl:
        raise p.PublicacionError('Los permisos cambiaron durante el anexo.')
    registro = p.cargar_registro()
    p.guardar_registro(p.registrar(registro, entry, {**p.contar(prose, blocks), 'tablas': len(tables), 'doc_id': docid}, cfg, ancla, live[0]['revisionId']))
    return {**result, 'estado': 'publicado', 'ancla': ancla, 'prefijo_intacto': True, 'acl_intacta': True}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--lote', type=Path, required=True)
    cli.add_argument('--doc-id', required=True)
    cli.add_argument('--titulo-doc', default=None, help='Título exacto esperado del Doc destino.')
    cli.add_argument('--tab-id', default=None, help='ID de pestaña esperado si el Doc tiene varias.')
    cli.add_argument('--apply', action='store_true')
    a = cli.parse_args()
    entry = p.leer_entrada(a.lote)
    m = json.loads((a.lote / 'manifiesto.json').read_bytes())
    if not entry['key'].startswith('classroom:'):
        raise p.PublicacionError('El lote no es de Classroom.')
    folder = json.loads((p.FORMATO.parent / 'drive-cursos.json').read_bytes())[m['course']]
    match = study_docs._FOLDER_URL.fullmatch(folder)
    if not match:
        raise p.PublicacionError('Carpeta no configurada.')
    with closing(p._sesion()) as session:
        print(json.dumps(run(session, entry, match[1], study_docs._file_id(a.doc_id), a.apply,
                               expected_title=a.titulo_doc, expected_tab_id=a.tab_id), ensure_ascii=False))


if __name__ == '__main__':
    main()
