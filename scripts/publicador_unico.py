#!/usr/bin/env python3
"""Publicador único determinista de apuntes en Google Docs (ADR 0020).

Consolida los publicadores por lote. Lee el diseño de config/docs-formato.json,
inserta al final con requiredRevisionId, aplica estilos por rangos UTF-16 y
verifica por relectura. Nunca imprime cuerpos de documentos: devuelve recibos.

Uso:
    python -B -m scripts.publicador_unico --lote <dir> --vigente
    python -B -m scripts.publicador_unico --lote <dir> --plan
    python -B -m scripts.publicador_unico --lote <dir> --apply
    python -B -m scripts.publicador_unico --lote <dir> --verify
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import local_state  # noqa: E402

DOC_ID = '19nyefWckICRN9q6nK-HB-5bvlZ4NBG5rL_2lBfqHHck'
TAB_ID = 't.0'
TITULO_DOC = 'Explicaciones de cada documento'
DOCS = f'https://docs.googleapis.com/v1/documents/{DOC_ID}'
DRIVE = 'https://www.googleapis.com/drive/v3/files/'
FORMATO = Path(__file__).resolve().parent.parent / 'config' / 'docs-formato.json'

PALETA = dict(comment='5F6368', string='137333', directive='9334A8',
              keyword='174EA6', number='B06000', call='185ABC')
LEX = re.compile(
    r'(?P<comment>//[^\n]*|/\*.*?\*/)'
    r'|(?P<string>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
    r'|(?P<directive>^\s*#\w+)'
    r'|(?P<keyword>\b(?:int|char|long|short|unsigned|signed|float|double|uint\d+_t|int\d+_t|'
    r'void|struct|union|enum|typedef|static|extern|const|return|if|else|for|while|do|switch|'
    r'case|break|continue|goto|sizeof|NULL|true|false)\b)'
    r'|(?P<number>\b(?:0x[0-9a-fA-F]+|\d+)\b)'
    r'|(?P<call>\b[A-Za-z_]\w*(?=\s*\())',
    re.M | re.S)

ESTILOS = {'H1': 'titulo_analisis', 'H2': 'tema', 'SUB': 'subtema', 'SOURCE': 'enlace_original'}
NOMBRADOS = {'H1': 'HEADING_1', 'H2': 'HEADING_2'}


class PublicacionError(RuntimeError):
    """Destino, escritura o relectura no verificables."""


# --------------------------------------------------------------------------
# Utilidades de formato
# --------------------------------------------------------------------------

def cargar_formato(ruta=FORMATO):
    cfg = json.loads(Path(ruta).read_bytes())
    for clave in ('estilos', 'parrafo', 'bloque_codigo', 'codigo_en_linea', 'fuente'):
        if clave not in cfg:
            raise PublicacionError(f'Falta {clave} en docs-formato.json.')
    return cfg


def huella_estilos(cfg):
    """Huella estable de la parte del diseño que afecta a la publicación."""
    partes = {k: cfg[k] for k in ('fuente', 'parrafo', 'estilos', 'bloque_codigo', 'codigo_en_linea')}
    datos = json.dumps(partes, sort_keys=True, ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(datos).hexdigest()


def _rgb(hexadecimal):
    texto = hexadecimal.lstrip('#')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', texto):
        raise PublicacionError(f'Color no válido: {hexadecimal}')
    canales = {k: int(texto[i:i + 2], 16) / 255 for i, k in zip((0, 2, 4), ('red', 'green', 'blue'))}
    return {'color': {'rgbColor': canales}}


def _sin_ceros(color):
    return {k: v for k, v in color['color']['rgbColor'].items() if v}


# --------------------------------------------------------------------------
# Lectura de la entrada
# --------------------------------------------------------------------------

def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def leer_entrada(lote):
    """Carga manifiesto, cotejo y Markdown revisado, verificando sus huellas."""
    lote = Path(lote)
    manifiesto = json.loads((lote / 'manifiesto.json').read_bytes())
    cotejo = json.loads((lote / 'cotejo.json').read_bytes())
    archivo = lote / 'apuntes-revisados.md'
    for f in manifiesto.get('files', []):
        ruta = lote / f['path']
        if not ruta.is_file() or _sha(ruta) != f.get('sha256'):
            raise PublicacionError(f'El original {f.get("name")} no coincide con su huella.')
    sha = _sha(archivo)
    if cotejo.get('sha256') != sha:
        raise PublicacionError('El Markdown revisado no coincide con el cotejo B.')
    if cotejo.get('unresolved'):
        raise PublicacionError('El cotejo tiene pendientes: no se publica como completo.')
    esperado = {f['name']: f['sha256'] for f in manifiesto.get('files', [])}
    if cotejo.get('source_sha256') != esperado:
        raise PublicacionError('Las huellas de los originales no coinciden con el cotejo.')
    return {
        'lote': lote,
        'key': manifiesto.get('entry_key') or manifiesto.get('module_id'),
        'module_id': manifiesto.get('module_id'),
        'title': manifiesto.get('title'),
        'files': manifiesto.get('files', []),
        'markdown': archivo.read_text(encoding='utf-8-sig'),
        'sha256': sha,
    }


def _clave(entrada):
    """Clave estable del registro: módulo de Moodle o semana de Classroom."""
    return entrada['key'] if entrada.get('key') is not None else entrada.get('module_id')


def construir_filas(markdown, title, nombres):
    """Convierte el Markdown revisado en filas tipadas para Docs.

    El título y la línea Fuente las genera el publicador a partir del manifiesto;
    el Markdown aporta el desarrollo desde `Objetivo:`.
    """
    filas = [('H1', title, {}), ('SOURCE', 'Fuente: ' + ', '.join(nombres), {})]
    bloques, codigo, titulos, contenido = [], None, 0, False
    for linea in markdown.splitlines():
        if codigo is not None:
            if linea == '```':
                if not codigo or not codigo[0].strip() or not codigo[-1].strip():
                    raise PublicacionError('Bloque de código vacío o mal cerrado.')
                bloques.append(codigo)
                filas.extend(('CODE', s, {'first': i == 0, 'last': i == len(codigo) - 1})
                             for i, s in enumerate(codigo))
                codigo = None
            else:
                codigo.append(linea)
            continue
        if linea.startswith('```'):
            codigo = []
            continue
        if not linea.strip():
            continue
        if linea.startswith('# '):
            titulos += 1
            if titulos > 1 or contenido:
                raise PublicacionError('El título debe ser el primer encabezado y único.')
            continue
        tipo, texto = 'BODY', linea
        for prefijo, clave in (('### ', 'SUB'), ('## ', 'H2'), ('- ', 'UL')):
            if texto.startswith(prefijo):
                tipo, texto = clave, texto[len(prefijo):]
                break
        numero = re.match(r'^(\d+)\. (.*)$', texto) if tipo == 'BODY' else None
        if numero:
            tipo, texto = 'OL', numero.group(2)
        if texto.startswith(('```', '|', '> ', 'Fuente:')):
            raise PublicacionError(f'Línea no admitida: {texto[:40]}')
        contenido = True
        limpio, negritas, menciones, pos = '', [], [], 0
        for marca in re.finditer(r'\*\*([^*]+)\*\*|`([^`]+)`|(?<!\*)\*([^*]+)\*(?!\*)', texto):
            limpio += texto[pos:marca.start()]
            valor = marca[marca.lastindex].replace('`', '')
            inicio = len(limpio)
            limpio += valor
            pos = marca.end()
            if marca.lastindex == 1:
                negritas.append((inicio, len(limpio)))
                crudo = marca[1]
                for sub in re.finditer(r'`([^`]+)`', crudo):
                    a = inicio + len(crudo[:sub.start()].replace('`', ''))
                    menciones.append((a, a + len(sub[1])))
            elif marca.lastindex == 2:
                menciones.append((inicio, len(limpio)))
        limpio += texto[pos:]
        if '**' in limpio or '`' in limpio:
            raise PublicacionError('Marcas de formato sin cerrar en la prosa.')
        filas.append((tipo, limpio, {
            'number': int(numero.group(1)) if numero else None,
            'bold': negritas,
            'inline': menciones if tipo in ('BODY', 'OL', 'UL') else [],
        }))
    if codigo is not None:
        raise PublicacionError('Bloque de código sin cerrar.')
    if not filas:
        raise PublicacionError('El Markdown no tiene contenido publicable.')
    objetivos = [s for _, s, _ in filas if s.startswith('Objetivo: ')]
    if len(objetivos) != 1:
        raise PublicacionError('Debe existir un único párrafo Objetivo:.')
    if titulos != 1:
        raise PublicacionError('El Markdown debe empezar con un único título.')
    if filas[2][0] != 'BODY' or not filas[2][1].startswith('Objetivo: '):
        raise PublicacionError('El desarrollo debe empezar con el párrafo Objetivo:.')
    if sum(1 for t, _, _ in filas if t == 'H2') == 0:
        raise PublicacionError('El desarrollo no tiene temas (H2).')
    return filas, bloques


def contar(filas, bloques):
    return {
        'parrafos': len(filas),
        'bloques': len(bloques),
        'numerados': sum(1 for t, _, _ in filas if t == 'OL'),
        'vinetas': sum(1 for t, _, _ in filas if t == 'UL'),
    }


# --------------------------------------------------------------------------
# Registro local
# --------------------------------------------------------------------------

def registro_path():
    return local_state.estado_dir() / 'estudio' / 'publicaciones.json'


def cargar_registro(path=None):
    path = Path(path or registro_path())
    data = local_state.read_state(path)
    data.setdefault('version', 1)
    data.setdefault('publicaciones', {})
    return data


def guardar_registro(data, path=None):
    local_state.save_state(Path(path or registro_path()), data)


def esta_vigente(data, entrada, cfg):
    fila = data.get('publicaciones', {}).get(str(_clave(entrada)))
    if not isinstance(fila, dict):
        return False, {}
    igual = (fila.get('sha256') == entrada['sha256']
             and fila.get('estilos_sha256') == huella_estilos(cfg)
             and bool(fila.get('ancla')))
    return igual, fila


def registrar(data, entrada, conteos, cfg, ancla, revision=None):
    data['publicaciones'][str(_clave(entrada))] = {
        'titulo': entrada['title'],
        'ancla': ancla,
        'sha256': entrada['sha256'],
        'estilos_sha256': huella_estilos(cfg),
        'revision': revision,
        **conteos,
    }
    return data


# --------------------------------------------------------------------------
# Google Docs
# --------------------------------------------------------------------------

def _sesion():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials

    ruta = os.environ.get('STUDIES_DOCS_CREDENTIALS_FILE')
    if not ruta:
        ruta = str(local_state.estado_dir() / 'auth' / 'drive-docs-jgapazap-picker.json')
    if not Path(ruta).is_file():
        raise PublicacionError('Falta la autorización de Docs (STUDIES_DOCS_CREDENTIALS_FILE).')
    return AuthorizedSession(Credentials.from_authorized_user_file(ruta))


def _get(sesion, url, **params):
    r = sesion.get(url, params=params, timeout=30)
    if r.status_code != 200:
        raise PublicacionError(f'Google respondió HTTP {r.status_code}.')
    return r.json()


def leer_doc(sesion):
    doc = _get(sesion, DOCS, includeTabsContent='true')
    if doc.get('documentId') != DOC_ID or doc.get('title') != TITULO_DOC:
        raise PublicacionError('Google Docs devolvió un documento distinto al esperado.')
    pestañas = doc.get('tabs') or []
    pestaña = next((t for t in pestañas if t.get('tabProperties', {}).get('tabId') == TAB_ID), None)
    if pestaña is None:
        raise PublicacionError(f'No existe la pestaña {TAB_ID}.')
    cuerpo = pestaña['documentTab']['body']['content']
    if not isinstance(cuerpo, list) or len(cuerpo) < 2:
        raise PublicacionError('El cuerpo del documento no es utilizable.')
    return doc, pestaña['documentTab'], cuerpo


def permisos(sesion):
    datos = _get(sesion, DRIVE + DOC_ID + '/permissions', fields='nextPageToken,permissions(id,type,role)')
    lista = datos.get('permissions') or []
    if not lista or datos.get('nextPageToken') or any(p.get('type') != 'user' for p in lista):
        raise PublicacionError('El documento no tiene ACL privada de usuarios.')
    return sorted(({'id': p['id'], 'role': p['role']} for p in lista), key=lambda x: x['id'])


def _unit(texto):
    return len(texto.encode('utf-16-le')) // 2


def _txt(parrafo):
    return ''.join(e.get('textRun', {}).get('content', '') for e in parrafo.get('paragraph', {}).get('elements', []))


def _rg(a, z):
    return {'startIndex': a, 'endIndex': z, 'tabId': TAB_ID}


def _loc(a):
    return {'index': a, 'tabId': TAB_ID}


def _pt(n):
    return {'magnitude': n, 'unit': 'PT'}


def _fmt(a, z, kind, **campos):
    return {'update' + kind[0].upper() + kind[1:]: {'range': _rg(a, z), kind: campos, 'fields': ','.join(campos)}}


def _limpiar(obj):
    if isinstance(obj, list):
        return [_limpiar(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _limpiar(v) for k, v in obj.items() if k != 'contentUri'}
    return obj


def _construir(entrada, filas, cfg, inicio, previo_lista):
    """Solicitudes de inserción y estilo; `inicio` es el índice del salto final."""
    base = _rgb('202124')
    sombra = {'backgroundColor': _rgb('F1F3F4')}
    mono = {'fontFamily': 'Roboto Mono', 'weight': 400}
    ic = cfg['codigo_en_linea']
    ic_color = _rgb(cfg['estilos'][ic['color_desde']]['color'])
    rgb_ic = _sin_ceros(ic_color)
    borde = {'color': _rgb('A6A6A6'), 'width': _pt(0.75), 'padding': _pt(6), 'dashStyle': 'SOLID'}
    parrafo_pt = cfg['parrafo']['espacio_despues_pt']
    bcfg = cfg['bloque_codigo']

    texto = '\n' + '\n'.join(s for _, s, _ in filas)
    req = [{'insertText': {'location': _loc(inicio), 'text': texto}}]
    pos = inicio + 1
    if previo_lista:
        req.append({'deleteParagraphBullets': {'range': _rg(pos, pos + _unit(texto) - 1)}})

    grupos, anterior = [], None
    for tipo, contenido, extra in filas:
        fin = pos + _unit(contenido)
        es_codigo = tipo == 'CODE'
        estilo = {
            'namedStyleType': NOMBRADOS.get(tipo, 'NORMAL_TEXT'),
            'lineSpacing': 100 if es_codigo else 115,
            'spaceAbove': _pt(bcfg['espacio_antes_pt'] if extra.get('first') else 0),
            'spaceBelow': _pt((bcfg['espacio_despues_pt'] if extra.get('last') else 0) if es_codigo else parrafo_pt),
            'indentStart': _pt(8 if es_codigo else 0),
            'indentFirstLine': _pt(8 if es_codigo else 0),
            'keepWithNext': tipo in ('H1', 'H2', 'SUB', 'SOURCE'),
        }
        if es_codigo:
            estilo['shading'] = sombra
        if tipo == 'H1':
            estilo['borderTop'] = borde
        if tipo == 'SOURCE':
            estilo['borderBottom'] = borde
        req.append(_fmt(pos, fin + 1, 'paragraphStyle', **estilo))

        definicion = cfg['estilos'][ESTILOS.get(tipo, 'explicacion')]
        color = base if es_codigo else _rgb(definicion['color'])
        if fin > pos:
            cambio = _fmt(pos, fin, 'textStyle',
                          weightedFontFamily=mono if es_codigo else {'fontFamily': cfg['fuente'], 'weight': 400},
                          fontSize=_pt(9 if es_codigo else definicion['tamano_pt']),
                          foregroundColor=color,
                          bold=definicion.get('negrita', False),
                          italic=False,
                          underline=False)
            cambio['updateTextStyle']['fields'] += ',link,backgroundColor'
            req.append(cambio)

        if es_codigo:
            for m in LEX.finditer(contenido):
                req.append(_fmt(pos + _unit(contenido[:m.start()]), pos + _unit(contenido[:m.end()]),
                                'textStyle', foregroundColor=_rgb(PALETA[m.lastgroup])))

        if tipo == 'SOURCE':
            for f in entrada['files']:
                etiqueta = f['name']
                if etiqueta not in contenido:
                    raise PublicacionError(f'La línea Fuente no contiene {etiqueta}.')
                a = contenido.index(etiqueta)
                req.append(_fmt(pos + _unit(contenido[:a]), pos + _unit(contenido[:a + len(etiqueta)]),
                                'textStyle', link={'url': f['url']}, foregroundColor=color, underline=True))

        for a, b in extra.get('bold', []):
            req.append(_fmt(pos + _unit(contenido[:a]), pos + _unit(contenido[:b]), 'textStyle', bold=True))
        for a, b in extra.get('inline', []):
            req.append(_fmt(pos + _unit(contenido[:a]), pos + _unit(contenido[:b]),
                            'textStyle', italic=ic['cursiva'], foregroundColor=ic_color))
        if contenido.startswith('Objetivo: '):
            req.append(_fmt(pos, pos + _unit('Objetivo:'), 'textStyle', bold=True))

        if tipo in ('OL', 'UL'):
            if anterior != tipo or extra['number'] == 1:
                grupos.append([pos, fin + 1, tipo])
            else:
                grupos[-1][1] = fin + 1
        anterior, pos = tipo, fin + 1

    for a, z, tipo in reversed(grupos):
        req.append({'createParagraphBullets': {
            'range': _rg(a, z),
            'bulletPreset': 'NUMBERED_DECIMAL_ALPHA_ROMAN' if tipo == 'OL' else 'BULLET_DISC_CIRCLE_SQUARE'}})
    for a, z, _ in grupos:
        req.append(_fmt(a, z, 'paragraphStyle', spacingMode='NEVER_COLLAPSE', spaceBelow=_pt(parrafo_pt)))
    return req, texto


def _verificar(previo, actual, filas, permisos_previos, permisos_ahora, entrada, cfg):
    """Coteja prefijo intacto, sufijo exacto, estilos y ACL. Lanza si algo no cuadra."""
    doc_previo, _, cuerpo_previo = previo
    _, _, cuerpo = actual
    if _limpiar(cuerpo[:len(cuerpo_previo)]) != _limpiar(cuerpo_previo):
        raise PublicacionError('El contenido previo al anexo cambió.')
    nuevas = cuerpo[len(cuerpo_previo):]
    if len(nuevas) != len(filas):
        raise PublicacionError(f'Se esperaban {len(filas)} párrafos nuevos y hay {len(nuevas)}.')
    ic = cfg['codigo_en_linea']
    rgb_ic = _sin_ceros(_rgb(cfg['estilos'][ic['color_desde']]['color']))
    for item, (tipo, contenido, extra) in zip(nuevas, filas):
        parrafo = item.get('paragraph', {})
        estilo = parrafo.get('paragraphStyle', {})
        if _txt(item) != contenido + '\n':
            raise PublicacionError(f'Texto distinto al revisado en: {contenido[:40]}')
        if bool(parrafo.get('bullet')) != (tipo in ('UL', 'OL')):
            raise PublicacionError(f'Lista inesperada en: {contenido[:40]}')
        if estilo.get('namedStyleType') != NOMBRADOS.get(tipo, 'NORMAL_TEXT'):
            raise PublicacionError('Nivel de encabezado distinto al previsto.')
        elementos = parrafo.get('elements', [])
        posiciones_bold, posiciones_ital, at = set(), set(), 0
        for e in elementos:
            run = e.get('textRun', {})
            st = run.get('textStyle', {})
            L = len(run.get('content', ''))
            if st.get('bold'):
                posiciones_bold.update(range(at, at + L))
            color = st.get('foregroundColor', {}).get('color', {}).get('rgbColor', {})
            if st.get('italic', False) == ic['cursiva'] and all(
                    color.get(c, 0) == rgb_ic.get(c, 0) for c in ('red', 'green', 'blue')):
                posiciones_ital.update(range(at, at + L))
            at += L
        if not {i for a, b in extra.get('bold', []) for i in range(a, b)} <= posiciones_bold:
            raise PublicacionError('Falta una negrita prevista.')
        if posiciones_ital != {i for a, b in extra.get('inline', []) for i in range(a, b)}:
            raise PublicacionError('Las menciones de código no quedaron en cursiva azul.')
        if tipo == 'CODE':
            if not estilo.get('shading'):
                raise PublicacionError('El bloque de código perdió el fondo.')
            if not all(e['textRun']['textStyle']['weightedFontFamily']['fontFamily'] == 'Roboto Mono'
                       for e in elementos if e['textRun']['content'].strip()):
                raise PublicacionError('El bloque de código perdió la fuente monoespaciada.')
        elif parrafo.get('bullet'):
            if estilo.get('spacingMode') != 'NEVER_COLLAPSE':
                raise PublicacionError('La lista no conserva NEVER_COLLAPSE.')
        else:
            if estilo.get('spaceBelow', {}).get('magnitude') != cfg['parrafo']['espacio_despues_pt']:
                raise PublicacionError('Falta el espaciado posterior del párrafo.')
    if not nuevas[0]['paragraph']['paragraphStyle'].get('borderTop'):
        raise PublicacionError('Falta la divisoria superior del análisis.')
    if not nuevas[1]['paragraph']['paragraphStyle'].get('borderBottom'):
        raise PublicacionError('Falta la divisoria bajo la fuente.')
    enlaces = [(e['textRun']['content'], e['textRun']['textStyle']['link']['url'])
               for x in nuevas for e in x['paragraph']['elements']
               if e.get('textRun', {}).get('textStyle', {}).get('link')]
    if enlaces != [(f['name'], f['url']) for f in entrada['files']]:
        raise PublicacionError('Los enlaces de la línea Fuente no coinciden.')
    if sum(1 for x in cuerpo if _txt(x).strip() == entrada['title']) != 1:
        raise PublicacionError('El título de la entrada aparece más de una vez.')
    if permisos_previos != permisos_ahora:
        raise PublicacionError('Los permisos del documento cambiaron durante la publicación.')
    return nuevas[0]['paragraph']['paragraphStyle'].get('headingId')


def aplicar(entrada, cfg, sesion=None):
    """Publica la entrada al final del documento y devuelve un recibo."""
    filas, bloques = construir_filas(entrada['markdown'], entrada['title'], [f['name'] for f in entrada['files']])
    conteos = contar(filas, bloques)
    sesion = sesion or _sesion()
    doc, _, cuerpo = leer_doc(sesion)
    acl = permisos(sesion)
    if any(_txt(x).strip() == entrada['title'] for x in cuerpo):
        raise PublicacionError('La entrada ya existe en el documento; no se duplica.')
    ultimo = cuerpo[-1]
    if 'paragraph' not in ultimo:
        raise PublicacionError('El documento no termina en párrafo.')
    revision = doc.get('revisionId')
    if not revision:
        raise PublicacionError('Sin revisión de Docs no se puede proteger la escritura.')
    inicio = ultimo['endIndex'] - 1
    previo_lista = bool(ultimo['paragraph'].get('bullet'))
    req, _ = _construir(entrada, filas, cfg, inicio, previo_lista)

    respaldo = entrada['lote'] / 'antes-publicador-unico.json'
    if respaldo.exists():
        previo = json.loads(respaldo.read_bytes())
        if previo.get('sha256') != entrada['sha256'] or previo.get('acl') != acl:
            raise PublicacionError('Hay un respaldo de otra ejecución; no se reescribe.')
    else:
        respaldo.write_text(json.dumps({'doc': doc, 'acl': acl, 'sha256': entrada['sha256']},
                                       ensure_ascii=False), encoding='utf-8')
        previo = {'doc': doc, 'acl': acl, 'sha256': entrada['sha256']}

    r = sesion.post(DOCS + ':batchUpdate', timeout=60,
                    json={'requests': req, 'writeControl': {'requiredRevisionId': revision}})
    if r.status_code != 200:
        raise PublicacionError(f'Docs rechazó la escritura: HTTP {r.status_code}.')
    nuevo_doc, _, _ = leer_doc(sesion)
    ancla = _verificar((previo['doc'], None, previo['doc']['tabs'][0]['documentTab']['body']['content']),
                       (nuevo_doc, None, nuevo_doc['tabs'][0]['documentTab']['body']['content']),
                       filas, previo['acl'], permisos(sesion), entrada, cfg)
    return {**conteos, 'ancla': ancla, 'estilos_ok': True, 'acl': 'privada',
            'revision': nuevo_doc.get('revisionId'), 'estado': 'publicado'}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description='Publica una entrada revisada en el Doc de apuntes.')
    ap.add_argument('--lote', required=True, help='carpeta del lote preparado')
    ap.add_argument('--registro', default=None, help='ruta alternativa de publicaciones.json')
    grupo = ap.add_mutually_exclusive_group(required=True)
    grupo.add_argument('--vigente', action='store_true', help='solo coteja el registro, sin red')
    grupo.add_argument('--plan', action='store_true', help='previsualiza sin escribir')
    grupo.add_argument('--apply', action='store_true', help='publica y verifica')
    grupo.add_argument('--verify', action='store_true', help='verifica una publicación registrada')
    args = ap.parse_args(argv)

    cfg = cargar_formato()
    entrada = leer_entrada(args.lote)
    registro = cargar_registro(args.registro)
    vigente, fila = esta_vigente(registro, entrada, cfg)
    if args.vigente:
        print(local_state.salida(local_state.recibo(
            estado='ya vigente' if vigente else 'pendiente',
            ancla=fila.get('ancla') if vigente else None,
            sha256=entrada['sha256'][:12],
            modulo=entrada['module_id'], clave=str(_clave(entrada)))))
        return 0

    filas, bloques = construir_filas(entrada['markdown'], entrada['title'], [f['name'] for f in entrada['files']])
    conteos = contar(filas, bloques)
    if args.plan:
        print(local_state.salida(local_state.recibo(
            estado='plan', modulo=entrada['module_id'], clave=str(_clave(entrada)),
            titulo=entrada['title'], vigente=vigente, **conteos)))
        return 0

    if args.verify:
        if not vigente:
            print(local_state.salida(local_state.recibo(estado='sin registro vigente',
                                                        modulo=entrada['module_id'])))
            return 1
        sesion = _sesion()
        doc, _, cuerpo = leer_doc(sesion)
        ancla = fila.get('ancla')
        presente = any(p.get('paragraph', {}).get('paragraphStyle', {}).get('headingId') == ancla
                       for p in cuerpo)
        actual = contar(filas, bloques)
        ok = presente and all(fila.get(k) == v for k, v in actual.items())
        print(local_state.salida(local_state.recibo(
            estado='verificado' if ok else 'discrepancia', ancla=ancla,
            parrafos=actual['parrafos'], bloques=actual['bloques'],
            estilos_ok=bool(ok), acl='privada')))
        return 0 if ok else 1

    if vigente:
        print(local_state.salida(local_state.recibo(
            estado='ya vigente', ancla=fila.get('ancla'), parrafos=fila.get('parrafos'),
            bloques=fila.get('bloques'), estilos_ok=True, acl='privada')))
        return 0

    recibo = aplicar(entrada, cfg)
    registrar(registro, entrada, conteos, cfg, recibo['ancla'], recibo.get('revision'))
    guardar_registro(registro, args.registro)
    print(local_state.salida(local_state.recibo(**recibo), resumen=recibo))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (PublicacionError, ValueError) as exc:
        print(local_state.salida(local_state.recibo(estado='error', detalle=str(exc)[:300])))
        sys.exit(2)
