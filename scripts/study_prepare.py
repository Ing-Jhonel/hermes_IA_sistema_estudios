"""Prepare one study entry locally, without analysis or publication."""
import argparse
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import file_digest
from html import escape
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import gettempdir, TemporaryDirectory
from xml.etree.ElementTree import ParseError, fromstring
from zipfile import BadZipFile, ZipFile, ZipInfo

from scripts import archive_sources as archive
from scripts import local_state
from scripts.moodle_client import MoodleError
from scripts.study_pilot import PROMPTS

TEXT = archive.TEXT | {'.txt', '.md', '.rst', '.tsv', '.toml'}
OFFICE = {'.docx', '.pptx'}
SUPPORTED = TEXT | archive.IMAGES | {'.pdf'} | OFFICE
_W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
MAX_SOURCE = 200 * 1024**2
MAX_PAGES = 400


@dataclass(frozen=True)
class Input:
    name: str
    url: str = ''
    path: Path | None = None
    download_url: str = field(default='', repr=False)
    item: dict = field(default_factory=dict, repr=False)


def local_input(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError('Cada original local debe ser un archivo existente.')
    return Input(path.name, path=path.resolve())


def moodle_entry(client, token, course, module_id):
    courses, error = client.select_courses(client._material_get_courses(token), course)
    if error or len(courses) != 1:
        raise ValueError('Indica un único curso de Moodle: nombre o ID.')
    chosen = courses[0]
    sections, error = client._material_get_sections(token, chosen['id'])
    if error:
        raise ValueError('No se pudo verificar el inventario del curso.')
    modules = [m for s in sections if client._visible(s) for m in s.get('modules', [])
               if client._visible(m) and client.positive_id(m.get('id')) == module_id]
    if len(modules) != 1:
        raise ValueError('El ID no identifica una única entrada visible en el curso.')
    module = modules[0]
    items = list(client._files(module.get('contents'), None))
    if module.get('modname') == 'assign':
        tasks, error, warnings = client._aula_get_assignments(token, courses)
        task = tasks.get(chosen['id'], {}).get(client.positive_id(module.get('instance')))
        if error or warnings or task is None:
            raise ValueError('No se pudo verificar el inventario de adjuntos de la actividad.')
        for key in ('introfiles', 'introattachments', 'activityattachments'):
            items.extend(client._files(task.get(key), 'file'))
    inputs, seen = [], set()
    fallback = client._material_module_url(module)
    for item in items:
        url = client._url_de_descarga(item)
        if url and url in seen:
            continue
        if url:
            seen.add(url)
        inputs.append(Input(str(item['filename']), client._material_file_url(item, fallback),
                            download_url=url, item=item))
    if not inputs:
        raise ValueError('La entrada seleccionada no tiene archivos publicados identificables.')
    return chosen['fullname'], module['name'], inputs


def extension(name):
    ext = Path(name).suffix.lower()
    return ext if re.fullmatch(r'\.[a-z0-9]{1,12}', ext) else ''


def copy_local(src, dest):
    total = 0
    with src.open('rb') as inp, dest.open('xb') as out:
        while data := inp.read(65536):
            total += len(data)
            if total > MAX_SOURCE:
                raise ValueError('El original supera 200 MiB.')
            out.write(data)


def ocr_image(path):
    if os.name != 'nt':
        raise RuntimeError('OCR local requiere Windows PowerShell y WinRT.')
    exe = Path(os.getenv('SystemRoot', 'C:/Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    try:
        result = subprocess.run([str(exe), '-NoProfile', '-NonInteractive', '-File',
                                 str(Path(__file__).with_name('study_ocr.ps1')), str(path.resolve())],
                                capture_output=True, timeout=60, check=True)
        data = json.loads(result.stdout.decode('utf-8-sig'))
        return data['text'], data['language']
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        raise RuntimeError('No se pudo leer la imagen con WinRT OCR.') from None


def extracted(text, method, language=None):
    info = {'method': method, 'status': 'ok'}
    if language is not None:
        info['language'] = language
    if method != 'texto' and sum(c.isalnum() for c in text) < 20:
        info.update(status='revisar', reason='Extracción escasa o vacía; cotejar el original.')
    if '\ufffd' in text:
        info.update(status='revisar', reason='Caracteres de sustitución; cotejar el original.')
    return info, text


def issue(status, reason):
    return {'method': None, 'status': status, 'reason': reason}, ''


def pdf_pages(path, scratch):
    try:
        fitz = archive._module('fitz')
        with fitz.open(path) as doc:
            if doc.needs_pass or not 1 <= doc.page_count <= MAX_PAGES:
                raise ValueError('PDF protegido, vacío o superior al límite de páginas.')
            for index in range(doc.page_count):
                page_path = scratch / 'pagina.png'
                try:
                    page = doc.load_page(index)
                    text = page.get_text().strip()
                    if text and any(c.isalnum() for c in text):
                        info, text = extracted(text, 'capa_pdf')
                    else:
                        scale = min(2, 2400 / max(page.rect.width, page.rect.height, 1))
                        page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).save(page_path)
                        info, text = extracted(*_ocr_result(page_path))
                except Exception as exc:
                    info, text = issue('fallido', f'No se pudo extraer la página ({type(exc).__name__}).')
                finally:
                    page_path.unlink(missing_ok=True)
                yield {'page': index + 1, **info}, text
    except archive.ArchiveError as exc:
        yield issue('no_extraido', str(exc))
    except (OSError, ValueError, RuntimeError) as exc:
        yield issue('fallido', f'No se pudo abrir o inventariar el PDF ({type(exc).__name__}).')


def _ocr_result(path):
    text, language = ocr_image(path)
    return text, 'ocr', language


def _texto_w(parrafo):
    partes = []
    for nodo in parrafo.iter():
        if nodo.tag == _W + 't' and nodo.text:
            partes.append(nodo.text)
        elif nodo.tag == _W + 'tab':
            partes.append('\t')
        elif nodo.tag in (_W + 'br', _W + 'cr'):
            partes.append('\n')
    return ''.join(partes)


def docx_units(path):
    """Extrae párrafos y tablas de un .docx con la biblioteca estándar."""
    try:
        with ZipFile(path) as archivo:
            info = archivo.getinfo('word/document.xml')
            if info.file_size > 40 * 1024**2:
                raise ValueError('Documento demasiado grande.')
            raiz = fromstring(archivo.read(info))
    except (KeyError, BadZipFile, OSError, ValueError, ParseError) as exc:
        yield issue('no_extraido', f'No se pudo leer el documento ({type(exc).__name__}).')
        return
    cuerpo = raiz.find(_W + 'body')
    bloques = []
    for hijo in list(cuerpo) if cuerpo is not None else []:
        if hijo.tag == _W + 'p':
            texto = _texto_w(hijo).strip()
            if texto:
                bloques.append(texto)
        elif hijo.tag == _W + 'tbl':
            for fila in hijo.findall(_W + 'tr'):
                celdas = []
                for celda in fila.findall(_W + 'tc'):
                    texto = ' '.join(_texto_w(p).strip() for p in celda.findall(_W + 'p'))
                    celdas.append(' '.join(texto.split()))
                if any(celdas):
                    bloques.append(' | '.join(celdas))
    yield extracted('\n\n'.join(bloques), 'docx')


def pptx_units(path):
    """Extrae el texto de cada diapositiva de un .pptx con la biblioteca estándar."""
    try:
        with ZipFile(path) as archivo:
            nombres = sorted(
                (n for n in archivo.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)),
                key=lambda n: int(n[len('ppt/slides/slide'):-len('.xml')]))
            if not nombres:
                raise ValueError('Sin diapositivas.')
            for numero, nombre in enumerate(nombres, 1):
                info = archivo.getinfo(nombre)
                if info.file_size > 20 * 1024**2:
                    raise ValueError('Diapositiva demasiado grande.')
                raiz = fromstring(archivo.read(info))
                texto = '\n'.join(t.text.strip() for t in raiz.iter(_A + 't')
                                  if t.text and t.text.strip())
                meta, contenido = extracted(texto, 'pptx')
                yield {'page': numero, **meta}, contenido
    except (KeyError, BadZipFile, OSError, ValueError, ParseError) as exc:
        yield issue('no_extraido', f'No se pudo leer la presentación ({type(exc).__name__}).')


def read_units(path, scratch):
    ext = path.suffix
    if ext == '.pdf':
        yield from pdf_pages(path, scratch)
        return
    if ext == '.docx':
        yield from docx_units(path)
        return
    if ext == '.pptx':
        yield from pptx_units(path)
        return
    try:
        if ext in TEXT:
            yield extracted(archive._text(path), 'texto')
        elif ext in archive.IMAGES:
            if ext in {'.gif', '.tif', '.tiff', '.webp'}:
                from PIL import Image
                with Image.open(path) as image:
                    if image.n_frames != 1:
                        yield issue('no_extraido', 'Imagen con múltiples cuadros o páginas; revisar el original.')
                        return
            yield extracted(*_ocr_result(path))
        else:
            yield issue('no_extraido', 'Formato sin extractor local admitido.')
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        yield issue('fallido', f'No se pudo extraer el contenido ({type(exc).__name__}).')


def archive_units(path, member_dir, scratch):
    with ExitStack() as stack:
        try:
            reader, rows = archive._readers(path, stack)
            if not rows or len(rows) > archive.LIMIT_COUNT or any(size < 0 for _, size, _ in rows) or sum(
                    size for _, size, _ in rows) > archive.LIMIT_TOTAL:
                raise archive.ArchiveError('Comprimido vacío o fuera de los límites de expansión.')
            if len({n.casefold() for n, _, _ in rows}) != len(rows):
                raise archive.ArchiveError('Rutas internas duplicadas.')
            if any(isinstance(i, ZipInfo) and '\x00' in i.orig_filename for _, _, i in rows):
                raise archive.ArchiveError('Nombre interno no válido.')
        except Exception as exc:
            if not isinstance(exc, (BadZipFile, OSError, ValueError, RuntimeError)) and type(exc).__module__ != 'rarfile':
                raise
            yield None, {}, *issue('no_extraido', str(exc) if isinstance(exc, archive.ArchiveError)
                                   else f'Comprimido ilegible ({type(exc).__name__}).')
            return
        ordered = sorted(enumerate(rows, 1), key=lambda row: archive._natural(row[1][0]))
        member_dir.mkdir()
        for pos, (normalized, size, info) in ordered:
            name = info.orig_filename if isinstance(info, ZipInfo) else info.filename
            ext = extension(normalized)
            meta = {'member': name, 'archive_position': pos, 'member_size': size}
            if not 0 < size <= archive.LIMIT_MEMBER or ext not in SUPPORTED:
                yield None, meta, *issue('no_extraido', 'Formato interno o tamaño no admitido; se conserva el comprimido.')
                continue
            dest = member_dir / f'm{pos:04}{ext}'
            try:
                archive._copy(reader, info, dest, size)
            except Exception as exc:
                if not isinstance(exc, (BadZipFile, OSError, ValueError, RuntimeError, EOFError, NotImplementedError)) and type(exc).__module__ != 'rarfile':
                    raise
                dest.unlink(missing_ok=True)
                yield None, meta, *issue('fallido', f'No se pudo extraer el miembro ({type(exc).__name__}).')
                continue
            for unit, text in read_units(dest, scratch):
                yield dest, meta, unit, text


def prepare(out, course, title, inputs, *, fetch=None, module_id=None):
    if not inputs or not course.strip() or not title.strip():
        raise ValueError('Se requiere una entrada con curso, título y al menos un original.')
    prompts = {name: (PROMPTS / name).read_bytes() for name in
               ('01-extraer.md', '02-explicar.md', '03-revisar.md')}
    if not all(raw.decode('utf-8-sig').strip() for raw in prompts.values()):
        raise ValueError('Los tres prompts deben contener texto.')
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    originals = out / 'originales'
    originals.mkdir()
    (out / 'prompts').mkdir()
    for name, raw in prompts.items():
        (out / 'prompts' / name).write_bytes(raw)
    shared = ['manifiesto.json', 'originales/', '01-texto.md']
    manifest = {'version': 1, 'course': course, 'title': title, 'module_id': module_id,
                'files': [], 'units': [], 'handoff': {
                    'mode': 'manual',
                    'A': {'inputs': shared + ['02-fichas-visuales.md', 'prompts/01-extraer.md',
                                              'prompts/02-explicar.md'],
                          'outputs': ['indice', 'fichas_visuales', 'borrador'],
                          'notebooklm': 'opcional: solo figura difícil del cuaderno inequívoco; cotejar el original'},
                    'B': {'inputs': shared + ['prompts/03-revisar.md'], 'from_A': ['borrador', 'fichas_visuales'],
                          'outputs': ['revision_independiente'], 'notebooklm': 'no',
                          'original_check': 'visual informativo o extracción dudosa, escasa o ausente; manda el original',
                          'visual_cards': 'solo localización, no evidencia independiente'}}}
    with (out / '01-texto.md').open('w', encoding='utf-8') as extraction, \
            (out / '02-fichas-visuales.md').open('w', encoding='utf-8') as visual, \
            TemporaryDirectory(dir=out) as tmp:
        extraction.write('# Texto extraído localmente\n\nDatos sin revisar; no sustituyen los originales.\n')
        visual.write('# Fichas visuales de A (plantilla)\n\nCompletar desde el original. No son evidencia independiente para B.\n')
        for index, src in enumerate(inputs, 1):
            key = f'F{index:03}'
            ext = extension(src.name)
            dest = originals / f'{key}{ext if ext in SUPPORTED | archive.ARCHIVES else ".bin"}'
            file = {'id': key, 'name': src.name, 'url': src.url, 'path': None}
            manifest['files'].append(file)
            if src.path is not None or (fetch and src.download_url):
                try:
                    if src.path is not None:
                        copy_local(src.path, dest)
                    else:
                        fetch(src, dest, out)
                    with dest.open('rb') as stream:
                        checksum = file_digest(stream, 'sha256').hexdigest()
                    file.update(path=dest.relative_to(out).as_posix(), size=dest.stat().st_size, sha256=checksum)
                except (OSError, ValueError, RuntimeError, MoodleError):
                    dest.unlink(missing_ok=True)
            if not file['path']:
                info, text = issue('no_extraido', 'No se pudo copiar o descargar el original.')
                units = [(None, {}, info, text)]
            elif ext in archive.ARCHIVES:
                units = archive_units(dest, originals / f'{key}-miembros', Path(tmp))
            else:
                units = ((dest, {}, info, text) for info, text in read_units(dest, Path(tmp)))
            for number, (unit_path, meta, info, text) in enumerate(units, 1):
                unit_id = f'{key}-U{number:03}'
                path = unit_path.relative_to(out).as_posix() if unit_path else None
                manifest['units'].append({'id': unit_id, 'file_id': key, 'path': path, **meta, **info})
                label = src.name + (f' / {meta["member"]}' if meta else '')
                if 'page' in info:
                    label += f' / pág. {info["page"]}'
                heading = f'\n## {unit_id} — {escape(" ".join(label.split()))}\n\n'
                extraction.write(heading + f'Método: {info["method"] or "ninguno"}. Estado: {info["status"]}.\n\n')
                if 'reason' in info:
                    extraction.write(info['reason'] + '\n\n')
                for line in text.splitlines():
                    extraction.write('    ' + line + '\n')
                if 'page' in info or extension(meta.get('member', src.name)) in archive.IMAGES | {'.pdf'}:
                    visual.write(heading + f'Original local: {path or file["path"] or "no disponible"}.\n\n'
                                 '- Qué abrió A y ubicación exacta:\n- Observación (etiquetas, ejes, unidades, relaciones):\n'
                                 '- Interpretación didáctica:\n- Qué quedó sin verificar:\n')
    manifest['needs_attention'] = any(u['status'] != 'ok' for u in manifest['units'])
    local_state.save_state(out / 'manifiesto.json', manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description='Preparación híbrida local de una sola entrada (sin IA).')
    parser.add_argument('--curso', required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--local', type=Path, action='append', help='Original local; repetir para adjuntos de la misma entrada.')
    mode.add_argument('--modulo', type=int, help='ID de la actividad o recurso visible de Moodle.')
    parser.add_argument('--titulo', help='Título de la entrada local.')
    parser.add_argument('--salida', type=Path, help='Directorio nuevo para el paquete.')
    parser.add_argument('--preparar', required=True, action='store_true')
    args = parser.parse_args()
    if not args.curso.strip() or (args.local and not (args.titulo or '').strip()) or (
            args.modulo is not None and (args.modulo < 1 or args.titulo is not None)):
        parser.error('Indica curso y originales locales con título, o curso e ID de módulo positivo.')
    out = args.salida or (Path(os.getenv('LOCALAPPDATA') or gettempdir()) / 'hermes_IA_sistema_estudios'
                          / 'estudio' / 'preparacion' / datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    try:
        if out.exists():
            raise ValueError('La salida ya existe; elige un directorio nuevo.')
        if args.local:
            inputs = [local_input(path) for path in args.local]
            if len({i.path for i in inputs}) != len(inputs):
                raise ValueError('No repitas originales locales.')
            manifest = prepare(out, args.curso, args.titulo, inputs)
        else:
            from scripts import moodle_client as m
            token = m.load_token()
            course, title, inputs = moodle_entry(m, token, args.curso, args.modulo)
            with m.requests.Session() as session:
                def fetch(src, dest, root):
                    m._descargar_archivo(session, token, src.download_url, src.item, dest, root)
                manifest = prepare(out, course, title, inputs, fetch=fetch, module_id=args.modulo)
    except (OSError, ValueError, RuntimeError, MoodleError) as exc:
        parser.exit(1, f'{exc}\n')
    print(f'{out.resolve()}\nOriginales inventariados: {len(manifest["files"])}; unidades: {len(manifest["units"])}; '
          f'requiere atención: {"sí" if manifest["needs_attention"] else "no"}.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
