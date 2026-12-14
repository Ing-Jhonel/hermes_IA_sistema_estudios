#!/usr/bin/env python3
"""Poda segura de lotes de preparación (ADR 0020).

Conserva lo que permite revertir o volver a publicar: manifiesto, cotejo,
Markdown revisado, texto extraído, originales y el publicador del lote.
Elimina renders PNG y respaldos pesados del documento anexado.

Por defecto solo informa (--dry-run). Con --apply borra de verdad.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import local_state  # noqa: E402

CONSERVAR = {'manifiesto.json', 'cotejo.json', 'apuntes.md', 'apuntes-revisados.md',
             'pdf-texto.md', 'publicar_rest.py', '01-texto.md', '02-fichas-visuales.md',
             'revisado.json', 'publicar.py', 'antes-publicador-unico.json'}
CONSERVAR_DIRS = {'originales', 'prompts', 'referencia-mit'}


def _peso(path):
    try:
        return path.stat().st_size
    except OSError:
        return 0


def es_publicado(lote):
    """Evidencia de una escritura real: manifiesto, cotejo y respaldo previo."""
    if not (lote / 'manifiesto.json').is_file() or not (lote / 'cotejo.json').is_file():
        return False
    return any(p.name.startswith('antes-') for p in lote.glob('*.json'))


def plan(root):
    """Devuelve el inventario de lo que se borraría, sin tocar nada."""
    root = Path(root)
    if not root.is_dir():
        raise ValueError(f'No existe la carpeta de lotes: {root}')
    lotes = []
    for lote in sorted(p for p in root.iterdir() if p.is_dir()):
        publicado = es_publicado(lote)
        borrar = []
        if publicado:
            for archivo in sorted(lote.iterdir()):
                if archivo.is_dir():
                    continue
                pesado = (archivo.suffix.lower() in ('.png', '.jpg', '.jpeg')
                          or (archivo.name.startswith('antes-') and archivo.name not in CONSERVAR)
                          or archivo.name.endswith(('.part', '.tmp')))
                if pesado:
                    borrar.append(archivo)
        lotes.append({
            'lote': lote.name,
            'ruta': str(lote),
            'publicado': publicado,
            'archivos': [p.name for p in borrar],
            'bytes': sum(_peso(p) for p in borrar),
        })
    return lotes


def aplicar(planificado):
    """Borra lo planificado; devuelve el total liberado."""
    liberado = 0
    for item in planificado:
        base = Path(item['ruta'])
        for nombre in item['archivos']:
            objetivo = base / nombre
            if objetivo.is_file() and not objetivo.is_symlink():
                tam = _peso(objetivo)
                objetivo.unlink()
                liberado += tam
    return liberado


def main(argv=None):
    ap = argparse.ArgumentParser(description='Poda lotes publicados sin perder la evidencia.')
    ap.add_argument('--raiz', default=None, help='carpeta de lotes (por defecto, estado local)')
    ap.add_argument('--apply', action='store_true', help='borra de verdad; sin esto solo informa')
    args = ap.parse_args(argv)

    raiz = Path(args.raiz) if args.raiz else local_state.estado_dir() / 'estudio' / 'preparacion'
    inventario = plan(raiz)
    total = sum(i['bytes'] for i in inventario)
    publicados = sum(1 for i in inventario if i['publicado'])
    recibo = {
        'estado': 'aplicado' if args.apply else 'dry-run',
        'lotes': len(inventario),
        'publicados': publicados,
        'archivos': sum(len(i['archivos']) for i in inventario),
        'bytes': total,
        'mb': round(total / 1048576, 1),
    }
    if args.apply:
        recibo['liberado_mb'] = round(aplicar(inventario) / 1048576, 1)
    print(local_state.salida(json.dumps(recibo, ensure_ascii=False, sort_keys=True), resumen=recibo))
    if args.apply:
        return 0
    detalle = '\n'.join(f"{i['lote']}: {len(i['archivos'])} archivos, {i['bytes']/1048576:.1f} MB"
                        for i in inventario if i['archivos'])
    print(local_state.salida(detalle, nombre='poda-detalle', resumen=recibo))
    return 0


if __name__ == '__main__':
    sys.exit(main())
