"""Cliente para el ejecutable restringido de publicación (ADR 0013)."""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .study_package import COURSE_ID, DOC_ID, MAX_PACKAGE, TAB_ID

RUN_ROOT = 'https://script.googleapis.com/v1/scripts/'
DEPLOYMENT = re.compile(r'[A-Za-z0-9_-]+')
RUN_URL = re.compile(re.escape(RUN_ROOT) + DEPLOYMENT.pattern + ':run')
USERINFO = 'https://openidconnect.googleapis.com/v1/userinfo'
DESTINATION = {'documentId': DOC_ID, 'tabId': TAB_ID}
HEX = re.compile(r'[0-9a-f]{64}')
MAX_SAFE_INT = 2**53 - 1
DOCS_SCOPE = 'https://www.googleapis.com/auth/documents'


class RemoteError(RuntimeError):
    pass


class UncertainPublication(RemoteError):
    """El destino puede haber cambiado; no se debe repetir el anexo."""


def _digest(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def _snapshot(value):
    if (not isinstance(value, dict) or set(value) != {*DESTINATION, 'children', 'sha256'}
            or any(value[k] != v for k, v in DESTINATION.items())
            or type(value['children']) is not int or not 0 <= value['children'] <= MAX_SAFE_INT
            or not _digest(value['sha256'])):
        raise RemoteError('Huella inválida o destino inesperado.')
    return dict(value)


def _pairs(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError('Clave JSON duplicada.')
    return result


def _invalid_constant(value):
    raise ValueError('Constante JSON inválida.')


def _json(text):
    return json.loads(text, object_pairs_hook=_pairs, parse_constant=_invalid_constant)


def _small_json(path, reason):
    try:
        with Path(path).open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) <= 65536:
            return _json(raw.decode('utf-8'))
    except (OSError, ValueError, RecursionError):
        pass
    raise RemoteError(reason)


def _entry_ids(ids):
    return (isinstance(ids, list) and 0 < len(ids) <= 20
            and all(type(i) is int and 0 < i <= MAX_SAFE_INT for i in ids)
            and len(set(ids)) == len(ids))


def _validate(package, approval):
    if (not isinstance(approval, dict) or set(approval) != {'sha256', 'entryIds', 'before'}
            or not _digest(approval['sha256']) or not _entry_ids(approval['entryIds'])):
        raise RemoteError('Se requiere aprobar el SHA-256 y la selección ordenada.')
    checked = {'before': _snapshot(approval['before']), 'sha256': approval['sha256'],
               'entryIds': list(approval['entryIds'])}
    try:
        with Path(package).open('rb') as stream:
            raw = stream.read(MAX_PACKAGE + 1)
        if len(raw) > MAX_PACKAGE or sha256(raw).hexdigest() != checked['sha256']:
            raise RemoteError('Tamaño o SHA-256 del paquete no coincide con lo autorizado.')
        text = raw.decode('utf-8')
        value = _json(text)
    except (OSError, ValueError, RecursionError):
        raise RemoteError('No se pudo leer el paquete JSON UTF-8.') from None
    if (not isinstance(value, dict) or type(value.get('version')) is not int or value['version'] != 1
            or type(value.get('courseId')) is not int or value['courseId'] != COURSE_ID
            or value.get('destination') != DESTINATION or not isinstance(value.get('entries'), list)):
        raise RemoteError('Versión, curso, destino o entradas no autorizados.')
    ids = [entry.get('entryId') if isinstance(entry, dict) else None for entry in value['entries']]
    if not _entry_ids(ids) or ids != checked['entryIds']:
        raise RemoteError('Los módulos del paquete no coinciden con la selección aprobada.')
    return text, checked


def _dry_run(approval):
    return {'status': 'dry_run', **approval}


def _check_receipt(result, statuses, ids):
    if (not isinstance(result, dict) or result.get('status') not in statuses
            or not _entry_ids(result.get('entryIds')) or result['entryIds'] != ids):
        raise RemoteError('La respuesta no acredita el estado y selección esperados.')


def _record_intent(path, approval):
    try:
        # Creación exclusiva incluso si dos procesos superaron la inspección.
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump({'status': 'attempt_started', 'approval': approval}, stream)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
    except OSError:
        raise RemoteError('No se pudo reservar el registro local; no se envió el anexo.') from None


class StudyRemote:
    def __init__(self, deployment_id, expected_subject, transport):
        if not isinstance(deployment_id, str) or not DEPLOYMENT.fullmatch(deployment_id):
            raise RemoteError('Se requiere el ID del despliegue API ejecutable.')
        if not isinstance(expected_subject, str) or not re.fullmatch(r'[\x21-\x7e]{1,255}', expected_subject):
            raise RemoteError('Se requiere el identificador OIDC (sub) esperado del ejecutor.')
        self._url = f'{RUN_ROOT}{deployment_id}:run'
        self._subject = expected_subject
        self._transport = transport

    def _identity(self):
        result = self._transport('GET', USERINFO, None)
        if not isinstance(result, dict) or result.get('sub') != self._subject:
            raise RemoteError('La identidad verificada del ejecutor no coincide.')

    def _run(self, function, *parameters):
        operation = self._transport('POST', self._url, {
            'function': function, 'parameters': list(parameters), 'devMode': False,
        })
        if isinstance(operation, dict) and 'error' in operation:
            # El detalle de Apps Script puede contener datos privados.
            raise RemoteError(f'{function}: Google devolvió un error de ejecución.')
        response = operation.get('response') if isinstance(operation, dict) else None
        if (not isinstance(operation, dict) or operation.get('done') is not True
                or not isinstance(response, dict) or 'result' not in response):
            raise RemoteError(f'{function}: respuesta incompleta o inesperada.')
        return response['result']

    def inspect(self):
        self._identity()
        return _snapshot(self._run('inspectStudyRemote'))

    def publish(self, package, approval, *, apply=False, journal=None):
        text, checked = _validate(package, approval)
        ids = checked['entryIds']
        if apply is not True:
            return _dry_run(checked)
        if journal is None or os.path.lexists(journal):
            raise RemoteError('Se requiere un registro local nuevo; no borre un intento pendiente.')
        if self.inspect() != checked['before']:
            raise RemoteError('Cambió la huella del destino desde la aprobación; no se envió el anexo.')
        _record_intent(journal, checked)
        try:
            result = self._run('appendStudyRemote', text, checked)
            _check_receipt(result, ('saved_pending_readback', 'already_present'), ids)
            result = self._run('verifyStudyRemote', text, checked)
            _check_receipt(result, ('verified',), ids)
        except (RemoteError, OSError):
            raise UncertainPublication('Publicación incierta: conserve el registro, revise el destino '
                                       'y no vuelva a enviar el anexo.') from None
        return {'status': 'verified', 'entryIds': ids}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpTransport:
    """Reutiliza un token vigente sin iniciar consentimiento ni refrescarlo."""

    def __init__(self, token, expiry, *, open_request=None):
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9._~+/=-]+', token):
            raise RemoteError('Token OAuth local ausente o inválido.')
        self._token = token
        self._expiry = expiry
        self._open = open_request if open_request is not None else build_opener(_NoRedirect).open

    @classmethod
    def from_file(cls, path, *, open_request=None):
        config = _small_json(path, 'No se pudo leer la credencial dedicada de Apps Script.')
        try:
            scopes = config['scopes']
            if (not isinstance(scopes, list) or not all(isinstance(s, str) for s in scopes)
                    or DOCS_SCOPE not in scopes or 'openid' not in scopes):
                raise RemoteError('La credencial dedicada no declara los alcances existentes de Docs e identidad.')
            expiry = datetime.fromisoformat(config['expiry'])
            if expiry.tzinfo is None:
                raise ValueError
            return cls(config['token'], expiry, open_request=open_request)
        except (KeyError, TypeError, ValueError):
            raise RemoteError('La credencial dedicada no tiene token y vencimiento válidos.') from None

    def __call__(self, method, url, body):
        is_identity = (method, url, body) == ('GET', USERINFO, None)
        is_script = method == 'POST' and isinstance(body, dict) and RUN_URL.fullmatch(url)
        if not (is_identity or is_script):
            raise RemoteError('Solicitud a un destino no autorizado.')
        timeout = 20 if is_identity else 370
        lifetime = timeout
        if is_script and body.get('function') == 'appendStudyRemote':
            lifetime += 370  # Reserva tiempo de token para la relectura.
        if self._expiry <= datetime.now(timezone.utc) + timedelta(seconds=lifetime):
            raise RemoteError('El token existente no tiene vigencia suficiente; no se renovó.')
        headers = {'Authorization': f'Bearer {self._token}', 'Accept': 'application/json'}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
            headers['Content-Type'] = 'application/json; charset=utf-8'
        request = Request(url, data=data, headers=headers, method=method)
        try:
            with self._open(request, timeout=timeout) as reply:
                raw = reply.read(65537)
            if len(raw) <= 65536:
                return _json(raw.decode('utf-8'))
        except HTTPError as error:
            error.close()
            raise RemoteError(f'Google rechazó o interrumpió la solicitud (HTTP {error.code}).') from None
        except (OSError, HTTPException, ValueError, RecursionError):
            raise RemoteError('No se obtuvo una respuesta JSON válida de Google.') from None
        raise RemoteError('La respuesta de Google excedió el tamaño esperado.')


