"""Study analysis pilot. No scheduler, no NotebookLM writes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / 'config' / 'prompts-estudio'


def select(rows, selected):
    if not selected or len(selected) != len(set(selected)):
        raise ValueError('Indica PDFs explícitos, sin repetir.')
    groups = {}
    for key in selected:
        matches = [row for row in rows if row[3] == key]
        if len(matches) != 1 or not matches[0][2].lower().endswith('.pdf'):
            raise ValueError('Cada selección debe identificar un único PDF de ese curso.')
        row = matches[0]
        groups.setdefault(row[0], []).append(row)
    return groups


def validate_review(result, ids):
    if not isinstance(result, dict) or result.get('unresolved') != []:
        raise ValueError('La revisión no certificó el cierre de las omisiones.')
    coverage = result.get('coverage')
    if not isinstance(coverage, dict) or set(coverage) != set(ids) or any(
        not isinstance(notes, list) or not notes or any(not isinstance(x, str) or not x.strip() for x in notes)
        for notes in coverage.values()
    ):
        raise ValueError('Faltan referencias verificadas de uno o varios archivos.')

    def valid(node):
        return isinstance(node, dict) and all(isinstance(node.get(k), str) and node[k].strip()
                                              for k in ('title', 'brief', 'explanation'))

    topics = result.get('topics')
    if not isinstance(topics, list) or not topics or any(
        not valid(topic) or not isinstance(topic.get('subtopics'), list)
        or any(not valid(child) for child in topic['subtopics']) for topic in topics
    ):
        raise ValueError('El árbol revisado no alinea títulos, notas breves y explicaciones.')
    return topics


def analyze(agent, prompts, title, files, paths, context=''):
    if not files or len(files) != len(paths):
        raise ValueError('Manifiesto y archivos no coinciden.')
    manifest = [{'id': f'F{i}', 'name': f['name']} for i, f in enumerate(files, 1)]
    base = {'title': title, 'files': manifest}
    extraction = agent(prompts[0], base, paths)
    draft = agent(prompts[1], {**base, 'context': context, 'extraction': extraction}, paths)
    review = agent(prompts[2], {**base, 'context': context, 'draft': draft}, paths)
    return {'title': title, 'files': files, 'topics': validate_review(review, [f['id'] for f in manifest]),
            'coverage': review['coverage']}


def outline(artifact):
    lines = [f'=== "{artifact["title"]}" ===']
    for topic in artifact['topics']:
        lines.append(f'{topic["title"]}: {topic["brief"]}')
        lines.extend(f'- {child["title"]}: {child["brief"]}' for child in topic['subtopics'])
    return '\n'.join(lines) + '\n'


def catalog(m, token, course):
    matches = m.select_courses(m._material_get_courses(token), course)
    # select_courses returns (matches, error).
    courses, error = matches
    if error or len(courses) != 1:
        raise ValueError('Indica un único curso de Moodle: nombre exacto o ID.')
    chosen = courses[0]
    sections, error = m._material_get_sections(token, chosen['id'])
    task_map, task_error, warnings = m._aula_get_assignments(token, courses)
    if error or task_error or warnings:
        raise ValueError('Inventario parcial de Moodle; no se inicia el análisis.')
    rows = {}
    for _, module, item in m._archivos_del_curso(sections, task_map.get(chosen['id'], {})):
        url = m._url_de_descarga(item)
        mid = m.positive_id(module.get('id'))
        if not url or not mid:
            continue
        key = hashlib.sha256(f'{mid}\0{url}'.encode()).hexdigest()[:16]
        rows[key] = (mid, module['name'], item['filename'], key, url, item,
                     m._material_file_url(item, m._material_module_url(module)))
    return chosen, list(rows.values())


def main():
    from scripts import local_state, moodle_client as m
    parser = argparse.ArgumentParser(description='Piloto manual para un curso y PDFs explícitos.')
    parser.add_argument('--curso', required=True)
    parser.add_argument('--listar', action='store_true')
    parser.add_argument('--archivo', action='append', default=[], help='ID del PDF listado; repetir para varios.')
    parser.add_argument('--pdf-local', action='append', default=[], type=Path)
    parser.add_argument('--titulo')
    parser.add_argument('--contexto', type=Path, help='Extractos del cuaderno del curso, suministrados manualmente.')
    parser.add_argument('--ejecutar', action='store_true', help='Autoriza las llamadas al modelo del piloto.')
    args = parser.parse_args()
    if not args.curso.strip() or (args.pdf_local and (args.archivo or args.listar or not args.titulo)):
        parser.error('Elige un curso y una modalidad: Moodle o PDFs locales con título.')
    if not args.listar and not args.ejecutar:
        parser.error('No se llama al modelo sin --ejecutar.')
    try:
        state = Path(os.environ['LOCALAPPDATA']) / 'hermes_IA_sistema_estudios' / 'estudio'
        if args.pdf_local:
            if len(set(p.resolve() for p in args.pdf_local)) != len(args.pdf_local) or any(
                x.suffix.lower() != '.pdf' for x in args.pdf_local
            ):
                raise ValueError('El piloto solo admite PDFs explícitos distintos.')
            groups = {'local': [(x, {'name': x.name, 'url': ''}) for x in args.pdf_local]}
            course_name = args.curso
        else:
            token = m.load_token()
            course, rows = catalog(m, token, args.curso)
            course_name = course['fullname']
            if args.listar:
                print(json.dumps([{'id': row[3], 'actividad': row[1], 'pdf': row[2]} for row in rows
                                  if row[2].lower().endswith('.pdf')], ensure_ascii=False))
                return 0
            groups = select(rows, args.archivo)
        from scripts import study_model
        prompts = [path.read_text(encoding='utf-8-sig') for path in sorted(PROMPTS.glob('[0-9][0-9]-*.md'))]
        if len(prompts) != 3 or any(not p.strip() for p in prompts):
            raise ValueError('Se requieren los tres prompts no vacíos.')
        context = args.contexto.read_text(encoding='utf-8-sig') if args.contexto else ''
        if len(context) > 100000:
            raise ValueError('El extracto complementario supera el límite del piloto.')
        state.mkdir(parents=True, exist_ok=True)
        for group, rows in groups.items():
            with TemporaryDirectory(dir=state) as tmp:
                if group == 'local':
                    title = args.titulo
                    paths, files = map(list, zip(*rows))
                else:
                    title = rows[0][1]
                    paths, files = [], []
                    with m.requests.Session() as session:
                        for i, row in enumerate(rows, 1):
                            path = Path(tmp) / f'{i:02}.pdf'
                            m._descargar_archivo(session, token, row[4], row[5], path, Path(tmp))
                            paths.append(path)
                            files.append({'name': row[2], 'url': row[6]})
                identity = hashlib.sha256(json.dumps([course_name, group, title, files], ensure_ascii=False).encode())
                for path in paths:
                    identity.update(bytes.fromhex(hashlib.file_digest(open_pdf(path), 'sha256').hexdigest()))
                key = identity.hexdigest()
                output = state / f'{key}.json'
                with local_state.sync_lock(state / f'{key}.lock'):
                    if not output.exists():
                        review = analyze(study_model.run, prompts, title, files, paths, context)
                        review.update(key=key, course=course_name)
                        review['outline'] = outline(review)
                        local_state.save_state(output, review)
                print(str(output))
        return 0
    except (OSError, KeyError, ValueError, RuntimeError) as exc:
        parser.exit(1, f'{exc}\n')


def open_pdf(path):
    # Caller passes this into file_digest; load at most the pilot limit.
    import io
    with path.open('rb') as stream:
        data = stream.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024 or not data.startswith(b'%PDF-'):
        raise ValueError('PDF inválido o superior a 20 MiB.')
    return io.BytesIO(data)


if __name__ == '__main__':
    raise SystemExit(main())
