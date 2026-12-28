"""Crea un cuaderno de NotebookLM por cada curso de Google Classroom.

No sube fuentes: las fuentes de cada cuaderno se añaden manualmente. Reutiliza
un cuaderno propio con el nombre exacto del curso y falla si hay ambigüedad.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from . import classroom_client as cc
from . import local_state
from . import notebook_client as nb


def asegurar(sesion_classroom, sesion_notebook, dry=False):
    """Devuelve un informe corto con los cuadernos creados, existentes y errores."""
    cursos = cc.listar_cursos(sesion_classroom)
    titulos = nb.listar_cuadernos(sesion_notebook)
    informe: dict = {'cursos': [], 'creados': [], 'existentes': [], 'por_crear': [], 'errores': []}
    for curso in cursos:
        titulo = str(curso['name']).strip()
        if not titulo:
            continue
        fila = {'curso': titulo, 'course_id': curso['id']}
        ids = titulos.get(titulo, set())
        if len(ids) > 1:
            informe['errores'].append(fila | {'error': 'Varios cuadernos propios con el nombre exacto del curso.'})
            continue
        if ids:
            nid = next(iter(ids))
            informe['existentes'].append(fila | {'cuaderno': nid})
            informe['cursos'].append(fila | {'estado': 'existente', 'cuaderno': nid})
        elif dry:
            informe['por_crear'].append(fila)
            informe['cursos'].append(fila | {'estado': 'por_crear'})
        else:
            creado = nb.solicitud(sesion_notebook, 'POST', '/v1/notebooks', json={'displayName': titulo})
            nid = nb.id_cuaderno(creado.get('name'))
            confirmado = nb.solicitud(sesion_notebook, 'GET', f'/v1/notebooks/{nid}')
            if confirmado.get('displayName') != titulo or nb.id_cuaderno(confirmado.get('name')) != nid:
                raise ValueError('NotebookLM no confirmó el nombre exacto del cuaderno.')
            titulos.setdefault(titulo, set()).add(nid)
            informe['creados'].append(fila | {'cuaderno': nid})
            informe['cursos'].append(fila | {'estado': 'creado', 'cuaderno': nid})
    return informe


def _resumen(informe):
    return local_state.recibo(
        estado='ok' if not informe['errores'] else 'parcial',
        creados=len(informe['creados']), existentes=len(informe['existentes']),
        por_crear=len(informe['por_crear']), errores=len(informe['errores']),
        cursos=[{k: fila.get(k) for k in ('curso', 'estado', 'cuaderno') if fila.get(k)}
                for fila in informe['cursos']])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simular', action='store_true', help='Solo informa sin crear cuadernos.')
    args = parser.parse_args(argv)
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        with closing(cc.abrir_sesion()) as sesion_classroom, \
                closing(nb.abrir_sesion()) as sesion_notebook:
            informe = asegurar(sesion_classroom, sesion_notebook, args.simular)
    except (cc.ClassroomError, nb.ErrorSubida, ValueError, OSError) as exc:
        print(local_state.salida(local_state.recibo(estado='error', detalle=str(exc)[:200])))
        return 1
    informe['consulta_utc'] = datetime.now(timezone.utc).isoformat()
    informe['simulacion'] = args.simular
    informe['ok'] = not informe['errores']
    if not args.simular:
        local_state.save_state(local_state.estado_dir() / 'classroom' / 'cuadernos-ultima-ejecucion.json',
                               informe)
    print(local_state.salida(_resumen(informe)))
    return 0 if informe['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
