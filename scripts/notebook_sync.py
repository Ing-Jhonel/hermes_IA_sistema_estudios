"""Importación no interactiva de material publicado de Moodle a NotebookLM."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __package__:
    from .local_state import read_state, save_state, sync_lock, StateBusy
    from . import archive_sources as archives
else:
    from local_state import read_state, save_state, sync_lock, StateBusy
    import archive_sources as archives
CODE = {'.c', '.h', '.cpp', '.java', '.py', '.js', '.sql', '.sh', '.ps1', '.json', '.xml', '.html', '.css', '.ipynb', '.r', '.m', '.cs', '.ts', '.yaml', '.yml'}
MAX_BYTES = 200 * 1024 * 1024


def version_key(course, url, item):
    canonical = [course, url, item.get('contenthash'), item.get('timemodified'), item.get('filesize')]
    return hashlib.sha256(json.dumps(canonical).encode()).hexdigest()


def source_name(name, key):
    path = Path(name)
    return f'{path.stem[:115]} [Moodle {key[:16]}]{path.suffix}'


def notebook_id(titles, title):
    ids = titles.get(title, set())
    if len(ids) > 1:
        raise ValueError('Varios cuadernos propios con el nombre exacto del curso.')
    return next(iter(ids), None)


def match_source(sources, notebook, sid, title):
    prefix = f'notebooks/{notebook}/sources/'
    found = [s for s in sources if str(s.get('name', '')).startswith(prefix) and
             (s.get('name') == prefix + sid if sid else s.get('displayName') == title)]
    if len(found) > 1:
        raise ValueError('Hay más de una fuente con el identificador de recuperación.')
    return found[0] if found else None


def sources_of(n, session, nid):
    out, pages, params = [], set(), {}
    while True:
        page = n.solicitud(session, 'GET', f'/v1/notebooks/{nid}/sources', params=params)
        out.extend(page.get('sources') or [])
        cursor = page.get('nextPageToken')
        if not cursor:
            return out
        if cursor in pages:
            raise ValueError('NotebookLM repitió una página de fuentes.')
        pages.add(cursor)
        params = {'pageToken': cursor}


def inventory(m, token, courses, report):
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {c['id']: pool.submit(m._material_get_sections, token, c['id']) for c in courses}
        assignments = pool.submit(m._aula_get_assignments, token, courses)
        sections = {cid: job.result() for cid, job in jobs.items()}
        tasks, error, warnings = assignments.result()
    if error or warnings:
        report['errores'].append({'error': error or f'{warnings} advertencias al consultar adjuntos.'})
    for course in courses:
        cid = course['id']
        course_sections, error = sections[cid]
        if error:
            report['errores'].append({'curso': course['fullname'], 'error': error})
            if 'HTTP 429' in error:
                raise m.MoodleError('Moodle limitó la consulta (HTTP 429); sincronización aplazada.')
            continue
        files = {}
        for _, _, item in m._archivos_del_curso(course_sections, tasks.get(m.positive_id(cid), {})):
            url = m._url_de_descarga(item)
            name = str(item.get('filename') or '')
            if url and name and name != '.':
                files[version_key(cid, url, item)] = (url, name, item)
            elif name and name != '.':
                report['errores'].append({'curso': course['fullname'], 'archivo': name, 'error': 'URL de descarga no admitida.'})
        yield course, files


def import_archive(m, n, local, moodle, token, session, nid, title, titles, remote,
                   key, url, name, item, state, state_file, report, counts, dry):
    archive_report = {'curso': title, 'archivo': name, 'fuentes': [], 'omitidos': []}
    report['comprimidos'].append(archive_report)
    cached = state.get(key) or {}
    plan = cached.get('miembros') if cached.get('cuaderno') == nid else None
    if isinstance(plan, list):
        found = [match_source(remote, nid, None, row['nombre_fuente']) for row in plan] if nid else []
        if len(found) == len(plan) and all(f and f.get('state') in ('ACTIVE', 'PROCESSING') for f in found):
            archive_report['fuentes'] = [row | {'estado': f['state']} for row, f in zip(plan, found)]
            archive_report['omitidos'] = cached.get('omitidos', [])
            counts['comprimidos_revisados'] += 1
            return nid, remote
    if isinstance(plan, list) and nid and len(remote) >= int(os.getenv('STUDIES_NOTEBOOK_SOURCE_LIMIT', '50')):
        archive_report['fuentes'] = [row | {'estado': f.get('state') if f else 'PENDIENTE_CAPACIDAD'} for row, f in zip(plan, found)]
        archive_report['omitidos'] = cached.get('omitidos', [])
        archive_report['estado'] = 'pendiente_por_capacidad'
        counts['comprimidos_pendientes_por_capacidad'] += 1
        return nid, remote
    if dry:
        archive_report['estado'] = 'por_revisar'
        return nid, remote
    with TemporaryDirectory(prefix='comprimido-', dir=local) as d:
        root = Path(d)
        src = root / ('paquete' + Path(name).suffix.lower())
        m._descargar_archivo(moodle, token, url, item, src, root)
        with archives.prepare(src, name, key, root, n) as (sources, skipped):
            archive_report['omitidos'] = skipped
            if sources and not nid:
                nid = n.id_cuaderno(n.solicitud(session, 'POST', '/v1/notebooks', json={'displayName': title}).get('name'))
                confirmed = n.solicitud(session, 'GET', f'/v1/notebooks/{nid}')
                if confirmed.get('displayName') != title or n.id_cuaderno(confirmed.get('name')) != nid:
                    raise ValueError('NotebookLM no confirmó el cuaderno del curso.')
                titles.setdefault(title, set()).add(nid)
            plan = [{'miembro': member, 'nombre_fuente': path.name} for member, path, _ in sources]
            state[key] = {'cuaderno': nid, 'miembros': plan, 'omitidos': skipped}
            save_state(state_file, state)
            waiting = set()
            if sources:
                remote = sources_of(n, session, nid)
            slots = max(0, int(os.getenv('STUDIES_NOTEBOOK_SOURCE_LIMIT', '50')) - len(remote))
            for member, path, mime in sources:
                existing = match_source(remote, nid, None, path.name)
                if existing is None and slots:
                    n.subir(session, nid, path, mime)
                    slots -= 1
                elif existing is None:
                    waiting.add(path.name)
                elif existing is not None and existing.get('state') not in ('ACTIVE', 'PROCESSING'):
                    archive_report['omitidos'].append({'miembro': member, 'motivo': 'NotebookLM rechazó la fuente existente; no se duplica.'})
            if sources:
                remote = sources_of(n, session, nid)
            for row in plan:
                found = match_source(remote, nid, None, row['nombre_fuente'])
                archive_report['fuentes'].append(row | {'estado': found.get('state') if found else ('PENDIENTE_CAPACIDAD' if row['nombre_fuente'] in waiting else 'SIN_CONFIRMAR')})
            if waiting:
                archive_report['estado'] = 'pendiente_por_capacidad'
                counts['comprimidos_pendientes_por_capacidad'] += 1
            if any(row['estado'] not in ('ACTIVE', 'PROCESSING', 'PENDIENTE_CAPACIDAD') for row in archive_report['fuentes']):
                report['errores'].append({'curso': title, 'archivo': name, 'error': 'Hay fuentes del comprimido sin confirmación activa.'})
            counts['comprimidos_revisados'] += 1
    return nid, remote


def sync(m, n, local, selection='', dry=False):
    report = dict(cursos={}, errores=[], incompatibles=[], comprimidos=[], pendientes_por_capacidad=[])
    local.mkdir(parents=True, exist_ok=True)
    state_file = local / 'fuentes.json'
    with sync_lock(state_file):
        state = read_state(state_file)
        token = m.load_token()
        all_courses = [c for c in m._material_get_courses(token) if c.get('visible') not in (False, 0, '0')]
        courses, error = m.select_courses(all_courses, selection)
        if error:
            return report | {'errores': [error]}
        titles_count = Counter(m._material_text(c.get('fullname') or '') for c in all_courses)
        with closing(n.abrir_sesion()) as session, m.requests.Session() as moodle:
            titles = n.listar_cuadernos(session)
            for course, files in inventory(m, token, courses, report):
                title = m._material_text(course.get('fullname') or '')
                label = title or f"Curso {course['id']}"
                counts = Counter(publicados=len(files))
                report['cursos'][label] = dict(counts)
                if not files:
                    continue
                try:
                    if not title or titles_count[title] > 1:
                        raise ValueError('Cursos con título idéntico o título vacío; no se elige un destino automáticamente.')
                    nid = notebook_id(titles, title)
                    remote = sources_of(n, session, nid) if nid else []
                except (ValueError, n.ErrorSubida) as exc:
                    report['errores'].append({'curso': label, 'error': str(exc)})
                    if '429' in str(exc):
                        break
                    continue
                stop = False
                pending_verify = {}
                for key, (url, name, item) in files.items():
                    try:
                        filename = m._nombre_local(name)
                        suffix = Path(filename).suffix.lower()
                        if suffix in archives.ARCHIVES and int(item.get('filesize') or 0) <= MAX_BYTES:
                            nid, remote = import_archive(m, n, local, moodle, token, session, nid, title, titles,
                                                         remote, key, url, name, item, state, state_file,
                                                         report, counts, dry)
                            continue
                        code = suffix in CODE
                        mime = 'text/markdown' if code else n.tipo_archivo(Path(filename))
                        if not mime or int(item.get('filesize') or 0) > MAX_BYTES:
                            counts['incompatibles'] += 1
                            report['incompatibles'].append({'curso': label, 'archivo': name})
                            continue
                        work_name = source_name(filename, key)
                        uploaded_name = str(Path(work_name).with_suffix('.md')) if code or suffix in n.FORMATOS_EXCEL else work_name
                        found = None
                        if nid:
                            saved = state.get(key) or {}
                            if saved.get('cuaderno') == nid:
                                found = match_source(remote, nid, saved.get('fuente'), uploaded_name)
                            found = found or match_source(remote, nid, None, uploaded_name)
                        if found:
                            counts['activas' if found.get('state') == 'ACTIVE' else 'en_proceso' if found.get('state') == 'PROCESSING' else 'rechazadas'] += 1
                            if found.get('state') not in ('ACTIVE', 'PROCESSING'):
                                report['errores'].append({'curso': label, 'archivo': name, 'error': f"Fuente existente con estado {found.get('state')!r}."})
                            value = {'cuaderno': nid, 'fuente': found['name'].rsplit('/', 1)[-1]}
                            if not dry and state.get(key) != value:
                                state[key] = value
                                save_state(state_file, state)
                            continue
                        if nid and len({x.get('name', '').rsplit('/', 1)[-1] for x in remote} | pending_verify.keys()) >= int(os.getenv('STUDIES_NOTEBOOK_SOURCE_LIMIT', '50')):
                            counts['pendientes_por_capacidad'] += 1
                            report['pendientes_por_capacidad'].append({'curso': label, 'archivo': name})
                            continue
                        if dry:
                            counts['por_subir'] += 1
                            continue
                        with TemporaryDirectory(prefix='archivo-', dir=local) as tmp:
                            root = Path(tmp)
                            target = root / work_name
                            m._descargar_archivo(moodle, token, url, item, target, root)
                            if code:
                                text = target.read_text(encoding='utf-8-sig')
                                target = target.with_suffix('.md')
                                target.write_text(f'# {name}\n\n' + '\n'.join('    ' + x for x in text.splitlines()), encoding='utf-8')
                            with n.preparar_archivo(target) as ready:
                                if not 0 < ready.stat().st_size <= MAX_BYTES:
                                    raise ValueError('Fuente vacía o demasiado grande.')
                                if not nid:
                                    nid = n.id_cuaderno(n.solicitud(session, 'POST', '/v1/notebooks', json={'displayName': title}).get('name'))
                                    confirmed = n.solicitud(session, 'GET', f'/v1/notebooks/{nid}')
                                    if confirmed.get('displayName') != title or n.id_cuaderno(confirmed.get('name')) != nid:
                                        raise ValueError('NotebookLM no confirmó el nombre exacto del cuaderno.')
                                    titles.setdefault(title, set()).add(nid)
                                sid, _ = n.subir(session, nid, ready, mime)
                        pending_verify[sid] = (key, name)
                    except (ValueError, OSError, m.MoodleError, n.ErrorSubida) as exc:
                        report['errores'].append({'curso': label, 'archivo': name, 'error': str(exc) if not isinstance(exc, OSError) else 'No se pudo procesar el archivo local.'})
                        if any(s in str(exc) for s in ('429', 'HTTP 401', 'HTTP 403', 'HTTP 400', 'HTTP 409', 'HTTP 412', 'HTTP 503')):
                            stop = True
                            break
                if pending_verify:
                    try:
                        checked = sources_of(n, session, nid)
                        for sid, (key, name) in pending_verify.items():
                            found = match_source(checked, nid, sid, '')
                            if not found or found.get('state') not in ('ACTIVE', 'PROCESSING'):
                                report['errores'].append({'curso': label, 'archivo': name, 'error': 'La fuente no consta activa o en procesamiento al verificar.'})
                                continue
                            counts['subidas_verificadas'] += 1
                            counts['activas' if found['state'] == 'ACTIVE' else 'en_proceso'] += 1
                            state[key] = {'cuaderno': nid, 'fuente': sid}
                            save_state(state_file, state)
                    except (ValueError, OSError, n.ErrorSubida) as exc:
                        report['errores'].append({'curso': label, 'error': f'Fallo verificando fuentes: {str(exc) if not isinstance(exc, OSError) else "estado local no guardado"}'})
                report['cursos'][label] = dict(counts)
                if stop:
                    break
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--curso', default='')
    parser.add_argument('--simular', action='store_true')
    args = parser.parse_args()
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8')
    if __package__:
        from . import notebook_client as n, moodle_client as m
    else:
        import notebook_client as n
        import moodle_client as m
    local = Path(os.environ['LOCALAPPDATA']) / 'hermes_IA_sistema_estudios' / 'notebooklm'
    try:
        result = sync(m, n, local, args.curso, args.simular)
    except StateBusy as exc:
        if sys.stdout is not None:
            print(str(exc))
        return 1
    except (m.MoodleError, n.ErrorSubida, ValueError, OSError) as exc:
        result = {'errores': [str(exc) if not isinstance(exc, OSError) else 'No se pudo usar el estado local.']}
    result['consulta_utc'] = datetime.now(timezone.utc).isoformat()
    result['simulacion'] = args.simular
    result['ok'] = not result['errores']
    if not args.simular:
        save_state(local / 'ultima-ejecucion.json', result)
    print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
