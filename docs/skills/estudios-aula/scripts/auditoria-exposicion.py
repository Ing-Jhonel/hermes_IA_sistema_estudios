#!/usr/bin/env python3
"""Escanea un proyecto en busca de credenciales y datos personales expuestos.

Uso: python -B auditoria-exposicion.py <ruta> [--json]
Solo lee; no modifica nada. Imprime recuentos y coincidencias únicas.
"""
import argparse
import collections
import json
import pathlib
import re

PATRONES = {
    'google_access_token': r'ya29\.[A-Za-z0-9_-]{20,}',
    'gcp_api_key': r'AIza[0-9A-Za-z_-]{35}',
    'client_secret_value': r'"client_secret"\s*:\s*"[^"]{8,}"',
    'refresh_token_value': r'"refresh_token"\s*:\s*"[^"]{10,}"',
    'private_key_block': r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
    'aws_key': r'AKIA[0-9A-Z]{16}',
    'bearer_token': r'Bearer\s+[A-Za-z0-9._-]{20,}',
    'password_assign': r'(?i:password|passwd|contrasena|contrase\u00f1a)\s*[:=]\s*["\']([^"\']{6,})["\']',
    'moodle_wstoken': r'wstoken=[0-9a-f]{20,}',
    'email': r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
    'dni_8digits': r'\b\d{8}\b',
    'peru_phone': r'\+?51\s?9\d{2}[\s-]?\d{3}[\s-]?\d{3}',
    'drive_folder_link': r'https://drive\.google\.com/[A-Za-z0-9/_.?=&-]{10,}',
    'drive_doc_link': r'https://docs\.google\.com/[A-Za-z0-9/_-]{10,}',
    'script_google_url': r'https://script\.google\.com/[A-Za-z0-9/_.?=&-]{10,}',
}
BINARIOS = {'.png', '.jpg', '.jpeg', '.gif', '.zip', '.rar', '.pdf', '.xlsx', '.docx', '.pptx'}


def escanear(raiz):
    hallado = collections.defaultdict(list)
    total = 0
    for p in raiz.rglob('*'):
        if not p.is_file() or '__pycache__' in p.parts or '.git' in p.parts:
            continue
        if p.suffix.lower() in BINARIOS:
            continue
        try:
            texto = p.read_text(encoding='utf8', errors='ignore')
        except OSError:
            continue
        total += 1
        for nombre, rx in PATRONES.items():
            for m in re.finditer(rx, texto):
                hallado[nombre].append((str(p.relative_to(raiz)), m.group(0)[:80].replace('\n', ' ')))
    return total, hallado


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ruta')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    total, hallado = escanear(pathlib.Path(args.ruta))
    resumen = {}
    for nombre, filas in sorted(hallado.items()):
        unicas = list(dict.fromkeys(filas))
        resumen[nombre] = unicas
    if args.json:
        print(json.dumps({'archivos': total, 'hallazgos': resumen}, ensure_ascii=False, indent=2))
        return
    print(f'archivos escaneados: {total}')
    if not resumen:
        print('sin coincidencias')
    for nombre, unicas in resumen.items():
        print(f'\n== {nombre}: {len(unicas)} únicas')
        for archivo, muestra in unicas[:12]:
            print(f'    {archivo} -> {muestra}')
        if len(unicas) > 12:
            print(f'    ... y {len(unicas) - 12} más')


if __name__ == '__main__':
    main()
