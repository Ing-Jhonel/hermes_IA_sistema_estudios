"""Prepara un paquete de estudio por semana (SXX) de Google Classroom.

Reúne los adjuntos de todas las publicaciones courseWork y courseWorkMaterials
de la misma semana en un solo paquete, con los mismos originales, texto extraído,
manifiesto y prompts que usa el flujo de Moodle. No analiza ni publica.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

from . import classroom_client as cc
from . import local_state
from . import study_prepare as prep

TITULO = '{curso} — {semana}'


def normalizar_semana(texto):
    valor = (texto or '').strip().upper()
    if not valor:
        return ''
    if valor.startswith('S'):
        valor = valor[1:]
    if not valor.isdigit() or len(valor) > 2:
        raise ValueError('La semana debe tener la forma SXX, por ejemplo S05.')
    return 'S' + valor.zfill(2)


def plan_semanal(sesion, cursos, semana_filtro=''):
    """Devuelve las semanas de cada curso y las publicaciones sin SXX."""
    plan = []
    for curso in cursos:
        publicaciones = cc.listar_publicaciones(sesion, curso['id'])
        semanas, omitidas = cc.agrupar(publicaciones)
        entradas = []
        for clave, grupo in semanas.items():
            if semana_filtro and clave != semana_filtro:
                continue
            entradas.append({'curso': str(curso['name']), 'course_id': curso['id'],
                             'semana': clave, 'publicaciones': grupo['publicaciones'],
                             'archivos': grupo['archivos'], 'duplicados': grupo['duplicados']})
        plan.append({'curso': str(curso['name']), 'course_id': curso['id'], 'semanas': entradas,
                     'omitidas': omitidas})
    return plan


def registro_path():
    return local_state.estado_dir() / 'classroom' / 'preparacion.json'


def leer_registro():
    ruta = registro_path()
    datos = local_state.read_state(ruta) if ruta.is_file() else {}
    datos.setdefault('version', 1)
    datos.setdefault('semanas', {})
    return datos


def preparar_entrada(sesion, entrada, out, plantilla_titulo=TITULO):
    """Crea un paquete nuevo para una semana y amplía su manifiesto."""
    out = Path(out)
    if out.exists():
        raise ValueError('La salida ya existe; elige un directorio nuevo.')
    inputs, omitidos, usados = [], [], set()
    for archivo in entrada['archivos']:
        meta = cc.metadatos(sesion, archivo['id'])
        mime = str(meta.get('mimeType') or '')
        motivo = cc.motivo_omision(mime)
        if motivo:
            omitidos.append({'archivo': archivo['titulo'], 'id': archivo['id'], 'motivo': motivo})
            continue
        nombre = cc.nombre_unico(cc.nombre_archivo(archivo['titulo'] or meta.get('name'), mime), usados)
        inputs.append(prep.Input(
            nombre,
            archivo['url'] or f'https://drive.google.com/file/d/{archivo["id"]}/view',
            download_url=f'drive:{archivo["id"]}',
            item={'id': archivo['id'], 'name': meta.get('name') or nombre, 'mimeType': mime,
                  'size': meta.get('size')}))
    if not inputs:
        raise ValueError('La semana no tiene adjuntos descargables.')
    titulo = plantilla_titulo.format(curso=entrada['curso'], semana=entrada['semana']).strip()
    if not titulo:
        raise ValueError('El título de la entrada quedó vacío.')

    def fetch(src, dest, root):
        cc.descargar(sesion, src.item, dest)

    manifiesto = prep.prepare(out, entrada['curso'], titulo, inputs, fetch=fetch)
    manifiesto['entry_key'] = f'classroom:{entrada["course_id"]}:{entrada["semana"]}'
    manifiesto['classroom'] = {
        'course_id': entrada['course_id'],
        'semana': entrada['semana'],
        'publicaciones': entrada['publicaciones'],
        'duplicados': entrada.get('duplicados', []),
        'omitidos': omitidos,
    }
    local_state.save_state(out / 'manifiesto.json', manifiesto)
    return manifiesto, omitidos


def nuevo_destino(base, usados=()):
    """Directorio nuevo y único para un paquete."""
    base = Path(base)
    sello = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    out, n = base / sello, 2
    while out.exists() or str(out) in usados:
        out = base / f'{sello}-{n}'
        n += 1
    return out


def _resumen_plan(plan, registro):
    cursos = {}
    for bloque in plan:
        semanas = {}
        for entrada in bloque['semanas']:
            clave = f"{entrada['course_id']}:{entrada['semana']}"
            previo = registro['semanas'].get(f'classroom:{clave}', {})
            marca = f"{len(entrada['publicaciones'])}p/{len(entrada['archivos'])}a"
            if previo.get('lote'):
                marca += ' *'
            semanas[entrada['semana']] = marca
        cursos[bloque['curso']] = {'semanas': semanas, 'sin_semana': len(bloque['omitidas'])}
    return local_state.recibo(estado='plan', cursos=cursos, preparadas='* = ya preparada')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--curso', default='', help='Nombre exacto o fragmento del curso; vacío = todos.')
    parser.add_argument('--semana', default='', help='Semana SXX concreta; vacío = todas.')
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument('--simular', action='store_true', help='Muestra el plan sin descargar nada.')
    modo.add_argument('--preparar', action='store_true', help='Descarga y crea un paquete por semana.')
    parser.add_argument('--salida', type=Path, help='Directorio nuevo; solo con una semana seleccionada.')
    parser.add_argument('--titulo', default=TITULO, help='Título de la entrada: {curso} y {semana}.')
    args = parser.parse_args(argv)
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        semana_filtro = normalizar_semana(args.semana)
        if args.salida and not semana_filtro:
            raise ValueError('--salida requiere indicar una sola --semana.')
    except ValueError as exc:
        parser.error(str(exc))
    try:
        with closing(cc.abrir_sesion()) as sesion:
            cursos = cc.elegir_cursos(cc.listar_cursos(sesion), args.curso)
            plan = plan_semanal(sesion, cursos, semana_filtro)
            registro = leer_registro()
            if args.simular:
                print(local_state.salida(_resumen_plan(plan, registro)))
                return 0
            base = local_state.estado_dir() / 'estudio' / 'preparacion'
            usados, errores = set(), 0
            for bloque in plan:
                for entrada in bloque['semanas']:
                    etiqueta = local_state.recibo(curso=entrada['curso'], semana=entrada['semana'])
                    try:
                        out = args.salida or nuevo_destino(base, usados)
                        usados.add(str(out))
                        manifiesto, omitidos = preparar_entrada(sesion, entrada, out, args.titulo)
                        registro['semanas'][manifiesto['entry_key']] = {
                            'curso': entrada['curso'], 'semana': entrada['semana'], 'lote': str(out),
                            'archivos': [{'id': a['id'], 'nombre': f['name']}
                                         for a, f in zip(entrada['archivos'], manifiesto['files'])
                                         if f.get('path')],
                            'preparado_utc': datetime.now(timezone.utc).isoformat()}
                        local_state.save_state(registro_path(), registro)
                        print(local_state.salida(local_state.recibo(
                            estado='preparado', curso=entrada['curso'], semana=entrada['semana'],
                            course_id=entrada['course_id'], lote=str(out),
                            publicaciones=len(entrada['publicaciones']),
                            archivos=len(manifiesto['files']), unidades=len(manifiesto['units']),
                            requiere_atencion=bool(manifiesto['needs_attention']),
                            omitidos=len(omitidos))))
                    except (cc.ClassroomError, ValueError, OSError, RuntimeError) as exc:
                        errores += 1
                        print(local_state.salida(local_state.recibo(
                            estado='error', curso=entrada['curso'], semana=entrada['semana'],
                            detalle=str(exc)[:200])))
            return 1 if errores else 0
    except (cc.ClassroomError, ValueError, OSError) as exc:
        print(local_state.salida(local_state.recibo(estado='error', detalle=str(exc)[:200])))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