def _configured_client():
    token_file = os.getenv('STUDIES_APPS_SCRIPT_CREDENTIALS_FILE')
    if not token_file:
        raise RemoteError('Configure la credencial dedicada STUDIES_APPS_SCRIPT_CREDENTIALS_FILE.')
    rest_file = os.getenv('STUDIES_DOCS_CREDENTIALS_FILE')
    if rest_file and (Path(rest_file).resolve() == Path(token_file).resolve()
                      or (Path(rest_file).exists() and Path(token_file).exists() and os.path.samefile(rest_file, token_file))):
        raise RemoteError('La credencial de Apps Script debe ser distinta a la del publicador REST.')
    return StudyRemote(os.getenv('STUDIES_APPS_SCRIPT_DEPLOYMENT_ID'),
                       os.getenv('STUDIES_APPS_SCRIPT_EXPECTED_SUB'), HttpTransport.from_file(token_file))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action')
    commands.add_parser('inspect', help='Solo inspecciona el destino fijo (acción predeterminada).')
    publish = commands.add_parser('publish', help='Simula localmente salvo --apply.')
    publish.add_argument('--package', required=True, type=Path)
    publish.add_argument('--approval', required=True, type=Path)
    publish.add_argument('--journal', type=Path)
    publish.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if args.action == 'publish' and args.apply and args.journal is None:
        parser.error('publish --apply requiere --journal.')
    try:
        if args.action != 'publish':
            result = _configured_client().inspect()
        else:
            approval = _small_json(args.approval, 'No se pudo leer la aprobación explícita.')
            if args.apply:
                result = _configured_client().publish(args.package, approval, apply=True, journal=args.journal)
            else:
                _, checked = _validate(args.package, approval)
                result = _dry_run(checked)
        print(json.dumps(result))
        return 0
    except UncertainPublication as error:
        print(error, file=sys.stderr)
        return 3
    except RemoteError as error:
        print(error, file=sys.stderr)
        return 1
    except OSError:
        print('No se pudo acceder a la configuración local o completar la solicitud.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
