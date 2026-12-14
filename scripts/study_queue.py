"""Cola manual y local de una selección explícita de módulos de Sistemas Operativos."""
import argparse
from contextlib import contextmanager
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
from shutil import copyfile, rmtree
from tempfile import gettempdir
from uuid import uuid4

from scripts import local_state
from scripts.study_pilot import validate_review

COURSE = '26-II ESIS SISTEMAS OPERATIVOS-B F2'
STATE = 'cola.json'
PROMPTS = ('prompts/01-extraer.md', 'prompts/02-explicar.md', 'prompts/03-revisar.md')
SHARED = ('manifiesto.json', '01-texto.md')
VISUAL = '02-fichas-visuales.md'
OUTPUTS = {'draft': ('indice.json', 'fichas-visuales.md', 'borrador.json'),
           'review': ('revision.json',), 'approval': ('aprobacion.json',),
           'publication': ('verificacion.json',)}
STAGES = ('prepare', *OUTPUTS)


def _selection(course, ids):
    if (course != COURSE or not ids or any(type(i) is not int or i < 1 for i in ids)
            or len(ids) != len(set(ids))):
        raise ValueError('Usa el curso exacto de Sistemas Operativos e IDs de módulo positivos, sin repetir.')


def _job(path):
    path = Path(path).resolve()
    if path.drive.startswith('\\\\'):
        raise ValueError('La cola requiere una ruta local, no una ubicación de red.')
    synced = [Path(os.environ[k]).resolve() for k in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial')
              if os.environ.get(k)]
    if any(p.name.casefold().startswith('onedrive') for p in (path, *path.parents)) or any(
            path.is_relative_to(p) for p in synced):
        raise ValueError('La cola debe guardarse fuera de OneDrive.')
    return path


def create(job, course, ids):
    ids = list(ids)
    _selection(course, ids)
    job = _job(job)
    with local_state.sync_lock(job / STATE):
        if (job / STATE).exists():
            raise ValueError('La cola ya existe; no se cambia la selección al reanudar.')
        local_state.save_state(job / STATE, {'version': 1, 'course': COURSE, 'modules': ids,
                                            'checkpoints': {}})


def _load(job):
    data = local_state.read_state(job / STATE)
    if data.get('version') != 1 or not isinstance(data.get('modules'), list) or not isinstance(
            data.get('checkpoints'), dict):
        raise ValueError('Cola inexistente o inválida.')
    _selection(data.get('course'), data['modules'])
    return data


def status(job):
    job = _job(job)
    data = _load(job)
    return [{'module_id': module, 'next': _next(job, _row(data, module))} for module in data['modules']]


def _row(data, module):
    if type(module) is not int or module not in data['modules']:
        raise ValueError('El módulo no pertenece a la selección explícita.')
    return data['checkpoints'].get(str(module), {})


def _file(root, name):
    parts = name.split('/') if isinstance(name, str) else []
    if not parts or any(not re.fullmatch(r'[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)?', p) for p in parts):
        raise ValueError('Ruta de artefacto inválida.')
    path = root.joinpath(*parts)
    if path.resolve() != path or not path.is_file():
        raise ValueError(f'Artefacto local inexistente o enlazado: {name}.')
    return path


