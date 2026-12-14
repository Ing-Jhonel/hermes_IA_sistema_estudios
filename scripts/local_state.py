"""Estado JSON y exclusión entre instancias, sin dependencias de aplicaciones."""
import json
import os
from contextlib import contextmanager
from tempfile import NamedTemporaryFile
from pathlib import Path


class StateBusy(RuntimeError):
    pass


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
