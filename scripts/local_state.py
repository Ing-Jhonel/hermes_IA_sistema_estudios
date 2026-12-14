"""Estado JSON y exclusión entre instancias, sin dependencias de aplicaciones."""
import json
import os
from contextlib import contextmanager
from datetime import datetime
from tempfile import NamedTemporaryFile
from pathlib import Path

# Guarda de salida (ADR 0020): por consola nunca más de 4 KB.
LIMITE_SALIDA = 4096


class StateBusy(RuntimeError):
    pass


def estado_dir():
    """Raíz del estado privado, fuera de OneDrive."""
    base = os.environ.get('STUDIES_STATE_DIR')
    if base:
        return Path(base)
    local = os.environ.get('LOCALAPPDATA') or str(Path.home() / '.local' / 'share')
    return Path(local) / 'hermes_IA_sistema_estudios'


def logs_dir():
    path = estado_dir() / 'logs'
    path.mkdir(parents=True, exist_ok=True)
    return path


def recibo(**campos):
    """Recibo JSON corto, una sola línea, sin cuerpos de documentos."""
    return json.dumps(campos, ensure_ascii=False, sort_keys=True, allow_nan=False)


def salida(texto, *, nombre='salida', limite=LIMITE_SALIDA, resumen=None):
    """Devuelve `texto` si cabe en el límite; si no, lo vuelca a logs y devuelve un recibo.

    Prohibido imprimir cuerpos de Google Docs o diffs completos: el volcado queda
    en %LOCALAPPDATA%/hermes_IA_sistema_estudios/logs y por stdout solo viaja la
    ruta con un recibo corto.
    """
    if not isinstance(texto, str):
        raise ValueError('La salida debe ser texto.')
    data = texto.encode('utf-8')
    if len(data) <= limite:
        return texto
    marca = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    destino = logs_dir() / f'{nombre}-{marca}.txt'
    destino.write_bytes(data)
    campos = {'volcado': str(destino), 'bytes': len(data), 'limite': limite}
    if resumen:
        if not isinstance(resumen, dict):
            raise ValueError('El resumen del recibo debe ser un objeto.')
        campos.update(resumen)
    return recibo(**campos)


def read_state(path):
    try:
        value = json.loads(path.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return {}
    if not isinstance(value, dict):
        raise ValueError('El estado local debe ser un objeto JSON.')
    return value


def save_state(path, value):
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile('w', dir=path.parent, encoding='utf-8', delete=False) as stream:
            tmp = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


@contextmanager
def sync_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a+b') as stream:
        try:
            if os.name == 'nt':
                import msvcrt
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise StateBusy('Otra sincronización tiene el registro local abierto.') from None
        yield
