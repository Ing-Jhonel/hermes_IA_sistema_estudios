"""Transforma miembros de archivos de Moodle sin ejecutar ni extraer rutas externas."""
from contextlib import contextmanager, ExitStack
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import warnings
from zipfile import ZipFile, BadZipFile

ARCHIVES = {'.zip', '.rar'}
NESTED = ARCHIVES | {'.7z', '.gz', '.tar', '.bz2', '.xz', '.iso'}
IMAGES = {'.png','.jpg','.jpeg','.bmp','.tif','.tiff','.webp','.gif','.jfif'}
TEXT = {'.c','.h','.cpp','.hpp','.java','.py','.js','.ts','.sql','.sh','.ps1','.bat','.cmd','.json','.xml','.html','.css','.ipynb','.r','.m','.cs','.yaml','.yml','.csv','.ini','.cfg','.log','.tex','.svg','.vb','.bas','.go','.rs','.kt','.php','.rb','.cshtml','.csproj','.sln','.asm','.s'}
LIMIT_COUNT = 400
LIMIT_MEMBER = 80 * 1024**2
LIMIT_TOTAL = 240 * 1024**2
LIMIT_TEXT = 12 * 1024**2


class ArchiveError(ValueError):
    pass


def _module(name):
    local = os.getenv('LOCALAPPDATA')
    folder = os.getenv('STUDIES_VENDOR') or (str(Path(local) / 'hermes_IA_sistema_estudios' / 'vendor') if local else None)
    if folder and folder not in sys.path and Path(folder).is_dir():
        sys.path.append(folder)
    from importlib import import_module
    try:
        return import_module(name)
    except ImportError:
        raise ArchiveError(f'Falta la dependencia local {name}.') from None


def _natural(value):
    return tuple((0,int(x)) if x.isascii() and x.isdigit() and len(x) < 16 else (1,x.casefold()) for x in re.split(r'([0-9]+)', value))


def _path(name):
    if not isinstance(name, str):
        raise ArchiveError('Nombre de miembro incorrecto.')
    parts = name.replace('\\','/').rstrip('/').split('/')
    if not parts or any(p in ('','.','..') or ':' in p or any(ord(c)<32 for c in p) for p in parts):
        raise ArchiveError('El comprimido contiene rutas inseguras.')
    return '/'.join(parts)


def _stem(value):
    return re.sub(r'[^\w .-]', '_', value, flags=re.U).strip(' .')[:48] or 'archivo'


def _target(root, archive, key, member, ext):
    digest = hashlib.sha256((key+'\0'+member).encode()).hexdigest()[:20]
    stem = 'Imagenes' if not member else _stem(Path(member).stem)
    return root / f'{_stem(Path(archive).stem)} - {stem} [Moodle {digest}]{ext}'


def _readers(path, stack):
    if path.suffix.lower()=='.zip':
        z = stack.enter_context(ZipFile(path))
        items=[]
        for i in z.infolist():
            name=_path(i.filename)
            kind=stat.S_IFMT(i.external_attr >> 16)
            if kind not in (0,stat.S_IFDIR,stat.S_IFREG) or i.flag_bits & 1:
                raise ArchiveError('El ZIP incluye enlaces, entradas especiales o contenido cifrado.')
            if not i.is_dir() and kind != stat.S_IFDIR:
                items.append((name,i.file_size,i))
        return z,items
    rar=_module('rarfile')
    win=Path(os.getenv('ProgramFiles','C:/Program Files'))/'WinRAR/UnRAR.exe'
    tool=os.getenv('STUDIES_UNRAR') or (str(win) if win.is_file() else None) or shutil.which('unrar')
    if tool:
        rar.UNRAR_TOOL=tool
    r=stack.enter_context(rar.RarFile(path, errors='strict'))
    if r.needs_password() or len(r.volumelist())>1:
        raise ArchiveError('RAR cifrado o dividido en volúmenes.')
    items=[]
    for i in r.infolist():
        name=_path(i.filename)
        if i.is_symlink() or i.file_redir or not (i.is_file() or i.is_dir()):
            raise ArchiveError('El RAR contiene enlaces o entradas especiales.')
        if i.is_file(): items.append((name,i.file_size,i))
    return r,items