def _hash(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def _manifest(root, module):
    manifest = _load_object(_file(root, SHARED[0]))
    if (manifest.get('version') != 1 or manifest.get('course') != COURSE
            or type(manifest.get('module_id')) is not int or manifest['module_id'] != module
            or not _text(manifest.get('title'))):
        raise ValueError('El manifiesto no corresponde al curso y módulo seleccionados.')
    files = _index(manifest.get('files'), r'F\d{3,}')
    units = _index(manifest.get('units'), r'F\d{3,}-U\d{3,}')
    paths = list(SHARED + PROMPTS + (VISUAL,))
    for name in paths[1:]:
        if not _file(root, name).read_text(encoding='utf-8-sig').strip():
            raise ValueError('Falta texto del paquete o un prompt está vacío.')
    for key, original in files.items():
        name = original.get('path')
        if name is None:
            continue
        if not isinstance(name, str) or not re.fullmatch(rf'originales/{key}\.[a-z0-9]+', name):
            raise ValueError('Ruta de original inválida.')
        path = _file(root, name)
        if path.stat().st_size != original.get('size') or _hash(path) != original.get('sha256'):
            raise ValueError('El original no coincide con la huella del manifiesto.')
        paths.append(name)
    seen = set()
    coordinates = set()
    for key, unit in units.items():
        owner = key.split('-')[0]
        if unit.get('file_id') != owner or owner not in files or unit.get('status') not in (
                'ok', 'revisar', 'fallido', 'no_extraido'):
            raise ValueError('Inventario de unidades inválido.')
        member, page, name = unit.get('member'), unit.get('page'), unit.get('path')
        if ('member' in unit and not _text(member)) or ('page' in unit and (type(page) is not int or page < 1)):
            raise ValueError('Ubicación de unidad inválida.')
        if (owner, member, page) in coordinates:
            raise ValueError('Ubicación de unidad duplicada.')
        coordinates.add((owner, member, page))
        seen.add(owner)
        if name is not None:
            original = files[owner]['path']
            if not original or not isinstance(name, str) or not (name == original or (
                    member and re.fullmatch(rf'originales/{owner}-miembros/m\d{{4,}}\.[a-z0-9]+', name))):
                raise ValueError('Ruta de unidad inválida.')
            _file(root, name)
            if member and _file(root, name).stat().st_size != unit.get('member_size'):
                raise ValueError('Tamaño de miembro inesperado.')
            paths.append(name)
        if unit['status'] == 'ok' and (not name or unit.get('method') not in ('texto', 'ocr', 'capa_pdf')):
            raise ValueError('Unidad sin ruta o método de extracción.')
    if seen != files.keys() or manifest.get('needs_attention') is not any(
            unit['status'] != 'ok' for unit in units.values()):
        raise ValueError('Inventario incompleto o inconsistente.')
    return manifest, dict.fromkeys(paths)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _index(rows, pattern):
    result = {}
    if not isinstance(rows, list) or not rows:
        raise ValueError('Inventario vacío o inválido.')
    for row in rows:
        key = row.get('id') if isinstance(row, dict) else None
        if not isinstance(key, str) or not re.fullmatch(pattern, key) or key in result:
            raise ValueError('Identificador de inventario inválido o repetido.')
        result[key] = row
    return result


def _checkpoint(job, entry, stage):
    record = entry.get(stage)
    if not record:
        return None
    try:
        folder = record['folder']
        if not re.fullmatch(r'[0-9a-f]{32}', folder):
            return None
        root = job / 'artifacts' / folder
        hashes = record['hashes']
        if not hashes or not all(_hash(_file(root, k)) == v for k, v in hashes.items()):
            return None
        return root, record
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def _next(job, entry):
    prepared = _checkpoint(job, entry, 'prepare')
    if not prepared or prepared[1]['missing_original']:
        return 'prepare'
    return next((stage for stage in STAGES[1:] if not _checkpoint(job, entry, stage)), 'done')


def _commit(job, data, module, stage, root, names, **extra):
    entry = data['checkpoints'].setdefault(str(module), {})
    for later in STAGES[STAGES.index(stage):]:
        entry.pop(later, None)
    entry[stage] = {'folder': root.name, 'hashes': {name: _hash(_file(root, name)) for name in names}, **extra}
    local_state.save_state(job / STATE, data)


@contextmanager
def _new_artifacts(job):
    root = job / 'artifacts' / uuid4().hex
    root.mkdir(parents=True)
    try:
        yield root
    except Exception:
        rmtree(root, ignore_errors=True)
        raise


def import_prep(job, module, package):
    job, package = _job(job), Path(package).resolve()
    with local_state.sync_lock(job / STATE):
        data = _load(job)
        if _next(job, _row(data, module)) != 'prepare':
            raise ValueError('El módulo ya tiene preparación válida.')
        _, names = _manifest(package, module)
        with _new_artifacts(job) as root:
            for name in names:
                dest = root / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                copyfile(_file(package, name), dest)
            manifest, snapshot_names = _manifest(root, module)
            if names.keys() != snapshot_names.keys():
                raise ValueError('El paquete cambió durante la importación.')
            _commit(job, data, module, 'prepare', root, names, needs_attention=manifest['needs_attention'],
                    missing_original=any(not f.get('path') for f in manifest['files']))


def _handoff(job, data, module):
    entry = _row(data, module)
    stage = _next(job, entry)
    result = {'module_id': module, 'stage': stage}
    if stage in ('prepare', 'done'):
        return result
    index = STAGES.index(stage)
    previous, _ = _checkpoint(job, entry, STAGES[index - 1])
    result['token'] = sha256(f'{module}:{stage}:{previous.name}'.encode()).hexdigest()
    if stage in ('draft', 'review'):
        root, prep = _checkpoint(job, entry, 'prepare')
        names = (*SHARED, *(k for k in prep['hashes'] if k.startswith('originales/')))
        names += (VISUAL, *PROMPTS[:2]) if stage == 'draft' else PROMPTS[2:]
        files = {name: root / name for name in names}
        if stage == 'review':
            files.update({name: previous / name for name in OUTPUTS['draft'][1:]})
            result['instructions'] = ('Sesión nueva, sin historial de A. Las fichas solo localizan evidencia. '
                                      'Cotejar visuales informativos y extracción dudosa en el original. '
                                      'Usar IDs exactos de units (F001-U001, etc.) en coverage.')
        else:
            result['instructions'] = ('Sesión nueva exclusiva de esta entrada. Completar fichas en un archivo '
                                      'distinto; no editar la plantilla ni los insumos congelados.')
        result.update(role='A' if stage == 'draft' else 'B', files=files,
                      needs_attention=prep['needs_attention'],
                      notebooklm='opcional: solo figura difícil del cuaderno inequívoco' if stage == 'draft' else 'no')
    else:
        review, _ = _checkpoint(job, entry, 'review')
        result['files'] = {'revision.json': review / 'revision.json'}
        result['instructions'] = ('Aprobación y verificación externas al publicador de esta cola: '
                                  'la cola no escribe ni relee en remoto.')
    return result


def handoff(job, module):
    job = _job(job)
    return _handoff(job, _load(job), module)


def _load_object(path):
    def unique(pairs):
        obj = dict(pairs)
        if len(pairs) != len(obj):
            raise ValueError('JSON contiene claves repetidas.')
        return obj

    data = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError('El artefacto debe ser un objeto JSON.')
    return data


def _validate_output(stage, root, current):
    data = _load_object(root / OUTPUTS[stage][0])
    if stage == 'draft':
        if (not isinstance(data.get('topics'), list) or not data['topics']
                or not all(isinstance(topic, dict) and topic for topic in data['topics'])
                or not isinstance(data.get('unresolved'), list)):
            raise ValueError('El índice debe contener temas y una lista unresolved.')
        cards = (root / 'fichas-visuales.md').read_text(encoding='utf-8-sig').strip()
        if not cards or cards == current['files'][VISUAL].read_text(encoding='utf-8-sig').strip():
            raise ValueError('Completa las fichas visuales o indica que no aplican.')
        draft = _load_object(root / 'borrador.json')
        if set(draft) != {'topics'}:
            raise ValueError('Entrega solo topics, sin historial ni contexto separado de A.')
        validate_review({'topics': draft.get('topics'), 'coverage': {}, 'unresolved': []}, [])
        for node in draft['topics']:
            if set(node) != {'title', 'brief', 'explanation', 'subtopics'} or any(
                    set(child) != {'title', 'brief', 'explanation'} for child in node['subtopics']):
                raise ValueError('El borrador contiene campos fuera del contrato de temas.')
    elif stage == 'review':
        manifest = _load_object(current['files']['manifiesto.json'])
        units = [unit['id'] for unit in manifest['units']]
        validate_review(data, units)
    elif stage == 'publication':
        if (type(data.get('occurrences')) is not int or data['occurrences'] != 1
                or data.get('prior_content_preserved') is not True
                or not all(_text(data.get(key)) for key in ('document_id', 'tab_id', 'verified_by', 'evidence'))):
            raise ValueError('Falta evidencia de relectura del documento y pestaña exactos, sin duplicación ni pérdida.')


def _record(job, module, stage, token, paths):
    job = _job(job)
    with local_state.sync_lock(job / STATE):
        data = _load(job)
        current = _handoff(job, data, module)
        if stage not in OUTPUTS or stage != current['stage'] or current['token'] != token:
            raise ValueError('Etapa o token no coincide con la entrega pendiente de este módulo.')
        names = OUTPUTS[stage]
        with _new_artifacts(job) as root:
            if stage == 'approval':
                local_state.save_state(root / names[0], {'module_id': module, 'approved': True,
                                                         'review_sha256': _hash(current['files']['revision.json'])})
            else:
                if len(paths) != len(names):
                    raise ValueError(f'Entrega exactamente estos artefactos, en orden: {", ".join(names)}.')
                for name, path in zip(names, paths):
                    path = Path(path)
                    if not path.is_file() or path.stat().st_size > 8 * 1024**2:
                        raise ValueError('El artefacto debe ser un archivo existente de hasta 8 MiB.')
                    copyfile(path, root / name)
                _validate_output(stage, root, current)
                if stage == 'review' and (root / names[0]).read_bytes() == current['files']['borrador.json'].read_bytes():
                    raise ValueError('El borrador no es una revisión independiente.')
            _commit(job, data, module, stage, root, names)


def record(job, module, stage, token, paths):
    if stage not in ('draft', 'review', 'publication'):
        raise ValueError('Etapa no registrable con este comando.')
    _record(job, module, stage, token, paths)


def approve(job, module, token):
    _record(job, module, 'approval', token, ())


def _job_arg(value):
    path = Path(value)
    if path.is_absolute():
        return path
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', value):
        raise ValueError('Indica un nombre para la cola o una ruta absoluta local.')
    return Path(os.getenv('LOCALAPPDATA') or gettempdir()) / 'hermes_IA_sistema_estudios' / 'estudio' / 'colas' / value


def main(argv=None):
    parser = argparse.ArgumentParser(description='Cola manual local de Sistemas Operativos. Sin red ni disparadores.')
    parser.add_argument('--job', required=True, help='Nombre local de la cola o ruta absoluta fuera de OneDrive.')
    commands = parser.add_subparsers(dest='command', required=True)
    create_cmd = commands.add_parser('create', help='Fijar una selección explícita de IDs de módulo.')
    create_cmd.add_argument('--curso', required=True, choices=[COURSE])
    create_cmd.add_argument('--modulo', required=True, type=int, action='append')
    commands.add_parser('resume', aliases=['status'], help='Inspeccionar y validar el siguiente paso de cada módulo.')
    for command in ('import-prep', 'handoff', 'record', 'approve'):
        sub = commands.add_parser(command)
        sub.add_argument('--modulo', required=True, type=int)
        if command == 'import-prep':
            sub.add_argument('--paquete', required=True, type=Path)
        if command in ('record', 'approve'):
            sub.add_argument('--token', required=True, help='Token local de la entrega pendiente.')
        if command == 'record':
            sub.add_argument('--etapa', required=True, choices=['draft', 'review', 'publication'])
            sub.add_argument('--archivo', required=True, type=Path, action='append',
                             help='Draft: índice, fichas y borrador; review/publication: un JSON.')
    args = parser.parse_args(argv)
    try:
        job = _job_arg(args.job)
        if args.command == 'create':
            create(job, args.curso, args.modulo)
        elif args.command == 'import-prep':
            import_prep(job, args.modulo, args.paquete)
        elif args.command == 'record':
            record(job, args.modulo, args.etapa, args.token, args.archivo)
        elif args.command == 'approve':
            approve(job, args.modulo, args.token)
        result = handoff(job, args.modulo) if args.command == 'handoff' else status(job)
        print(json.dumps(result, default=str, indent=2))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f'{exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
