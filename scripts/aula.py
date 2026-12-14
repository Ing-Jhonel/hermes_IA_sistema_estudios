"""Consulta de solo lectura; la IA no interviene en el filtrado ni el formato."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config' / 'aula-formato.json'
PERU = timezone(timedelta(hours=-5))
DEFAULT = dict(periodo='2026-II', portada='AULA VIRTUAL {periodo}',
               curso='▶️ {nombre_corto}', seccion='{nombre}',
               alias_secciones={'Bienvenido al Aula Virtual UNJBG {periodo}': 'Bienvenida',
                                'UNIDAD I': 'Unidad I', 'UNIDAD II': 'Unidad II'},
               separador_seccion='\n', linea='- {icono} [{titulo}]({url})',
               sin_enlace='- {icono} {titulo}',
               entregadas='🟢', pendientes='🔴', desconocidas='⚪️', recurso='💾',
               carpeta='📁', archivo='-', linea_archivo='  {icono} [{titulo}]({url})',
               archivo_sin_enlace='  {icono} {titulo}', carpeta_vacia_en_linea=': carpeta vacía.',
               carpeta_sin_datos='  - Contenido no disponible.',
               sin_resultados='No se encontraron resultados con esos filtros.',
               aviso_parcial='⚠️ Consulta parcial: Moodle no devolvió todos los datos.')
MATERIAL = {'resource', 'folder', 'page', 'book', 'url', 'imscp'}
STATES = {'entregadas': True, 'pendientes': False, 'desconocidas': None}


def week(now=None, offset=0):
    now = datetime.now(PERU) if now is None else now.astimezone(PERU)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=now.weekday() - 7 * offset)
    return int(start.timestamp()), int((start + timedelta(days=7)).timestamp())


def date_range(fecha, desde, hasta, now):
    if fecha:
        if desde or hasta:
            raise ValueError('Usa --fecha o un rango, no ambos.')
        return week(now, {'esta-semana': 0, 'proxima-semana': 1, 'semana-pasada': -1}[fecha])
    def midnight(value):
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
            raise ValueError('Usa fechas en formato AAAA-MM-DD.')
        return datetime.fromisoformat(value).replace(tzinfo=PERU)
    start = int(midnight(desde).timestamp()) if desde else 0
    end = int((midnight(hasta) + timedelta(days=1)).timestamp()) if hasta else float('inf')
    if start >= end:
        raise ValueError('El inicio del rango debe ser anterior al fin.')
    return start, end


def visible(item):
    return item.get('uservisible') not in (False, 0, '0')


def material_lines(m, fmt, module, extension):
    kind = module['modname']
    url = m._material_module_url(module)
    contents = module.get('contents')
    files = []
    for item in contents if isinstance(contents, list) else []:
        if not isinstance(item, dict) or item.get('type') not in ('file', 'directory'):
            continue
        name = ' '.join(str(item.get('filename') or '').split())
        if not name or name == '.':
            continue
        path = ' '.join(str(item.get('filepath') or '').split()).strip('/')
        label = f'{path}/{name}' if path else name
        files.append((item, name, label))
    matched = [row for row in files if row[0]['type'] == 'file' and row[1].casefold().endswith('.' + extension)] if extension else files
    if extension and not matched:
        return []
    title = m._material_text(module.get('name') or '') or 'Material sin nombre'
    lines = [line(fmt, 'carpeta' if kind == 'folder' else 'recurso', title, url)]
    if kind == 'folder':
        seen = set()
        for item, _, label in matched:
            key = (item['type'], label)
            if key in seen:
                continue
            seen.add(key)
            is_file = item['type'] == 'file'
            lines.append(line(fmt, 'archivo', label if is_file else f"{fmt['carpeta']} {label}",
                              m._material_file_url(item, url) if is_file else url))
        if not seen:
            total = (module.get('contentsinfo') or {}).get('filescount')
            empty = isinstance(contents, list) and total in (0, '0')
            if empty:
                lines[0] += fmt['carpeta_vacia_en_linea']
            else:
                lines.append(fmt['carpeta_sin_datos'])
    return lines


def line(fmt, icon, title, url):
    # Escapa marcas de Telegram en nombres, no en el texto de la plantilla.
    label = re.sub(r'([\\`*_\[\]~|])', r'\\\1', str(title))
    key = 'linea' if url else 'sin_enlace'
    if icon == 'archivo':
        file_key = 'linea_archivo' if url else 'archivo_sin_enlace'
        if file_key in fmt:
            key = file_key
    return fmt[key].format(icono=fmt[icon], titulo=label, url=url)


def query(m, fmt, *, vista='todo', curso='', periodo=None, estado='todas', extension='', fecha='', desde='', hasta='', now=None):
    tasks_on, materials_on = vista != 'materiales', vista != 'tareas'
    extension = extension.strip().lower().lstrip('.')
    if extension and not re.fullmatch(r'[a-z0-9]{1,16}', extension):
        raise ValueError('La extensión debe ser una sola, por ejemplo pdf.')
    if not materials_on and extension or not tasks_on and (fecha or desde or hasta or estado != 'todas'):
        raise ValueError('El filtro no corresponde con la vista solicitada.')
    dated = bool(fecha or desde or hasta)
    start, end = date_range(fecha, desde, hasta, now)
    periodo = fmt['periodo'] if periodo is None else periodo

    aliases = {key.replace('{periodo}', periodo): value for key, value in fmt.get('alias_secciones', {}).items()}
    token = m.load_token()
    eligible = [c for c in m._material_get_courses(token) if m._material_period_matches(c, periodo)]
    courses, error = m.select_courses(eligible, curso)
    if error:
        return error
    assignments, state, sections = {}, {}, {}
    partial = False
    if courses:
        with ThreadPoolExecutor(max_workers=m.WORKERS) as pool:
            section_jobs = {c['id']: pool.submit(m._material_get_sections, token, c['id']) for c in courses}
            if tasks_on:
                job = pool.submit(m._aula_get_assignments, token, courses)
            sections = {cid: future.result() for cid, future in section_jobs.items()}
            partial = any(error for _, error in sections.values())
            if tasks_on:
                assignments, assignment_error, warnings = job.result()
                partial = partial or bool(assignment_error or warnings)
                if assignment_error and vista == 'tareas' and all(error for _, error in sections.values()):
                    return {'ok': False, 'error': 'No se pudieron consultar las tareas en Moodle.'}
                jobs = {}
                for c in courses:
                    cid = c['id']
                    course_tasks = dict(assignments.get(m.positive_id(cid), {}))
                    assignments[m.positive_id(cid)] = course_tasks
                    for sec in sections[cid][0]:
                        for module in sec.get('modules', []):
                            if module.get('modname') == 'assign' and (not visible(sec) or not visible(module)):
                                course_tasks.pop(m.positive_id(module.get('instance')), None)
                    for aid, task in course_tasks.items():
                        if in_range(task, dated, start, end):
                            jobs[aid] = pool.submit(m.get_state, token, task)
                state = {aid: future.result()[0] for aid, future in jobs.items()}
                partial = partial or any(value is None for value in state.values())

    def task_line(task, module):
        nonlocal partial
        if not in_range(task, dated, start, end):
            return []
        delivered = state.get(m.positive_id(task.get('id')))
        if delivered is None:
            partial = True
        if estado != 'todas' and delivered is not STATES[estado]:
            return []
        icon = 'desconocidas' if delivered is None else 'entregadas' if delivered else 'pendientes'
        name = m._material_text(task.get('name') or module.get('name', '')) or 'Tarea sin nombre'
        cmid = m.positive_id(module.get('id')) or m.positive_id(task.get('cmid'))
        return [line(fmt, icon, name, f'{m.SITE_URL}/mod/assign/view.php?id={cmid}' if cmid else '')]

    blocks = []
    if fmt['portada']:
        blocks.append(fmt['portada'].format(periodo=periodo).rstrip())
    separator = fmt.get('separador_seccion', '\n')
    count = 0
    for c in courses:
        cid = c['id']
        remaining = dict(assignments.get(m.positive_id(cid), {}))
        parts = []
        seen = set()
        for section in sections[cid][0]:
            if not visible(section):
                continue
            rows = []
            for mod in section.get('modules', []):
                mid = m.positive_id(mod.get('id'))
                if not visible(mod) or mid in seen:
                    continue
                if mid:
                    seen.add(mid)
                kind = mod.get('modname')
                if kind == 'assign' and tasks_on:
                    aid = m.positive_id(mod.get('instance'))
                    rows.extend(task_line(remaining.pop(aid, {'id': aid}), mod))
                elif kind in MATERIAL and materials_on:
                    rows.extend(material_lines(m, fmt, mod, extension))
                    if not extension and kind == 'folder' and rows[-1] == fmt['carpeta_sin_datos']:
                        partial = True
            if rows:
                title = m._material_text(section.get('name') or '') or 'Sección no disponible'
                parts.append(fmt['seccion'].format(nombre=aliases.get(title, title))
                             + separator + '\n'.join(rows))
        if tasks_on:
            extra = [row for task in remaining.values() for row in task_line(task, {})]
            if extra:
                parts.append(fmt['seccion'].format(nombre='Sección no disponible') + separator + '\n'.join(extra))
        if parts:
            count += 1
            name = m._material_text(c.get('fullname') or '') or 'Curso sin nombre'
            short = name
            if '{nombre_corto}' in fmt['curso']:
                short = re.sub(r'^\d{2}-(?:II|I)\s+ESIS\s+', '', name, flags=re.I)
                short = re.sub(r'\s*-\s*([A-Z]\s+F\d+)\s*$', r' — \1', short, flags=re.I)
            blocks.append('\n\n'.join([fmt['curso'].format(nombre=name, nombre_corto=short), *parts]))
    if not count:
        blocks.append(fmt['sin_resultados'])
    if partial:
        blocks.append(fmt['aviso_parcial'])
    return {'ok': True, 'reporte': '\n\n'.join(blocks), 'parcial': partial}


def in_range(task, dated, start, end):
    if not dated:
        return True
    try:
        due = int(task.get('duedate') or 0)
    except (TypeError, ValueError):
        return False
    return due > 0 and start <= due < end


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vista', choices=('tareas', 'materiales', 'todo'), default='todo')
    parser.add_argument('--curso', default='')
    parser.add_argument('--periodo', help='AAAA-I / AAAA-II, o vacío para todos')
    parser.add_argument('--estado', choices=('todas', *STATES), default='todas')
    parser.add_argument('--extension', default='')
    parser.add_argument('--fecha', choices=('esta-semana', 'proxima-semana', 'semana-pasada'), default='')
    parser.add_argument('--desde', default='')
    parser.add_argument('--hasta', default='')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        fmt = DEFAULT | json.loads(CONFIG.read_text(encoding='utf-8-sig'))
        if __package__:
            from . import moodle_client as m
        else:
            import moodle_client as m
        try:
            result = query(m, fmt, **vars(args))
        except m.MoodleError as exc:
            result = {'ok': False, 'error': str(exc)}
        if result.get('ok'):
            print(result['reporte'])
            return 0
        print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
    except (OSError, ModuleNotFoundError):
        print('No se pudo abrir la configuración o el adaptador local de Moodle.')
    except (ValueError, KeyError, TypeError, AttributeError):
        print('No se pudo generar el reporte. Revisa los filtros, aula-formato.json o el esquema de Moodle.')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