def _copy(reader, info, dest, expected):
    written=0
    with reader.open(info) as src, dest.open('wb') as dst:
        while chunk := src.read(65536):
            written += len(chunk)
            if written > expected or written > LIMIT_MEMBER:
                raise ArchiveError('El miembro excede su tamaño declarado.')
            dst.write(chunk)
    if written != expected:
        raise ArchiveError('El miembro no coincide con su tamaño declarado.')


def _text(path):
    if path.stat().st_size > LIMIT_TEXT:
        raise ArchiveError('Texto demasiado grande para convertir.')
    raw=path.read_bytes()
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):
        txt=raw.decode('utf-16')
    else:
        if b'\x00' in raw:
            raise ArchiveError('Contenido binario no interpretable como texto.')
        try: txt=raw.decode('utf-8-sig')
        except UnicodeError: txt=raw.decode('cp1252')
    if not txt.strip() or sum(ord(c)<32 and c not in '\r\n\t\f' for c in txt)>0.005*len(txt):
        raise ArchiveError('Texto vacío o con datos no legibles.')
    return txt


def _header(dest, archive, member, description):
    with dest.open('w',encoding='utf-8') as out:
        out.write(f'# {Path(member).name}\n\nComprimido: `{archive}`\n\nRuta interna: `{member}`\n\n{description}\n\n')


def _markdown(src, dest, archive, member, ext, n):
    if ext in n.FORMATOS_EXCEL:
        _header(dest,archive,member,'Libro de Excel: celdas de hojas visibles, fórmulas y valores guardados si existen. No se recalculó ni ejecutó el archivo.')
        with n.preparar_archivo(src) as converted, converted.open(encoding='utf-8') as inp, dest.open('a',encoding='utf-8') as out:
            shutil.copyfileobj(inp,out)
    elif ext=='.xls':
        xlrd=_module('xlrd'); book=xlrd.open_workbook(filename=str(src),on_demand=True)
        try:
            _header(dest,archive,member,'Libro Excel binario: valores de las celdas de hojas visibles. Este lector no recupera el texto de las fórmulas.')
            with dest.open('a',encoding='utf-8') as out:
                for sh in book.sheets():
                    if sh.visibility: continue
                    out.write(f'## {sh.name}\n\n')
                    for index,row in enumerate(sh.get_rows(),1):
                        vals=' | '.join(f'C{col}: {cell.value!s}' for col,cell in enumerate(row,1) if cell.ctype not in (0,6))
                        if vals: out.write(f'    Fila {index}: {vals}\n')
                        if out.tell()>LIMIT_MEMBER: raise ArchiveError('Hoja demasiado extensa.')
        finally: book.release_resources()
    else:
        text=_text(src)
        description=f'Archivo de texto `{ext or "sin extensión"}` con {len(text.splitlines())} líneas. Se incluye su contenido sin ejecutarlo.'
        if ext=='.sql':
            names=list(dict.fromkeys(re.findall(r'(?im)\bCREATE\s+(?:TABLE|VIEW|DATABASE|PROCEDURE|FUNCTION|TRIGGER)\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.`"\[\]-]+)',text)))[:30]
            if names: description+=' Objetos declarados en el texto: '+', '.join(names)+'.'
        elif ext in ('.c','.h','.cpp','.hpp'):
            includes=list(dict.fromkeys(re.findall(r'(?m)^\s*#\s*include\s*[<"]([^>"\n]+)',text)))[:30]
            if includes: description+=' Cabeceras incluidas: '+', '.join(includes)+'.'
        _header(dest,archive,member,description)
        with dest.open('a',encoding='utf-8') as out:
            out.write('## Contenido original\n\n')
            for line in text.splitlines(): out.write('    '+line+'\n')


