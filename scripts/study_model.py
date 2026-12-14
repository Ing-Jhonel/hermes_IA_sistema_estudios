"""Adaptador Gemini REST sin historial ni dependencias del resto del proyecto."""

import base64
import json
import math
import os
import re
import stat
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener


_ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta'
_TIMEOUT_SECONDS = 120
_MIB = 1024 * 1024
_MAX_TEXT_BYTES = _MIB
_MAX_PDF_COUNT = 10
_MAX_PDF_BYTES = 8 * _MIB
_MAX_TOTAL_PDF_BYTES = 12 * _MIB
_MAX_REQUEST_BYTES = 18 * _MIB
_MAX_RESPONSE_BYTES = 4 * _MIB


class StudyModelError(RuntimeError):
    """Fallo del adaptador sin incluir credenciales ni datos del análisis."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _config():
    key = os.environ.get('GEMINI_API_KEY', '')
    if not re.fullmatch(r'[!-~]+', key):
        raise StudyModelError('GEMINI_API_KEY ausente o inválida.')
    name = os.environ.get('STUDIES_GEMINI_MODEL', '')
    if not re.fullmatch(r'(?:models/)?[A-Za-z0-9][A-Za-z0-9._-]{0,127}', name):
        raise StudyModelError('STUDIES_GEMINI_MODEL ausente o inválido.')
    return key, name if name.startswith('models/') else f'models/{name}'


def _reject_constant(_value):
    raise ValueError('Constante no válida en JSON.')


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('Número fuera del rango admitido.')
    return number


def _json_limited(value, limit):
    encoded = bytearray()
    try:
        encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        for chunk in encoder.iterencode(value):
            if len(chunk) > limit - len(encoded):
                raise StudyModelError('El JSON supera el límite del piloto.')
            data = chunk.encode('utf-8')
            if len(data) > limit - len(encoded):
                raise StudyModelError('El JSON supera el límite del piloto.')
            encoded.extend(data)
    except (ValueError, TypeError, RecursionError):
        raise StudyModelError('El contenido de la solicitud no es JSON UTF-8 válido.') from None
    return bytes(encoded)


def _pdf_parts(pdfs):
    if not isinstance(pdfs, list):
        raise StudyModelError('Se requiere una lista explícita de rutas PDF.')
    if len(pdfs) > _MAX_PDF_COUNT:
        raise StudyModelError('La selección supera el límite de cantidad de PDFs.')
    remaining = _MAX_TOTAL_PDF_BYTES
    for position, path in enumerate(pdfs, start=1):
        if not isinstance(path, Path) or path.suffix.lower() != '.pdf':
            raise StudyModelError(f'El adjunto {position} no es una ruta PDF válida.')
        limit = min(_MAX_PDF_BYTES, remaining)
        try:
            info = path.stat()
            if not stat.S_ISREG(info.st_mode):
                raise StudyModelError(f'El PDF {position} no es un archivo regular.')
            if info.st_size > limit:
                raise StudyModelError(f'El PDF {position} supera el límite individual o total.')
            with path.open('rb') as source:
                data = source.read(limit + 1)
        except (OSError, ValueError):
            raise StudyModelError(f'No se pudo leer el PDF {position}.') from None
        if len(data) > limit:
            raise StudyModelError(f'El PDF {position} supera el límite individual o total.')
        if not data.startswith(b'%PDF-'):
            raise StudyModelError(f'El PDF {position} no tiene una cabecera PDF.')
        remaining -= len(data)
        yield {'inlineData': {'mimeType': 'application/pdf', 'data': base64.b64encode(data).decode('ascii')}}


def _parse_response(raw):
    try:
        envelope = json.loads(raw, parse_constant=_reject_constant)
        candidates = envelope['candidates']
        if not isinstance(candidates, list) or len(candidates) != 1:
            raise ValueError
        candidate = candidates[0]
        if candidate['finishReason'] != 'STOP':
            raise StudyModelError('Gemini no completó la respuesta.')
        parts = candidate['content']['parts']
        if not isinstance(parts, list):
            raise TypeError
        text = ''.join(part['text'] for part in parts if part.get('thought') is not True)
        return json.loads(text, parse_constant=_reject_constant, parse_float=_finite_float)
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise StudyModelError('Gemini devolvió una respuesta JSON inválida o bloqueada.') from None


def _send(key, resource, body):
    request = Request(
        f'{_ENDPOINT}/{resource}:generateContent', data=body, method='POST',
        headers={'Content-Type': 'application/json', 'x-goog-api-key': key},
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        exc.close()
        raise StudyModelError(f'Gemini respondió con HTTP {exc.code}.') from None
    except (OSError, HTTPException):
        raise StudyModelError('No se pudo completar la conexión con Gemini.') from None
    if len(raw) > _MAX_RESPONSE_BYTES:
        raise StudyModelError('La respuesta de Gemini supera el límite del piloto.')
    return _parse_response(raw)


def run(prompt: str, payload: dict, pdfs: list[Path]) -> object:
    """Envía solo la instrucción, el dict JSON y los Path PDF de esta etapa.

    Requiere GEMINI_API_KEY y STUDIES_GEMINI_MODEL. Los PDFs se envían en
    orden, sin nombre ni ruta. La cabecera PDF no prueba legibilidad.
    Devuelve el valor JSON; validar el esquema corresponde al llamador.
    Cualquier fallo del adaptador se indica con StudyModelError.
    """
    key, resource = _config()
    if not isinstance(prompt, str) or not prompt or not isinstance(payload, dict):
        raise StudyModelError('Se requiere una instrucción y un objeto JSON de entrada.')
    if len(prompt) > _MAX_TEXT_BYTES:
        raise StudyModelError('La instrucción supera el límite del piloto.')
    if not prompt.strip():
        raise StudyModelError('La instrucción está vacía.')
    try:
        prompt_size = len(prompt.encode('utf-8'))
    except UnicodeError:
        raise StudyModelError('La instrucción no es UTF-8 válida.') from None
    text = _json_limited(payload, _MAX_TEXT_BYTES - prompt_size).decode('utf-8')
    body = {
        'systemInstruction': {'parts': [{'text': prompt}]},
        'contents': [{'role': 'user', 'parts': [{'text': text}, *_pdf_parts(pdfs)]}],
        'generationConfig': {'responseMimeType': 'application/json'},
    }
    return _send(key, resource, _json_limited(body, _MAX_REQUEST_BYTES))