def _images_pdf(images, dest, skipped):
    from PIL import Image,ImageOps
    pages=[]
    try:
        for name,path in images:
            if len(pages)>=70:
                skipped.append({'miembro':name,'motivo':'Límite de páginas del PDF.'}); continue
            try:
                with warnings.catch_warnings(), Image.open(path) as original:
                    warnings.simplefilter('error',Image.DecompressionBombWarning)
                    if original.width*original.height > 24_000_000: raise ArchiveError('Imagen demasiado grande.')
                    fixed=ImageOps.exif_transpose(original)
                    try:
                        fixed.thumbnail((1250,1750)); page=Image.new('RGB',fixed.size,'white')
                        with fixed.convert('RGBA') as rgba: page.paste(rgba,mask=rgba.getchannel('A'))
                        pages.append(page)
                    finally: fixed.close()
            except (ValueError,OSError,Image.DecompressionBombError,Image.DecompressionBombWarning):
                skipped.append({'miembro':name,'motivo':'Imagen ilegible o demasiado grande.'})
        if pages:
            pages[0].save(dest,'PDF',save_all=True,append_images=pages[1:],resolution=120.0)
        return bool(pages)
    finally:
        for page in pages: page.close()


@contextmanager
def prepare(path, archive, key, root, n):
    sources, skipped, images = [], [], []
    with ExitStack() as stack:
        try:
            reader,items=_readers(path,stack)
            if len(items)>LIMIT_COUNT or any(size<0 for _,size,_ in items) or sum(size for _,size,_ in items)>LIMIT_TOTAL:
                raise ArchiveError('El comprimido excede el límite de contenido expandido.')
            folded=[name.casefold() for name,_,_ in items]
            if len(set(folded))!=len(folded): raise ArchiveError('El comprimido contiene rutas internas duplicadas.')
            for i,(name,size,info) in enumerate(sorted(items,key=lambda row: _natural(row[0]))):
                ext=Path(name).suffix.lower()
                leaf=Path(name).name.casefold()
                if (set(name.casefold().split('/')[:-1]) & {'.vs','.git','bin','obj','node_modules','__macosx'}
                    or leaf.startswith(('._','~$','.env','appsettings','credentials','secrets','client_secret'))
                    or leaf in ('launchsettings.json','nuget.config') or ext in {'.pem','.key','.pfx','.p12'}):
                    skipped.append({'miembro':name,'motivo':'Artefacto generado o configuración que podría contener credenciales.'}); continue
                mime=n.tipo_archivo(Path(name))
                convert=ext in TEXT or ext in n.FORMATOS_EXCEL or ext=='.xls'
                if not size or size>LIMIT_MEMBER or ext in NESTED or not (convert or mime or ext in IMAGES):
                    skipped.append({'miembro':name,'motivo':'Formato no interpretable, comprimido anidado o tamaño no admitido.'}); continue
                raw=root/f'member-{i}{ext}'
                _copy(reader,info,raw,size)
                try:
                    if ext in IMAGES:
                        images.append((name,raw)); continue
                    dest=_target(root,archive,key,name,'.md' if convert else ext)
                    if convert: _markdown(raw,dest,archive,name,ext,n); mime='text/markdown'
                    else: raw.replace(dest)
                    if dest.stat().st_size>LIMIT_MEMBER: raise ArchiveError('Conversión demasiado grande.')
                    sources.append((name,dest,mime))
                except (ValueError,OSError,n.ErrorSubida) as exc:
                    skipped.append({'miembro':name,'motivo':str(exc) if isinstance(exc,ArchiveError) else 'No se pudo convertir en una fuente legible.'})
            if images:
                pdf=_target(root,archive,key,'','.pdf')
                if _images_pdf(images,pdf,skipped): sources.append(('Imágenes',pdf,'application/pdf'))
        except ArchiveError: raise
        except (BadZipFile,OSError,RuntimeError,ValueError) as exc:
            raise ArchiveError(f'No se pudo descomprimir ({type(exc).__name__}).') from None
        except Exception as exc:
            if type(exc).__module__.split('.')[0]=='rarfile':
                raise ArchiveError(f'No se pudo descomprimir el RAR ({type(exc).__name__}).') from None
            raise
        yield sources,skipped
